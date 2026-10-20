from collections.abc import AsyncIterator

from app.core.config import get_settings
from app.llm.provider import FakeProvider, LLMProvider, OpencodeProvider
from app.llm.sources import (
    normalize_indicator_code,
    read_indicator_block,
    read_indicator_sources,
    read_prompt_template,
)


def _format_sources(documents: list[tuple[str, str]]) -> str:
    sections = [
        f"### DOCUMENT: {name}\n\n{content}" for name, content in documents
    ]
    return "\n\n".join(sections)


def build_indicator_prompt(indicator_name: str) -> str:
    code = normalize_indicator_code(indicator_name)
    prompt_template = read_prompt_template()
    indicator_block = read_indicator_block(code)
    sources = read_indicator_sources(code)

    return (
        f"{prompt_template}\n\n"
        "---\n\n"
        "# BLOCUL DE ȘABLON AL INDICATORULUI\n\n"
        f"{indicator_block}\n\n"
        "---\n\n"
        "# DOCUMENTELE NECESARE ACESTUI INDICATOR\n\n"
        f"{_format_sources(sources)}\n"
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


async def generate_indicator_content(indicator_name: str) -> AsyncIterator[str]:
    prompt = build_indicator_prompt(indicator_name)
    provider = _select_provider()
    async for chunk in provider.stream(prompt):
        yield chunk


async def collapse_indicator_content(indicator_name: str) -> str:
    chunks = [chunk async for chunk in generate_indicator_content(indicator_name)]
    return "".join(chunks)
