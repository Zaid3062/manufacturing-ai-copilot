import pytest

from app.ai.agent import default_plan
from app.ai.provider import local_embedding
from app.ai.retrieval import IngestionError, chunk_text, extract
from app.database.models import DIM


def test_chunk_overlap():
    text = " ".join(str(x) for x in range(85))
    chunks = list(chunk_text(text, 40, 10))
    assert chunks[0].split()[-10:] == chunks[1].split()[:10]
    assert chunks[-1].split()[-1] == "84"


def test_embedding_reproducible():
    vector = local_embedding("coolant flow pressure")
    assert len(vector) == DIM
    assert vector == local_embedding("coolant flow pressure")
    assert abs(sum(x*x for x in vector)-1)<1e-8


def test_invalid_upload():
    with pytest.raises(IngestionError):
        extract("script.exe", b"bad")
    with pytest.raises(IngestionError):
        extract("empty.md", b"")


def test_bounded_routing():
    assert default_plan("current machine status", "M-102") == ["get_machine_status"]
    assert len(default_plan("why overheating", "M-102")) == 3
    assert default_plan("site policy", None) == ["search_engineering_documents"]
