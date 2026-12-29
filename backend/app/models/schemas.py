"""Pydantic contracts; future routes will reuse these validated types."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    conversation_id: UUID | None = None
    machine_id: str | None = Field(default=None, pattern=r"^M-\d{3}$")
    question: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    document_id: str
    title: str
    section: str | None = None
    page: int | None = Field(default=None, ge=1)


class Recommendation(BaseModel):
    machine_id: str | None
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"]
    summary: str
    possible_causes: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    evidence_limitations: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    message_id: UUID
    rating: Literal[-1, 1]
    comment: str = Field(default="", max_length=1000)


class TicketRequest(BaseModel):
    message_id: UUID


class TicketDecision(BaseModel):
    decision: Literal["approve", "reject"]


class RetrievedSource(Source):
    chunk_id: str
    version: str
    excerpt: str
    score: float


class ToolTrace(BaseModel):
    tool: str
    status: str
    latency_ms: float
    detail: str


class ChatResponse(Recommendation):
    conversation_id: UUID
    message_id: UUID
    request_id: UUID
    sources: list[RetrievedSource] = Field(default_factory=list)
    machine: dict | None = None
    incidents: list[dict] = Field(default_factory=list)
    tool_calls: list[ToolTrace] = Field(default_factory=list)
    provider: str
    usage: dict = Field(default_factory=dict)
