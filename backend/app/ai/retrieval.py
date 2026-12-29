import hashlib
import io
from pathlib import PurePath

from pypdf import PdfReader
from sqlalchemy import select

from app.ai.provider import embed, embedding_mode, tokens
from app.core.security import LEVELS
from app.database.models import Chunk, Document


class IngestionError(ValueError):
    pass


def chunk_text(text, size, overlap):
    words = text.split()
    for i in range(0, len(words), size - overlap):
        yield " ".join(words[i:i + size])
        if i + size >= len(words):
            break


def extract(filename, raw):
    suffix = PurePath(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(raw))
            if len(reader.pages) > 80:
                raise IngestionError("PDF exceeds 80 pages")
            pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
        elif suffix in {".txt", ".md"}:
            pages = [(None, raw.decode("utf-8-sig"))]
        else:
            raise IngestionError("Use PDF, TXT or Markdown")
    except IngestionError:
        raise
    except Exception:
        raise IngestionError("Document is not a readable text/PDF file") from None
    if not any(text.strip() for _, text in pages):
        raise IngestionError("No text extracted; scanned PDFs require OCR")
    if sum(len(text) for _, text in pages) > 200_000:
        raise IngestionError("Document exceeds 200,000 extracted characters")
    return pages


def sections(pages):
    for page, text in pages:
        section, body = "General", []
        for line in text.splitlines():
            if line.startswith("#"):
                if body and " ".join(body).strip():
                    yield page, section, "\n".join(body)
                section, body = line.lstrip("# ").strip()[:200], []
            else:
                body.append(line)
        if body and " ".join(body).strip():
            yield page, section, "\n".join(body)


def ingest(db, s, filename, raw, title, kind, version, machine, role):
    checksum = hashlib.sha256(raw).hexdigest()
    prev = db.scalar(select(Document).where(
        ((Document.title == title) & (Document.version == version)) |
        ((Document.checksum == checksum) & (Document.machine_id == machine) & (Document.access_role == role))))
    if prev:
        raise IngestionError("Document version or identical scoped content already exists")
    chunks = [(page, section, chunk) for page, section, text in sections(extract(filename, raw))
              for chunk in chunk_text(text, s.chunk_words, s.chunk_overlap)]
    if not chunks or len(chunks) > 650:
        raise IngestionError("Document must contain 1–650 chunks")
    vectors = embed(s, [section + " " + chunk for _, section, chunk in chunks])
    doc = Document(title=title, document_type=kind, version=version, machine_id=machine,
                   access_role=role, checksum=checksum, source_path=PurePath(filename).name,
                   embedding_mode=embedding_mode(s))
    db.add(doc)
    db.flush()
    db.add_all([Chunk(document_id=doc.id, chunk_index=i, content=content, page=page,
                      section=section, embedding=vec)
                for i, ((page, section, content), vec) in enumerate(zip(chunks, vectors, strict=True))])
    db.flush()
    return doc, len(chunks)


STOP = set("what why how when where who which is am are was were the a an this that it for to of in on and or should can i me my machine please do does has have with tell about inspect first".split())


def retrieve(db, s, query, machine, role, top_k=None, kind=None):
    allowed = [r for r, level in LEVELS.items() if level <= LEVELS[role]]
    terms = set(tokens(query)) - STOP
    terms -= set(tokens(machine or ""))
    if not terms:
        return []
    vector = embed(s, [query], query=True)[0]
    filters = [Document.access_role.in_(allowed), Document.embedding_mode == embedding_mode(s)]
    if machine:
        filters.append(Document.machine_id.in_(["", machine]))
    if kind:
        filters.append(Document.document_type == kind)
    # Filter before vector selection; native cosine search on PostgreSQL.
    base = select(Chunk, Document).join(Document, Chunk.document_id == Document.id).where(*filters)
    k = top_k or s.top_k
    if db.bind.dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector
        distance = Chunk.embedding.cast(Vector(len(vector))).cosine_distance(vector)
        candidates = db.execute(base.add_columns(distance.label("distance")).order_by(distance).limit(max(20, k*5))).all()
        scored = [(chunk, doc, max(0, 1-float(dist))) for chunk, doc, dist in candidates]
    else:
        scored = [(c, d, sum(a*b for a, b in zip(vector, c.embedding, strict=True)))
                  for c, d in db.execute(base).all()]
    results = []
    for chunk, doc, cosine in scored:
        overlap = len(terms & set(tokens(chunk.section + " " + chunk.content)))
        lexical = overlap / max(1, len(terms))
        score = 0.65 * cosine + 0.35 * lexical
        if (overlap or s.embedding_provider == "gemini" and cosine >= 0.65) and score >= 0.10:
            results.append({"chunk_id": chunk.id, "document_id": doc.id, "title": doc.title,
                            "section": chunk.section, "page": chunk.page, "version": doc.version,
                            "excerpt": chunk.content, "score": round(score, 3)})
    return sorted(results, key=lambda x: (-x["score"], x["chunk_id"]))[:k]
