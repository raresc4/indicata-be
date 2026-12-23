import re
from dataclasses import dataclass, replace

from app.core.text import normalize_text
from app.document.pages import PageText

TARGET_CHARS = 1200
MAX_CHARS = 1800
MIN_CHARS = 80
SECTION_LABEL_CHARS = 80

HEADING_MARK = re.compile(r"^#{1,6}\s*")
SECTION_START = re.compile(
    r"^(?:Art\.\s*\d+|CAP\.\s*[IVXLC]+|CAPITOLUL\s+[IVXLC\d]+|SECȚIUNEA\s+|ANEXA\s+)",
    re.IGNORECASE,
)
LIST_ITEM = re.compile(r"^(?:\(\d+\)|[a-z]\)|[-•–])")
SENTENCE_BREAK = re.compile(r"(?<=[.;:])\s+|\n")


@dataclass(frozen=True)
class ChunkDraft:
    page: int
    section: str
    content: str


@dataclass(frozen=True)
class Block:
    section: str
    text: str


def chunk_pages(pages: list[PageText]) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []
    section = ""
    for page in pages:
        blocks, section = page_blocks(page.text, section)
        chunks.extend(pack_blocks(page.number, blocks))
    return chunks


def clean_lines(text: str) -> list[str]:
    lines = (HEADING_MARK.sub("", line).strip() for line in normalize_text(text).splitlines())
    return [line for line in lines if line]


def page_blocks(text: str, section: str) -> tuple[list[Block], str]:
    groups: list[list[str]] = []
    for line in clean_lines(text):
        if not groups or SECTION_START.match(line):
            groups.append([line])
        else:
            groups[-1].append(line)
    blocks: list[Block] = []
    for group in groups:
        if SECTION_START.match(group[0]):
            section = group[0][:SECTION_LABEL_CHARS]
        blocks.append(Block(section, join_lines(group)))
    return blocks, section


def join_lines(lines: list[str]) -> str:
    joined: list[str] = []
    for line in lines:
        starts_new_line = LIST_ITEM.match(line) or SECTION_START.match(line)
        if joined and not starts_new_line:
            joined[-1] = f"{joined[-1]} {line}"
        else:
            joined.append(line)
    return "\n".join(joined)


def pack_blocks(page: int, blocks: list[Block]) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []
    buffer = ""
    buffer_section = ""
    for block in blocks:
        parts = split_long(block.text) if len(block.text) > MAX_CHARS else [block.text]
        for part in parts:
            if buffer and len(buffer) + len(part) + 1 > TARGET_CHARS:
                add_chunk(chunks, page, buffer_section, buffer)
                buffer = ""
                buffer_section = ""
            if not buffer_section:
                buffer_section = block.section
            buffer = f"{buffer}\n{part}".strip()
    add_chunk(chunks, page, buffer_section, buffer)
    return chunks


def add_chunk(chunks: list[ChunkDraft], page: int, section: str, content: str) -> None:
    if len(content) >= MIN_CHARS:
        chunks.append(ChunkDraft(page, section, content))
        return
    if content and chunks and len(chunks[-1].content) + 1 + len(content) <= MAX_CHARS:
        previous = chunks[-1]
        chunks[-1] = replace(previous, content=f"{previous.content}\n{content}")


def split_long(text: str) -> list[str]:
    pieces: list[str] = []
    for piece in SENTENCE_BREAK.split(text):
        piece = piece.strip()
        if not piece:
            continue
        pieces.extend(hard_wrap(piece) if len(piece) > MAX_CHARS else [piece])
    return pack_pieces(pieces)


def hard_wrap(text: str) -> list[str]:
    words: list[str] = []
    for word in text.split():
        words.extend(word[i : i + TARGET_CHARS] for i in range(0, len(word), TARGET_CHARS))
    return pack_pieces(words)


def pack_pieces(pieces: list[str]) -> list[str]:
    parts: list[str] = []
    buffer = ""
    for piece in pieces:
        if buffer and len(buffer) + len(piece) + 1 > TARGET_CHARS:
            parts.append(buffer)
            buffer = piece
        else:
            buffer = f"{buffer} {piece}".strip()
    if buffer:
        parts.append(buffer)
    return parts
