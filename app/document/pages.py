from dataclasses import dataclass


@dataclass(frozen=True)
class PageText:
    number: int
    text: str
