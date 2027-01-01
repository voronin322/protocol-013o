"""Керування локальними шаблонами в папці templates/."""

from __future__ import annotations

import json
import re
import shutil
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import FieldSpec, TemplateInfo
from .paths import templates_dir

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
TAG_RE = re.compile(r"\{\{\s*([^}\s][^}]*?)\s*\}\}")
VALID_JINJA_IDENT = re.compile(r"^[A-Za-zА-Яа-яІіЇїЄєҐґ_][A-Za-zА-Яа-яІіЇїЄєҐґ0-9_]*$")


def list_templates() -> list[TemplateInfo]:
    """Повертає всі валідні шаблони з templates/<назва>/."""
    root = templates_dir()
    result: list[TemplateInfo] = []
    if not root.exists():
        return result

    for subdir in sorted(root.iterdir()):
        if not subdir.is_dir():
            continue
        docx_path = subdir / "template.docx"
        fields_path = subdir / "fields.json"
        if not (docx_path.exists() and fields_path.exists()):
            continue
        try:
            raw = json.loads(fields_path.read_text(encoding="utf-8"))
            fields = [FieldSpec.from_dict(item) for item in raw.get("fields", [])]
            tabs = list(raw.get("tabs", []))
            for f in fields:
                if f.tab not in tabs:
                    tabs.append(f.tab)
            result.append(
                TemplateInfo(
                    template_id=subdir.name,
                    name=str(raw.get("name", subdir.name)),
                    version=str(raw.get("version", "1.0.0")),
                    description=str(raw.get("description", "")),
                    docx_path=docx_path,
                    fields_path=fields_path,
                    tabs=tabs,
                    fields=fields,
                )
            )
        except Exception:
            continue
    return result


def extract_tags_from_docx(docx_path: Path) -> tuple[list[str], list[str]]:
    """Сканує .docx (document, headers, footers) на теги {{...}}.
    Повертає (унікальні_валідні_теги_у_порядку_появи, невалідні_теги).
    Коректно знаходить навіть теги, розбиті Word між кількома <w:r>.
    """
    seen: list[str] = []
    invalid: list[str] = []

    with zipfile.ZipFile(docx_path, "r") as z:
        xml_parts = [
            name
            for name in z.namelist()
            if name == "word/document.xml"
            or (name.startswith("word/header") and name.endswith(".xml"))
            or (name.startswith("word/footer") and name.endswith(".xml"))
        ]
        # Спочатку document.xml, потім колонтитули
        xml_parts.sort(key=lambda n: (0 if n == "word/document.xml" else 1, n))

        for part_name in xml_parts:
            root = ET.fromstring(z.read(part_name))
            for p in root.findall(".//w:p", NS):
                p_text = "".join(t.text or "" for t in p.findall(".//w:t", NS))
                for m in TAG_RE.finditer(p_text):
                    tag = m.group(1).strip()
                    if not VALID_JINJA_IDENT.match(tag) or "№" in tag:
                        if tag not in invalid:
                            invalid.append(tag)
                    elif tag not in seen:
                        seen.append(tag)

    return seen, invalid


def sanitize_template_id(name: str) -> str:
    """Формує безпечну назву папки для нового шаблону."""
    slug = re.sub(r"[^\w\-]+", "_", name.strip(), flags=re.UNICODE).strip("_")
    return slug or "custom_template"


def add_template(
    template_id: str,
    display_name: str,
    source_docx: Path,
    fields: list[FieldSpec],
    version: str = "1.0.0",
    description: str = "",
) -> TemplateInfo:
    """Копіює .docx і створює fields.json у templates/<template_id>/."""
    safe_id = sanitize_template_id(template_id)
    dest_dir = templates_dir() / safe_id
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_docx = dest_dir / "template.docx"
    dest_json = dest_dir / "fields.json"

    shutil.copy2(source_docx, dest_docx)

    tabs: list[str] = []
    for f in fields:
        if f.tab not in tabs:
            tabs.append(f.tab)

    payload = {
        "name": display_name.strip() or safe_id,
        "version": version,
        "description": description,
        "tabs": tabs,
        "fields": [f.to_dict() for f in fields],
    }
    dest_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return TemplateInfo(
        template_id=safe_id,
        name=payload["name"],
        version=version,
        description=description,
        docx_path=dest_docx,
        fields_path=dest_json,
        tabs=tabs,
        fields=fields,
    )
