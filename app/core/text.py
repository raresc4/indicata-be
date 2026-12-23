import unicodedata

_DIACRITICS = str.maketrans(
    {"ş": "ș", "Ş": "Ș", "ţ": "ț", "Ţ": "Ț", "ǎ": "ă", "Ǎ": "Ă"}
)


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_DIACRITICS)
