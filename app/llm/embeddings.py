import hashlib
import math
import random
import re
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError
from app.core.text import normalize_text
from app.document.models import EMBEDDING_DIMENSIONS

BATCH_SIZE = 16
REQUEST_TIMEOUT_SECONDS = 120.0
ERROR_DETAIL_CHARS = 200
TOKEN_PATTERN = re.compile(r"[^\W_]+")


class Embedder(Protocol):
    model_name: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbedder:
    def __init__(
        self,
        base_url: str,
        model: str,
        batch_size: int = BATCH_SIZE,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.model_name = model
        self._base_url = base_url
        self._batch_size = batch_size
        self._transport = transport

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(
            base_url=self._base_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=self._transport,
        ) as client:
            for start in range(0, len(texts), self._batch_size):
                batch = texts[start : start + self._batch_size]
                vectors.extend(await self._embed_batch(client, batch))
        return vectors

    async def _embed_batch(
        self, client: httpx.AsyncClient, batch: list[str]
    ) -> list[list[float]]:
        try:
            response = await client.post(
                "/api/embed", json={"model": self.model_name, "input": batch}
            )
            response.raise_for_status()
            embeddings = response.json()["embeddings"]
        except httpx.HTTPStatusError as error:
            detail = error.response.text[:ERROR_DETAIL_CHARS]
            raise ProviderError(
                f"Embedding server returned {error.response.status_code}: {detail}"
            ) from error
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ProviderError(
                f"Embedding request failed: {type(error).__name__}: {error}"
            ) from error
        self._validate(embeddings, len(batch))
        return embeddings

    @staticmethod
    def _validate(embeddings: object, expected: int) -> None:
        if not isinstance(embeddings, list) or len(embeddings) != expected:
            raise ProviderError("Embedding server returned an unexpected number of vectors")
        if any(
            not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS
            for vector in embeddings
        ):
            raise ProviderError(
                f"Embedding server returned vectors that are not {EMBEDDING_DIMENSIONS}-dimensional"
            )


class FakeEmbedder:
    model_name = "fake"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    @staticmethod
    def _embed_one(text: str) -> list[float]:
        tokens = TOKEN_PATTERN.findall(normalize_text(text).lower())
        if not tokens:
            return [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)
        total = [0.0] * EMBEDDING_DIMENSIONS
        for token in tokens:
            for index, value in enumerate(_token_vector(token)):
                total[index] += value
        norm = math.sqrt(sum(value * value for value in total)) or 1.0
        return [value / norm for value in total]


@lru_cache(maxsize=4096)
def _token_vector(token: str) -> tuple[float, ...]:
    seed = int.from_bytes(hashlib.sha256(token.encode("utf-8")).digest()[:8], "big")
    generator = random.Random(seed)
    return tuple(generator.gauss(0.0, 1.0) for _ in range(EMBEDDING_DIMENSIONS))


def select_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_use_fake:
        return FakeEmbedder()
    return OllamaEmbedder(base_url=settings.ollama_base_url, model=settings.embedding_model)
