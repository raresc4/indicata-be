import json
from functools import cache
from pathlib import Path

from app.core.exceptions import NotFoundError

_PACKAGE_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DSUD_FILES_DIR = _PROJECT_ROOT / "dsud_files"
_DOCS_DIR = _PROJECT_ROOT / "docs"
_TEMPLATE_PATH = _DOCS_DIR / "template_DSUD.md"
_PROMPT_PATH = _DOCS_DIR / "indicator_prompt_DSUD.md"
_INDICATOR_SOURCES_PATH = _PACKAGE_DIR / "indicator_sources.json"


@cache
def _indicator_sources() -> dict[str, list[str]]:
    return json.loads(_INDICATOR_SOURCES_PATH.read_text(encoding="utf-8"))


def normalize_indicator_code(name: str) -> str:
    cleaned = name.strip().upper()
    prefix = "I.P."
    if cleaned.startswith(prefix):
        cleaned = cleaned[len(prefix):]
    if cleaned.startswith("INDICATORUL"):
        cleaned = cleaned[len("INDICATORUL"):].strip()
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
    return cleaned


def read_prompt_template() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def read_indicator_block(code: str) -> str:
    text = _TEMPLATE_PATH.read_text(encoding="utf-8")
    marker = f"I.P.{code}."
    start = text.find(marker)
    if start == -1:
        raise NotFoundError(f"Indicator block not found for {code}")
    heading_start = text.rfind("\n#####", 0, start)
    block_start = heading_start + 1 if heading_start != -1 else start
    end = text.find("\n---", block_start)
    block_end = end if end != -1 else len(text)
    return text[block_start:block_end].strip()


def read_indicator_sources(code: str) -> list[tuple[str, str]]:
    filenames = _indicator_sources().get(code)
    if not filenames:
        raise NotFoundError(f"No source documents mapped for {code}")
    documents: list[tuple[str, str]] = []
    for filename in filenames:
        path = _DSUD_FILES_DIR / filename
        if not path.is_file():
            continue
        documents.append((filename, path.read_text(encoding="utf-8")))
    return documents
