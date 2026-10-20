from pathlib import Path

from app.core.exceptions import NotFoundError

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DSUD_FILES_DIR = _PROJECT_ROOT / "dsud_files"
_DOCS_DIR = _PROJECT_ROOT / "docs"
_TEMPLATE_PATH = _DOCS_DIR / "template_DSUD.md"
_PROMPT_PATH = _DOCS_DIR / "indicator_prompt_DSUD.md"

_INDICATOR_SOURCES: dict[str, list[str]] = {
    "A.1.1.1": [
        "organigrama-usvt.pdf.md",
        "R075.pdf.md",
        "R093.pdf.md",
        "R094.pdf.md",
        "USVT_CSUD_PO_001_ed_3_rev_4__26_09_2025.pdf.md",
        "USVT_M059_ed_4_rev_0_07_11_25.pdf.md",
        "USVT_M076_ed_4_rev_1_26_11_2024.pdf.md",
    ],
}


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
    filenames = _INDICATOR_SOURCES.get(code)
    if not filenames:
        raise NotFoundError(f"No source documents mapped for {code}")
    documents: list[tuple[str, str]] = []
    for filename in filenames:
        path = _DSUD_FILES_DIR / filename
        if not path.is_file():
            continue
        documents.append((filename, path.read_text(encoding="utf-8")))
    return documents
