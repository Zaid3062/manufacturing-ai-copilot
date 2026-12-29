from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.ai.evaluation import evaluate
from app.ai.provider import ProviderError
from app.core.security import Identity, identity
from app.database.models import AuditEvent, Feedback
from app.database.session import get_db

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
User = Annotated[Identity, Depends(identity)]


@router.get("/ready")
def ready(request: Request):
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(503, "Database unavailable") from None


@router.get("/api/v1/metrics")
def metrics(request: Request, db: DB, user: User):
    user.require("supervisor")
    with request.app.state.metrics_lock:
        values = list(request.app.state.metrics)
    latency = sorted(x[0] for x in values)
    def pct(p):
        return round(latency[min(len(latency)-1, int(p*(len(latency)-1)))], 2) if latency else 0
    calls = db.scalar(select(func.count()).select_from(AuditEvent))
    errors = db.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.status == "error"))
    feedback = db.scalar(select(func.count()).select_from(Feedback))
    good = db.scalar(select(func.count()).select_from(Feedback).where(Feedback.rating == 1))
    return {"requests": len(values), "p50_ms": pct(.5), "p95_ms": pct(.95),
            "http_5xx": sum(x[1] >= 500 for x in values), "tool_calls": calls,
            "tool_errors": errors, "feedback_total": feedback, "positive_feedback": good}


@router.get("/api/v1/evaluation")
def evaluation(request: Request, db: DB, user: User, top_k: Annotated[int, Query(ge=1, le=10)] = 4):
    user.require("supervisor")
    if request.app.state.settings.embedding_provider != "local":
        raise HTTPException(409, "Run paid embedding evaluation explicitly via the offline script")
    try:
        return evaluate(db, request.app.state.settings, top_k)
    except ProviderError:
        raise HTTPException(503, "Embedding provider unavailable") from None
