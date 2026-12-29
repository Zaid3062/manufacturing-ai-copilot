from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.provider import ProviderError
from app.ai.retrieval import IngestionError, ingest
from app.core.security import LEVELS, Identity, identity
from app.database.models import (
    AuditEvent,
    Chunk,
    Conversation,
    Document,
    Feedback,
    Machine,
    Message,
    Ticket,
)
from app.database.repository import conversation, incidents, machine, messages, row
from app.database.session import get_db
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    FeedbackRequest,
    TicketDecision,
    TicketRequest,
)
from app.services.copilot import chat

router = APIRouter(prefix="/api/v1")
DB = Annotated[Session, Depends(get_db)]
User = Annotated[Identity, Depends(identity)]


@router.get("/me")
def me(request: Request, user: User):
    s = request.app.state.settings
    return {"user_id": user.user_id, "role": user.role, "provider": s.llm_provider,
            "embedding": s.embedding_provider, "database": request.app.state.engine.dialect.name,
            "demo_auth": s.demo_auth and s.app_env in {"development", "test"}}


@router.get("/machines")
def list_machines(db: DB, user: User):
    return [row(m) for m in db.scalars(select(Machine).order_by(Machine.code))]


@router.get("/machines/{code}")
def machine_details(code: str, db: DB, user: User):
    asset = machine(db, code)
    if not asset:
        raise HTTPException(404, "Machine not found")
    return {**row(asset), "incidents": [row(x) for x in incidents(db, code)]}


@router.post("/chat", response_model=ChatResponse)
def ask(body: ChatRequest, request: Request, db: DB, user: User):
    return chat(db, request.app.state.settings, body, user, request.state.request_id)


@router.get("/conversations")
def conversations(db: DB, user: User):
    return [row(c) for c in db.scalars(select(Conversation).where(Conversation.user_id == user.user_id)
                                     .order_by(Conversation.created_at.desc()).limit(50))]


@router.get("/conversations/{cid}")
def history(cid: str, db: DB, user: User):
    if not conversation(db, cid, user.user_id):
        raise HTTPException(404, "Conversation not found")
    return [row(m) for m in messages(db, cid)]


@router.get("/documents")
def documents(db: DB, user: User):
    roles = [r for r in LEVELS if LEVELS[r] <= LEVELS[user.role]]
    docs = db.scalars(select(Document).where(Document.access_role.in_(roles)).order_by(Document.title)).all()
    return [{**row(d, ["checksum"]), "chunks": db.scalar(select(func.count()).select_from(Chunk)
             .where(Chunk.document_id == d.id))} for d in docs]


@router.get("/documents/{did}/chunks")
def document_chunks(did: str, db: DB, user: User):
    doc = db.get(Document, did)
    if not doc or LEVELS[doc.access_role] > LEVELS[user.role]:
        raise HTTPException(404, "Document not found")
    return [row(c, ["embedding"]) for c in db.scalars(select(Chunk).where(Chunk.document_id == did)
                                                        .order_by(Chunk.chunk_index))]


@router.post("/documents", status_code=201)
def upload(request: Request, db: DB, user: User, file: Annotated[UploadFile, File()],
           title: Annotated[str, Form(min_length=1, max_length=200)],
           version: Annotated[str, Form(min_length=1, max_length=30)] = "1.0",
           document_type: Annotated[str, Form()] = "Manual",
           machine_id: Annotated[str, Form()] = "",
           access_role: Annotated[str, Form()] = "engineer"):
    user.require("admin")
    s = request.app.state.settings
    if access_role not in LEVELS or document_type not in {"Manual", "SOP", "Report", "Guide"}:
        raise HTTPException(422, "Invalid role or document type")
    if machine_id and not machine(db, machine_id):
        raise HTTPException(404, "Machine not found")
    raw = file.file.read(s.max_upload_bytes + 1)
    if len(raw) > s.max_upload_bytes:
        raise HTTPException(413, "File too large")
    try:
        doc, count = ingest(db, s, file.filename or "document.txt", raw, title.strip(), document_type,
                            version.strip(), machine_id, access_role)
        db.commit()
        return {**row(doc, ["checksum"]), "chunks": count}
    except IngestionError as e:
        raise HTTPException(409 if "already exists" in str(e) else 400, str(e)) from None
    except IntegrityError:
        raise HTTPException(409, "Document already exists") from None
    except ProviderError:
        raise HTTPException(503, "Embedding provider unavailable") from None


def owned_answer(db, mid, user):
    msg = db.get(Message, str(mid))
    if not msg or msg.role != "assistant" or not conversation(db, msg.conversation_id, user.user_id):
        raise HTTPException(404, "Answer not found")
    return msg


@router.post("/feedback", status_code=201)
def rate(body: FeedbackRequest, db: DB, user: User):
    msg = owned_answer(db, body.message_id, user)
    rating = db.scalar(select(Feedback).where(Feedback.message_id == msg.id, Feedback.user_id == user.user_id))
    if rating:
        rating.rating, rating.comment = body.rating, body.comment
    else:
        rating = Feedback(message_id=msg.id, user_id=user.user_id, rating=body.rating, comment=body.comment)
        db.add(rating)
    db.commit()
    return row(rating)


@router.post("/tickets", status_code=201)
def propose(body: TicketRequest, db: DB, user: User):
    msg = owned_answer(db, body.message_id, user)
    code = msg.payload.get("machine_id")
    if not code or not msg.payload.get("recommended_actions") or msg.payload.get("severity") == "UNKNOWN":
        raise HTTPException(400, "A supported machine recommendation is required")
    if db.scalar(select(Ticket).where(Ticket.message_id == msg.id)):
        raise HTTPException(409, "Ticket already proposed")
    ticket = Ticket(machine_id=code, message_id=msg.id, proposed_by=user.user_id,
                    summary=f"Review copilot recommendation for {code} (simulated work order).")
    db.add(ticket)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Ticket already proposed") from None
    return row(ticket)


@router.get("/tickets")
def tickets(db: DB, user: User):
    query = select(Ticket)
    if user.role == "engineer":
        query = query.where(Ticket.proposed_by == user.user_id)
    return [row(t) for t in db.scalars(query.order_by(Ticket.created_at.desc()).limit(100))]


@router.post("/tickets/{tid}/decision")
def decide(tid: str, body: TicketDecision, db: DB, user: User, request: Request):
    user.require("supervisor")
    ticket = db.get(Ticket, tid)
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    if ticket.proposed_by == user.user_id:
        raise HTTPException(403, "A different approver is required")
    status = "APPROVED" if body.decision == "approve" else "REJECTED"
    result = db.execute(update(Ticket).where(Ticket.id == tid, Ticket.status == "PENDING")
                        .values(status=status, approver=user.user_id, decided_at=datetime.now(UTC)))
    if result.rowcount != 1:
        raise HTTPException(409, "Ticket already decided")
    db.add(AuditEvent(request_id=request.state.request_id, user_id=user.user_id, event_type="approval",
                      tool_name="simulated_ticket", status="ok", latency_ms=0,
                      output_summary=f"Ticket {status.lower()}; no equipment action"))
    db.commit()
    db.refresh(ticket)
    return row(ticket)


@router.get("/audit")
def audit(db: DB, user: User):
    user.require("supervisor")
    return [row(a) for a in db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100))]
