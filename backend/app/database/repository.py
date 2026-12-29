from sqlalchemy import select

from app.database.models import Conversation, Incident, Machine, Message


def row(model, exclude=()):
    return {c.name: getattr(model, c.name) for c in model.__table__.columns if c.name not in exclude}


def machine(db, code):
    return db.get(Machine, code)


def incidents(db, code=None, limit=8):
    query = select(Incident)
    if code:
        query = query.where(Incident.machine_id == code)
    return list(db.scalars(query.order_by(Incident.occurred_at.desc()).limit(limit)))


def conversation(db, id_, user):
    return db.scalar(select(Conversation).where(Conversation.id == id_, Conversation.user_id == user))


def messages(db, id_, limit=50):
    return list(reversed(db.scalars(select(Message).where(Message.conversation_id == id_)
                                    .order_by(Message.created_at.desc(), Message.id.desc()).limit(limit)).all()))
