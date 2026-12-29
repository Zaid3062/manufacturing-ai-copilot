"""Demo roles are explicitly disabled outside local development/test."""
from dataclasses import dataclass
from secrets import compare_digest

from fastapi import Header, HTTPException, Request

LEVELS = {"engineer": 0, "supervisor": 1, "admin": 2}


@dataclass(frozen=True)
class Identity:
    user_id: str
    role: str

    def require(self, role):
        if LEVELS[self.role] < LEVELS[role]:
            raise HTTPException(403, f"{role.title()} access required")


def identity(request: Request, authorization: str | None = Header(None),
             x_demo_role: str | None = Header(None)):
    s = request.app.state.settings
    if authorization and authorization.startswith("Bearer "):
        supplied = authorization[7:]
        for token, entry in s.api_tokens.items():
            if compare_digest(token, supplied):
                user, _, role = entry.rpartition(":")
                if user and role in LEVELS:
                    return Identity(user, role)
        raise HTTPException(401, "Invalid bearer token")
    if s.demo_auth and s.app_env in {"development", "test"}:
        role = x_demo_role or "engineer"
        if role not in LEVELS:
            raise HTTPException(403, "Invalid demo role")
        return Identity("demo-" + role, role)
    raise HTTPException(401, "Bearer token required")
