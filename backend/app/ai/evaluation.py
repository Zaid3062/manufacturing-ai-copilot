"""Seeded gold queries; retrieval hit rate and reciprocal rank against expected titles."""
from time import perf_counter

from app.ai.retrieval import retrieve
from app.database.seed import ASSETS


def dataset():
    keywords = [
        ["pressure loss", "seal leak", "hydraulic filter", "hydraulic circuit"],
        ["overheating", "coolant circulation", "blocked coolant filter", "cooling pump degradation"],
        ["low air pressure", "air leakage", "restricted intake filter", "compressor noise"],
        ["conveyor vibration", "belt misalignment", "bearing wear", "bearing noise"],
        ["cooling pump flow", "restricted strainer", "insufficient supply", "pump pressure"],
    ]
    cases = []
    for asset, terms in zip(ASSETS, keywords, strict=True):
        code = asset[0]
        for term in terms:
            cases.append({"machine_id": code, "question": f"What causes {term}?",
                          "expected": f"{code} Maintenance Manual"})
        cases.append({"machine_id": code, "question": "What is the simulated alert temperature threshold?",
                      "expected": f"{code} Maintenance Manual"})
        cases.append({"machine_id": code, "question": "Who should I notify to escalate a maintenance ticket?",
                      "expected": f"{code} Escalation SOP"})
    return cases


def evaluate(db, s, k=None):
    results, ranks = [], []
    for case in dataset():
        started = perf_counter()
        sources = retrieve(db, s, case["question"], case["machine_id"], "engineer", k)
        rank = next((i for i, hit in enumerate(sources, 1) if hit["title"] == case["expected"]), 0)
        ranks.append(rank)
        results.append({**case, "rank": rank, "hit": bool(rank),
                        "retrieved": [x["title"] for x in sources],
                        "latency_ms": round((perf_counter()-started)*1000, 2)})
    return {"total": len(results), "hit_rate": round(sum(bool(r) for r in ranks)/len(ranks), 3),
            "mrr": round(sum(1/r if r else 0 for r in ranks)/len(ranks), 3),
            "top_k": k or s.top_k, "chunk_words": s.chunk_words, "chunk_overlap": s.chunk_overlap,
            "embedding": s.embedding_provider, "cases": results}
