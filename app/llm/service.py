from itertools import groupby

from app.core.config import get_settings
from app.document.retrieval import RetrievedChunk
from app.llm.provider import FakeProvider, LLMProvider, OpencodeProvider
from app.llm.template import read_indicator_block, read_prompt_template

SOURCES_INTRODUCTION = (
    "Mai jos sunt fragmente selectate din documentele instituției, "
    "cu titlul documentului și pagina."
)


def format_sources(chunks: list[RetrievedChunk]) -> str:
    documents: list[str] = []
    for _, group in groupby(chunks, key=lambda chunk: chunk.document_id):
        items = list(group)
        header = f"### DOCUMENT: {items[0].document_title}"
        if items[0].source_url:
            header = f"{header}\nURL: {items[0].source_url}"
        body = "\n\n".join(f"[pag. {item.page}] {item.content}" for item in items)
        documents.append(f"{header}\n\n{body}")
    return "\n\n".join(documents)


def build_indicator_prompt(indicator_code: str, chunks: list[RetrievedChunk]) -> str:
    return (
        f"{read_prompt_template()}\n\n"
        "---\n\n"
        "# BLOCUL DE ȘABLON AL INDICATORULUI\n\n"
        f"{read_indicator_block(indicator_code)}\n\n"
        "---\n\n"
        "# DOCUMENTELE NECESARE ACESTUI INDICATOR\n\n"
        f"{SOURCES_INTRODUCTION}\n\n"
        f"{format_sources(chunks)}\n"
    )


def _select_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_use_fake:
        return FakeProvider()
    return OpencodeProvider(
        base_url=settings.opencode_base_url,
        username=settings.opencode_server_username,
        password=settings.opencode_server_password,
        provider_id=settings.llm_provider_id,
        model=settings.llm_model,
    )


async def generate_text(prompt: str) -> str:
    provider = _select_provider()
    return "".join([chunk async for chunk in provider.stream(prompt)])
