"""Заготовки текстів для полів: спільні (з GitHub) та особисті (локальні)."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from .paths import personal_snippets_file, shared_snippets_dir


@dataclass
class Snippet:
    snippet_id: str
    field_tag: str
    title: str
    text: str
    scope: str = "personal"  # "shared" | "personal"

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.snippet_id,
            "field_tag": self.field_tag,
            "title": self.title,
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, raw: dict, scope: str) -> "Snippet":
        return cls(
            snippet_id=str(raw.get("id") or uuid.uuid4().hex[:10]),
            field_tag=str(raw.get("field_tag", "")),
            title=str(raw.get("title", "")),
            text=str(raw.get("text", "")),
            scope=scope,
        )


def load_shared_snippets() -> list[Snippet]:
    result: list[Snippet] = []
    sdir = shared_snippets_dir()
    if not sdir.exists():
        return result
    for jf in sorted(sdir.glob("*.json")):
        try:
            raw = json.loads(jf.read_text(encoding="utf-8"))
            items = raw.get("snippets", []) if isinstance(raw, dict) else raw
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and item.get("field_tag") and item.get("title"):
                        result.append(Snippet.from_dict(item, scope="shared"))
        except Exception:
            continue
    return result


def load_personal_snippets() -> list[Snippet]:
    path = personal_snippets_file()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("snippets", []) if isinstance(raw, dict) else raw
        return [
            Snippet.from_dict(item, scope="personal")
            for item in items
            if isinstance(item, dict) and item.get("field_tag") and item.get("title")
        ]
    except Exception:
        return []


def save_personal_snippets(snippets: list[Snippet]) -> None:
    path = personal_snippets_file()
    payload = {
        "snippets": [s.to_dict() for s in snippets if s.scope == "personal"],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def get_snippets_for_field(field_tag: str, query: str = "") -> list[Snippet]:
    """Повертає особисті та спільні заготовки для вказаного поля з опційним пошуком за назвою."""
    all_items = load_personal_snippets() + load_shared_snippets()
    q = query.strip().lower()
    filtered = [
        s
        for s in all_items
        if s.field_tag == field_tag and (not q or q in s.title.lower())
    ]
    # Особисті спочатку, далі спільні, за алфавітом назви
    filtered.sort(key=lambda s: (0 if s.scope == "personal" else 1, s.title.lower()))
    return filtered


def add_personal_snippet(field_tag: str, title: str, text: str) -> Snippet:
    items = load_personal_snippets()
    new_item = Snippet(
        snippet_id=uuid.uuid4().hex[:10],
        field_tag=field_tag,
        title=title.strip(),
        text=text,
        scope="personal",
    )
    items.append(new_item)
    save_personal_snippets(items)
    return new_item


def update_personal_snippet(snippet_id: str, title: str, text: str) -> bool:
    items = load_personal_snippets()
    for item in items:
        if item.snippet_id == snippet_id:
            item.title = title.strip()
            item.text = text
            save_personal_snippets(items)
            return True
    return False


def delete_personal_snippet(snippet_id: str) -> bool:
    items = load_personal_snippets()
    new_items = [x for x in items if x.snippet_id != snippet_id]
    if len(new_items) == len(items):
        return False
    save_personal_snippets(new_items)
    return True
