import re
from pathlib import Path

from app.core.exceptions import NotFoundError
from app.core.text import normalize_text

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DOCS_DIR = _PROJECT_ROOT / "docs"
_TEMPLATE_PATH = _DOCS_DIR / "template_DSUD.md"
_PROMPT_PATH = _DOCS_DIR / "indicator_prompt_DSUD.md"
TITLE_QUERY_MAX_CHARS = 600
PLACEHOLDER = re.compile(r"\[[^\]]*\]")
MIN_QUERY_CHARS = 9
REQUIRED_DOCUMENTS_MARKER = "Documente necesare"
EXPECTED_STRUCTURE_MARKER = "Structura așteptată"
SOURCE_NOTE_PREFIX = "sursa"
CATALOG_CODE_PREFIX = "I.P."


def read_prompt_template() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def template_code(catalog_code: str) -> str:
    return catalog_code.strip().upper().removeprefix(CATALOG_CODE_PREFIX)


def read_indicator_block(code: str) -> str:
    text = _TEMPLATE_PATH.read_text(encoding="utf-8")
    marker = f"{CATALOG_CODE_PREFIX}{template_code(code)}."
    start = text.find(marker)
    if start == -1:
        raise NotFoundError(f"Indicator block not found for {code}")
    heading_start = text.rfind("\n#####", 0, start)
    block_start = heading_start + 1 if heading_start != -1 else start
    end = text.find("\n---", block_start)
    block_end = end if end != -1 else len(text)
    return text[block_start:block_end].strip()


def build_retrieval_queries(code: str) -> list[str]:
    block = normalize_text(read_indicator_block(code))
    return [title_query(block), *document_queries(block)]


def title_query(block: str) -> str:
    title = block.splitlines()[0].replace("*", "").replace("#", "").strip()
    scope = re.search(r"\*\*Scop:\*\*\s*(.+)", block)
    text = f"{title} {scope.group(1) if scope else ''}"
    return re.sub(r"\s+", " ", PLACEHOLDER.sub("", text)).strip()[:TITLE_QUERY_MAX_CHARS]


def document_queries(block: str) -> list[str]:
    start = block.find(REQUIRED_DOCUMENTS_MARKER)
    if start == -1:
        return []
    end = block.find(EXPECTED_STRUCTURE_MARKER, start)
    section = block[start : end if end != -1 else None]
    bullets = re.findall(r"^>\s*-\s+(.+)$", section, re.MULTILINE)
    queries = [clean_bullet(bullet) for bullet in bullets]
    return [
        query
        for query in queries
        if len(query) >= MIN_QUERY_CHARS and not query.lower().startswith(SOURCE_NOTE_PREFIX)
    ]


def clean_bullet(raw: str) -> str:
    text = raw.replace("*", "")
    text = PLACEHOLDER.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = text.split(":")[0]
    return re.sub(r"\s+", " ", text).strip(" ;.,")
