import re
import uuid
from collections.abc import Hashable
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy import func, literal_column
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.text import normalize_text
from app.document.models import TEXT_SEARCH_CONFIG, Document, DocumentChunk
from app.llm.embeddings import Embedder

CANDIDATES_PER_RANKING = 50
RRF_K = 60
MAX_KEYWORD_TERMS = 40
MIN_KEYWORD_CHARS = 3
WORD_PATTERN = re.compile(r"[^\W_]+")

Key = TypeVar("Key", bound=Hashable)


@dataclass(frozen=True)
class RetrievedChunk:
    id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    source_url: str | None
    page: int
    section: str
    position: int
    content: str


async def retrieve_chunks(
    session: AsyncSession,
    embedder: Embedder,
    project_id: uuid.UUID,
    queries: list[str],
    budget: int | None = None,
) -> list[RetrievedChunk]:
    if not queries:
        return []
    limit = budget if budget is not None else get_settings().rag_chunk_budget
    cleaned = [normalize_text(query) for query in queries]
    vectors = await embedder.embed(cleaned)

    rankings: list[list[uuid.UUID]] = []
    for query, vector in zip(cleaned, vectors, strict=True):
        by_meaning = await vector_ranking(session, project_id, vector)
        by_words = await keyword_ranking(session, project_id, query)
        rankings.append(fuse_rankings([by_meaning, by_words]))

    selected = interleave_rankings(rankings, limit)
    return await load_chunks(session, selected)


async def vector_ranking(
    session: AsyncSession,
    project_id: uuid.UUID,
    vector: list[float],
    limit: int = CANDIDATES_PER_RANKING,
) -> list[uuid.UUID]:
    result = await session.exec(
        select(DocumentChunk.id)
        .where(DocumentChunk.project_id == project_id)
        .order_by(DocumentChunk.embedding.cosine_distance(vector))
        .limit(limit)
    )
    return list(result.all())


async def keyword_ranking(
    session: AsyncSession,
    project_id: uuid.UUID,
    query: str,
    limit: int = CANDIDATES_PER_RANKING,
) -> list[uuid.UUID]:
    expression = keyword_expression(query)
    if not expression:
        return []
    config = literal_column(f"'{TEXT_SEARCH_CONFIG}'")
    tsquery = func.to_tsquery(config, expression)
    result = await session.exec(
        select(DocumentChunk.id)
        .where(DocumentChunk.project_id == project_id, DocumentChunk.tsv.op("@@")(tsquery))
        .order_by(func.ts_rank_cd(DocumentChunk.tsv, tsquery).desc())
        .limit(limit)
    )
    return list(result.all())


def keyword_expression(query: str) -> str:
    words = WORD_PATTERN.findall(normalize_text(query).lower())
    terms = dict.fromkeys(word for word in words if len(word) >= MIN_KEYWORD_CHARS)
    return " | ".join(list(terms)[:MAX_KEYWORD_TERMS])


def fuse_rankings(rankings: list[list[Key]]) -> list[Key]:
    scores: dict[Key, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking, start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (RRF_K + rank)
    return sorted(scores, key=lambda key: scores[key], reverse=True)


def interleave_rankings(rankings: list[list[Key]], budget: int) -> list[Key]:
    selected: list[Key] = []
    seen: set[Key] = set()
    depth = 0
    while len(selected) < budget and any(depth < len(ranking) for ranking in rankings):
        for ranking in rankings:
            if depth < len(ranking) and ranking[depth] not in seen:
                seen.add(ranking[depth])
                selected.append(ranking[depth])
                if len(selected) == budget:
                    break
        depth += 1
    return selected


async def load_chunks(
    session: AsyncSession, chunk_ids: list[uuid.UUID]
) -> list[RetrievedChunk]:
    if not chunk_ids:
        return []
    result = await session.exec(
        select(DocumentChunk, Document.source_url)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.id.in_(chunk_ids))
    )
    by_id = {
        chunk.id: RetrievedChunk(
            id=chunk.id,
            document_id=chunk.document_id,
            document_title=chunk.document_title,
            source_url=source_url,
            page=chunk.page,
            section=chunk.section,
            position=chunk.position,
            content=chunk.content,
        )
        for chunk, source_url in result.all()
    }
    return group_by_document([by_id[chunk_id] for chunk_id in chunk_ids if chunk_id in by_id])


def group_by_document(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    order: dict[uuid.UUID, int] = {}
    for chunk in chunks:
        order.setdefault(chunk.document_id, len(order))
    return sorted(chunks, key=lambda c: (order[c.document_id], c.page, c.position))
