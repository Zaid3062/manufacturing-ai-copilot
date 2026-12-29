"""Provider boundary. Network calls run in FastAPI's synchronous worker threads."""
import hashlib
import math
import re
import time

import httpx

from app.database.models import DIM


class ProviderError(RuntimeError):
    pass


def tokens(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    aliases = {"overheating": "heat temperature cooling", "hot": "heat temperature cooling",
               "overheat": "heat temperature cooling", "vibrating": "vibration",
               "leaking": "leak pressure", "noisy": "noise vibration",
               "coolant": "cooling", "filters": "filter", "compressor": "pressure air"}
    return words + [alias for word in words for alias in aliases.get(word, "").split()]


def local_embedding(text):
    """Deterministic feature-hashed lexical baseline, NOT a neural embedding."""
    vector = [0.0] * DIM
    terms = tokens(text)
    for word in terms + [a + "_" + b for a, b in zip(terms, terms[1:])]:
        h = hashlib.blake2b(word.encode(), digest_size=8).digest()
        vector[int.from_bytes(h, "big") % DIM] += 1
    norm = math.sqrt(sum(x*x for x in vector))
    return [x / norm for x in vector] if norm else vector


def embedding_mode(settings):
    return "local-hash-v1" if settings.embedding_provider == "local" else settings.embedding_model


class Gemini:
    def __init__(self, settings):
        self.s = settings

    def request(self, model, action, payload):
        if not self.s.gemini_api_key:
            raise ProviderError("Gemini API key is not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{action}"
        for attempt in range(2):
            try:
                with httpx.Client(timeout=self.s.provider_timeout) as client:
                    response = client.post(url, json=payload, headers={"x-goog-api-key": self.s.gemini_api_key})
                if response.status_code in {429, 500, 502, 503, 504} and attempt == 0:
                    time.sleep(0.6)
                    continue
                response.raise_for_status()
                return response.json()
            except (httpx.TimeoutException, httpx.NetworkError):
                if not attempt:
                    time.sleep(0.6)
                    continue
                raise ProviderError("Gemini request timed out") from None
            except (httpx.HTTPError, ValueError):
                raise ProviderError("Gemini returned an unsuccessful response") from None
        raise ProviderError("Gemini unavailable")

    def generate(self, system, prompt, schema=None):
        config = {"temperature": 0.1, "responseMimeType": "application/json", "maxOutputTokens": 2048}
        if schema:
            config["responseJsonSchema"] = schema
        data = self.request(self.s.gemini_model, "generateContent", {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": config
        })
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"], data.get("usageMetadata", {})
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Gemini returned no usable answer") from None

    def embed_many(self, texts, query=False):
        # Batch to cap request size and avoid one HTTP call per chunk.
        out = []
        for start in range(0, len(texts), 32):
            requests = [{"model": "models/" + self.s.embedding_model,
                         "content": {"parts": [{"text": text}]},
                         "taskType": "RETRIEVAL_QUERY" if query else "RETRIEVAL_DOCUMENT",
                         "outputDimensionality": DIM} for text in texts[start:start+32]]
            data = self.request(self.s.embedding_model, "batchEmbedContents", {"requests": requests})
            try:
                vectors = [item["values"] for item in data["embeddings"]]
                if len(vectors) != len(requests) or any(len(v) != DIM for v in vectors):
                    raise ValueError
                out.extend(vectors)
            except (KeyError, TypeError, ValueError):
                raise ProviderError("Embedding provider returned unexpected dimensions") from None
        return out


def embed(settings, texts, query=False):
    if settings.embedding_provider == "local":
        return [local_embedding(t) for t in texts]
    return Gemini(settings).embed_many(texts, query)
