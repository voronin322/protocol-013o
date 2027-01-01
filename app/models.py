"""Моделі даних шаблонів, полів та налаштувань."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import DEFAULT_GITHUB_REPO, DEFAULT_MANIFEST_URL
from .paths import settings_file


@dataclass
class FieldSpec:
    tag: str
    label: str
    field_type: str = "text"  # text | textarea | textarea_large | choice
    tab: str = "Загальне"
    order: int = 0
    placeholder: str = ""
    options: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FieldSpec":
        return cls(
            tag=str(data["tag"]),
            label=str(data.get("label", data["tag"])),
            field_type=str(data.get("type", "text")),
            tab=str(data.get("tab", "Загальне")),
            order=int(data.get("order", 0)),
            placeholder=str(data.get("placeholder", "")),
            options=list(data.get("options", [])),
        )

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "tag": self.tag,
            "label": self.label,
            "type": self.field_type,
            "tab": self.tab,
            "order": self.order,
        }
        if self.placeholder:
            d["placeholder"] = self.placeholder
        if self.options:
            d["options"] = self.options
        return d


@dataclass
class TemplateInfo:
    template_id: str
    name: str
    version: str
    description: str
    docx_path: Path
    fields_path: Path
    tabs: list[str]
    fields: list[FieldSpec]


@dataclass
class AppSettings:
    manifest_url: str = DEFAULT_MANIFEST_URL
    github_repo: str = DEFAULT_GITHUB_REPO
    last_template_id: str = "form_013o"
    last_export_dir: str = ""
    last_draft_dir: str = ""
    theme: str = "light"  # light | dark
    selected_institution_id: str = ""

    @classmethod
    def load(cls) -> "AppSettings":
        path = settings_file()
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return cls(
                manifest_url=str(raw.get("manifest_url", DEFAULT_MANIFEST_URL)) or DEFAULT_MANIFEST_URL,
                github_repo=str(raw.get("github_repo", DEFAULT_GITHUB_REPO)) or DEFAULT_GITHUB_REPO,
                last_template_id=str(raw.get("last_template_id", "form_013o")),
                last_export_dir=str(raw.get("last_export_dir", "")),
                last_draft_dir=str(raw.get("last_draft_dir", "")),
                theme=str(raw.get("theme", "light")) if raw.get("theme") in ("light", "dark") else "light",
                selected_institution_id=str(raw.get("selected_institution_id", "")),
            )
        except Exception:
            return cls()

    def save(self) -> None:
        path = settings_file()
        data = {
            "manifest_url": self.manifest_url,
            "github_repo": self.github_repo,
            "last_template_id": self.last_template_id,
            "last_export_dir": self.last_export_dir,
            "last_draft_dir": self.last_draft_dir,
            "theme": self.theme,
            "selected_institution_id": self.selected_institution_id,
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
