import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

SUP = {"X-Demo-Role": "supervisor"}
ADMIN = {"X-Demo-Role": "admin"}


@pytest.fixture
def client():
    s = Settings(_env_file=None, database_url="sqlite:///:memory:", app_env="development")
    with TestClient(create_app(s)) as c:
        yield c


def test_complete_flow(client):
    assert client.get("/ready").status_code == 200
    assert len(client.get("/api/v1/machines").json()) == 5
    response = client.post("/api/v1/chat", json={"machine_id": "M-102",
                           "question": "Why is M-102 overheating?"})
    assert response.status_code == 200, response.text
    answer = response.json()
    assert answer["severity"] == "HIGH"
    assert answer["sources"]
    assert "M-102 Maintenance Manual" in [x["title"] for x in answer["sources"]]
    assert len(answer["tool_calls"]) <= 3
    assert len(client.get("/api/v1/conversations/"+answer["conversation_id"]).json()) == 2
    assert client.get("/api/v1/conversations/"+answer["conversation_id"], headers=SUP).status_code == 404
    assert client.post("/api/v1/feedback", json={"message_id": answer["message_id"], "rating": 1}).status_code == 201
    ticket = client.post("/api/v1/tickets", json={"message_id": answer["message_id"]})
    assert ticket.status_code == 201
    tid = ticket.json()["id"]
    path = "/api/v1/tickets/"+tid+"/decision"
    assert client.post(path, json={"decision":"approve"}).status_code == 403
    approved = client.post(path, json={"decision": "approve"}, headers=SUP)
    assert approved.json()["status"] == "APPROVED"
    assert client.post(path, json={"decision":"reject"}, headers=SUP).status_code == 409
    assert client.get("/api/v1/audit", headers=SUP).json()


def test_upload_permissions_duplicate_and_search(client):
    files = {"file": ("guide.md", b"# Servo encoder\nThe synthetic servo encoder calibration reference is ZX-331.", "text/markdown")}
    data = {"title": "Servo Encoder Guide", "version":"1.0", "machine_id":"M-101", "access_role":"engineer"}
    assert client.post("/api/v1/documents", files=files, data=data).status_code == 403
    res = client.post("/api/v1/documents", files=files, data=data, headers=ADMIN)
    assert res.status_code == 201, res.text
    assert client.post("/api/v1/documents", files=files, data=data, headers=ADMIN).status_code == 409
    answer = client.post("/api/v1/chat", json={"machine_id":"M-101","question":"What is the servo encoder calibration reference ZX-331?"}).json()
    assert any(x["title"] == "Servo Encoder Guide" for x in answer["sources"])
    assert "ZX-331" in str(answer["sources"])
    restricted = next(x for x in client.get("/api/v1/documents", headers=SUP).json() if x["access_role"]=="supervisor")
    assert client.get("/api/v1/documents/"+restricted["id"]+"/chunks").status_code == 404
    answer = client.post("/api/v1/chat",json={"question":"What is quality review record Q-847?"}).json()
    assert not any(x["title"]=="Supervisor Quality Archive" for x in answer["sources"])


def test_unknown_and_invalid(client):
    r = client.post("/api/v1/chat", json={"machine_id":"M-999","question":"status"})
    assert r.status_code == 404
    r = client.post("/api/v1/chat", json={"question":"quantum astrophysics zebra"})
    assert r.json()["severity"] == "UNKNOWN"
    assert not r.json()["sources"]
    assert client.post("/api/v1/chat", json={"question":"   "}).status_code == 422
    assert client.post("/api/v1/feedback", json={"message_id":str(uuid4()),"rating":1}).status_code==404


def test_evaluation(client):
    assert client.get("/api/v1/evaluation").status_code==403
    result=client.get("/api/v1/evaluation", headers=SUP).json()
    assert result["total"]==30
    assert result["hit_rate"]>=0.8


def test_auth_fails_closed():
    s=Settings(_env_file=None, app_env="test", database_url="sqlite:///:memory:",
               demo_auth=False, seed_demo=False, api_tokens={"test-token":"alice:engineer"})
    with TestClient(create_app(s)) as c:
        assert c.get("/api/v1/machines",headers=ADMIN).status_code==401
        assert c.get("/api/v1/machines",headers={"Authorization":"Bearer test-token"}).status_code==200


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="PostgreSQL integration requires TEST_POSTGRES_URL")
def test_postgres_pgvector():
    from sqlalchemy import text

    from app.database.models import Base
    s=Settings(_env_file=None,database_url=os.environ["TEST_POSTGRES_URL"],app_env="development")
    app=create_app(s)
    with TestClient(app) as c:
        answer=c.post("/api/v1/chat",json={"machine_id":"M-102","question":"Why is M-102 overheating?"})
        assert answer.status_code==200, answer.text
        assert answer.json()["sources"]
        with app.state.engine.connect() as connection:
            assert connection.execute(text("SELECT extname FROM pg_extension WHERE extname='vector'")).scalar()=="vector"
        # Dedicated CI database only: no destructive cleanup of external datasets.
        assert Base.metadata.tables["document_chunks"] is not None


def test_gemini_failure_falls_back(monkeypatch):
    from app.ai.provider import Gemini, ProviderError
    def fail(*args, **kwargs):
        raise ProviderError("Unavailable")
    monkeypatch.setattr(Gemini, "generate", fail)
    s=Settings(_env_file=None,database_url="sqlite:///:memory:",app_env="development",llm_provider="gemini")
    with TestClient(create_app(s)) as c:
        res=c.post("/api/v1/chat",json={"machine_id":"M-102","question":"Why overheating?"})
        assert res.status_code==200, res.text
        assert res.json()["provider"]=="demo-fallback"
        assert res.json()["sources"]


def test_similar_incidents(client):
    res = client.post("/api/v1/chat", json={"machine_id":"M-102", "question":"Find similar overheating incidents"})
    assert res.status_code == 200
    answer = res.json()
    assert any(call["tool"] == "search_similar_incidents" for call in answer["tool_calls"])
    assert answer["incidents"][0]["error_code"] == "CL-07"
