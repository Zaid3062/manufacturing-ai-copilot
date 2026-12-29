import json
import re

from fastapi import HTTPException

from app.ai.agent import run_agent
from app.database.models import Conversation, Message
from app.database.repository import conversation, machine, messages


def chat(db, settings, request, user, request_id):
    if request.conversation_id:
        conv = conversation(db, str(request.conversation_id), user.user_id)
        if not conv:
            raise HTTPException(404, "Conversation not found")
    else:
        conv = Conversation(user_id=user.user_id, title=request.question[:100])
    match = re.search(r"\bM-\d{3}\b", request.question.upper())
    if match and request.machine_id and match.group() != request.machine_id:
        raise HTTPException(400, "Select the machine mentioned in the question")
    code = request.machine_id or (match.group() if match else None) or conv.machine_id
    if code and not machine(db, code):
        raise HTTPException(404, "Machine not found")
    conv.machine_id = code
    db.add(conv)
    db.flush()
    recent = [{"role": m.role, "content": m.content[:1500]} for m in messages(db, conv.id, settings.history_window)]
    db.add(Message(conversation_id=conv.id, role="user", content=request.question))
    db.flush()
    data = run_agent(db, settings, request.question, code, user.role, user.user_id,
                     request_id, conv.id, recent)
    # JSON column stores timestamps in ISO format.
    data = json.loads(json.dumps(data, default=str))
    answer = Message(conversation_id=conv.id, role="assistant", content=data["summary"], payload=data)
    db.add(answer)
    db.flush()
    db.commit()
    return {**data, "conversation_id": conv.id, "message_id": answer.id, "request_id": request_id}
