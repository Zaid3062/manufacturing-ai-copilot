# Interview guide — Manufacturing AI Copilot

**30-second introduction:** I created a production-style manufacturing troubleshooting copilot with React, FastAPI, PostgreSQL and pgvector. An engineer asks about a machine; the application retrieves its synthetic operating readings, relevant manuals and incident history, then returns a structured cited recommendation. I designed the workflow to be read-only with a separate human-reviewed simulated maintenance ticket process. I included document ingestion, retrieval evaluation, auditability, automated tests and containerization.

**Be honest:** Explain as your independent portfolio project. Do not claim Mercedes-Benz deployed it, that it uses Mercedes information, or that you personally implemented parts you have not understood. Walk through code and reproduce the demo before presenting.

## Questions to practice
| Interview question | Answer starting point |
|---|---|
| Why FastAPI? | Typed request models, OpenAPI, dependency injection, thread-pooled sync handlers. |
| Why PostgreSQL and pgvector? | One transactional store for machines, incident history, permissions, metadata and vector data. |
| What is RAG? | Retrieve authorized facts and provide them as evidence for generation; it is not training the model. |
| How are chunks selected? | Section-aware chunks with overlap; configurable words, vector cosine and lexical scoring; top-k plus filters. |
| How does local mode differ from Gemini? | Local uses deterministic lexical vectors and extractive summary. Gemini optionally uses neural embeddings and constrained JSON generation. |
| Why an agent? | Tool selection and evidence consolidation. A bounded allowlist is enough; a multi-agent framework would add needless complexity. |
| How do citations work? | Source includes chunk ID, document title, version, section/page, excerpt and score. Gemini IDs are checked against retrieved IDs. |
| How do you prevent hallucination? | Insufficient evidence fallback, source IDs validated, trusted tool outputs distinct from suggestions; human verification still needed. |
| What happens if Gemini fails? | Bounded retry for transient failures; controlled fallback; trace indicates failure. |
| How is the data secured? | Demo roles, SQL role and machine filtering, owned history, parameterized ORM, no browser keys. Production OIDC and per-user permissions need implementation. |
| How does approval work? | Create pending ticket from the answer; supervisor/admin other than requester decides; conditional update prevents double decision. No physical actions. |
| How do you test the agent? | Fixed fixtures, mocked provider failure, bounded-tool checks, API workflows, role restrictions, known retrieval questions. |
| What is MRR? | Average reciprocal rank of the first matching expected document; miss contributes zero. |
| What is hit rate at K? | Fraction of gold queries retrieving their expected document in top K. |
| What does CI do? | Lint, unit/API and pgvector integration tests, dependency scans and image builds. |
| How would you scale? | Cloud Run/container apps, managed Postgres, controlled migrations, async/background workers for ingestion, rate limits, distributed traces, staging gates. |
| What would you add next? | Real SSO, active version/reindexing, robust permission scopes, eval data with blind human reviews, streaming, real safely scoped CMMS integration. |

## Practice tasks
- Read `app/services/copilot.py`, then explain its DB transaction.
- Trace the M-102 question in `app/ai/agent.py` and `app/ai/retrieval.py`.
- Change top-k to 1, 2 and 4 and compare measured scores.
- Upload a new synthetic guide then ask a matching question.
- Trigger duplicate ingestion, unknown machine, denied document access, illegal approval and Gemini fallback.
- Run a test yourself, change a test case, and explain how you would diagnose a failure.
