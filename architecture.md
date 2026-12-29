# Architecture & design decisions

## Request lifecycle
```mermaid
flowchart LR
  UI[React UI] --> API[FastAPI versioned REST]
  API --> AUTH[Identity + role]
  AUTH --> S[Chat service + bounded context]
  S --> AG[Bounded agent routing]
  AG --> T1[Machine lookup]
  AG --> T2[Document retriever]
  AG --> T3[Historical incident lookup]
  T1 --> PG[(PostgreSQL)]
  T3 --> PG
  T2 --> PGV[(pgvector)]
  AG --> G[Gemini structured generation or deterministic evidence summary]
  G --> V[Schema validation + citation allowlist]
  V --> SAVE[Conversation + audit DB]
  SAVE --> UI
```

## Ingestion
Admin uploads PDF, TXT or MD → size/type/extraction checks → section/page extraction → configurable overlapping word chunks → hash or model embeddings → atomic document/chunk write. Each chunk joins document metadata for machine and role filters. Search combines cosine and lexical relevance. Sources refer to exact chunk IDs and include text, version, section, page where available and score. Model text and document input are untrusted; no shell, arbitrary SQL or machine control tools.

## Data model
- machines 1:N incidents; machines have synthetic readings and thresholds.
- documents 1:N document_chunks; chunks contain embedding vectors (native PostgreSQL) or JSON (SQLite).
- conversations 1:N messages; messages have structured payloads.
- feedback references answer messages and users (unique answer/user).
- audit_events correlate tool calls with request/conversation/user identifiers.
- tickets reference an assistant answer and machine; immutable decision from pending using conditional update, distinct approver.

## Trade-offs
- PostgreSQL + pgvector minimizes operational overhead and provides parameterized relational and vector access in one store. Demo SQLite makes local boot simpler, not suitable for a concurrent factory workload.
- FastAPI/Pydantic validates API input and Gemini output. Sync SQLAlchemy and HTTP provider calls execute in FastAPI worker threads; for high concurrency move to async DB/HTTP or queues. No framework is required for a small bounded workflow.
- A deterministic planner ensures minimum evidence; Gemini can supplement the registered read-only tool plan using constrained JSON. The model cannot define arbitrary tools. No native multi-agent/ADK dependency, no unrestricted SQL.
- Provider failure returns a labeled evidence-only fallback. The system validates cited chunk IDs, but automated schema validation alone cannot establish factual faithfulness.
- Role filtering occurs in SQL before documents reach embeddings retrieval candidates or the model. Conversation ownership is checked before history/feedback/tickets. Demo identity is disabled in staging/production.
- Synthetic tickets are not sent to external systems; approval changes only a database record, never equipment state.
- Retrieval diagnostics and 30 gold cases measure hit rate/MRR. This is separate from LLM faithfulness; human review and model evaluations are future release gates.
