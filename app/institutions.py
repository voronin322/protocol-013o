"""Управління закладами охорони здоров'я (зберігаються локально у профілі користувача).
За замовчуванням у списку доступний ДНП «Національний інститут раку»,
користувач може додавати й перемикати будь-які інші заклади.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from .paths import institutions_file


@dataclass
class Institution:
    inst_id: str
    ministry: str
    name: str
    address: str
    edrpou: str  # 8 цифр

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.inst_id,
            "ministry": self.ministry,
            "name": self.name,
            "address": self.address,
            "edrpou": self.edrpou,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Institution":
        return cls(
            inst_id=str(raw.get("id") or uuid.uuid4().hex[:8]),
            ministry=str(raw.get("ministry", "")),
            name=str(raw.get("name", "")),
            address=str(raw.get("address", "")),
            edrpou=str(raw.get("edrpou", "")),
        )

    def to_template_context(self) -> dict[str, str]:
        digits = "".join(ch for ch in self.edrpou if ch.isdigit())[:8]
        ctx: dict[str, str] = {
            "ЗАКЛАД_МІНІСТЕРСТВО": self.ministry,
            "ЗАКЛАД_НАЗВА": self.name,
            "ЗАКЛАД_АДРЕСА": self.address,
        }
        for i in range(1, 9):
            ctx[f"ЄДРПОУ_{i}"] = digits[i - 1] if i - 1 < len(digits) else ""
        return ctx


def default_institution() -> Institution:
    """Стандартний заклад за замовчуванням — ДНП «Національний інститут раку»."""
    return Institution(
        inst_id="default_nir",
        ministry="Міністерство охорони здоров'я України",
        name="Державне некомерційне підприємство «Національний інститут раку»",
        address="03022, м. Київ, вул. Юлії Здановської, 33/43",
        edrpou="02011976",
    )


def load_institutions() -> list[Institution]:
    path = institutions_file()
    if not path.exists():
        items = [default_institution()]
        save_institutions(items)
        return items
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = [Institution.from_dict(x) for x in raw if isinstance(x, dict)]
        # Якщо залишився один порожній дефолтний запис з попередньої версії — заповнюємо стандартом НІР
        if len(items) == 1 and not items[0].name.strip() and not items[0].edrpou.strip():
            items = [default_institution()]
            save_institutions(items)
        return items if items else [default_institution()]
    except Exception:
        return [default_institution()]


def save_institutions(items: list[Institution]) -> None:
    path = institutions_file()
    payload = [x.to_dict() for x in items]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
