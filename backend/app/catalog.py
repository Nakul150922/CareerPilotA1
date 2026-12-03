"""Read-only catalogue of roles, industries, locations and currencies."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from .config import DATA_DIR
from .errors import ValidationFailure


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    with open(DATA_DIR / "catalog.json", encoding="utf-8") as fh:
        return json.load(fh)


def _index(items: list[dict]) -> dict[str, dict]:
    return {item["key"]: item for item in items}


def roles() -> dict[str, dict]:
    return _index(load_catalog()["roles"])


def industries() -> dict[str, dict]:
    return _index(load_catalog()["industries"])


def locations() -> dict[str, dict]:
    return _index(load_catalog()["locations"])


def education_levels() -> dict[str, dict]:
    return _index(load_catalog()["education"])


def currencies() -> dict[str, dict]:
    return load_catalog()["currencies"]


def require_key(kind: str, key: str, table: dict[str, dict]) -> dict:
    if key not in table:
        raise ValidationFailure(
            f"Unknown {kind}: {key!r}.", {"field": kind, "allowed": sorted(table)}
        )
    return table[key]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def resolve_role(text: str) -> str | None:
    """Map free text like 'Software Engineer' to a catalogue key, or None."""
    wanted = _norm(text)
    for key, role in roles().items():
        if wanted in (_norm(key), _norm(role["label"]), _norm(re.sub(r"\(.*?\)", "", role["label"]))):
            return key
    return None


def resolve_location(text: str) -> str | None:
    """Map free text like 'Bangalore' or 'Delhi NCR' to a location key, or None."""
    wanted = _norm(text)
    if not wanted:
        return None
    for key, loc in locations().items():
        label = _norm(loc["label"])
        if wanted == _norm(key) or wanted == label or wanted in label.split(" ") and len(wanted) > 3:
            return key
    for key, loc in locations().items():
        if wanted in _norm(loc["label"]):
            return key
    return None
