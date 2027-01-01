"""Генерація документа «Епікриз в історію хвороби» (.docx) із синхронізацією полів протоколу.
Оформлення: Times New Roman 11 pt, поля 1.5 см, структура за наданими зразками.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from .renderer import _is_meaningful_reason, resolve_cause_of_death_icd


def extract_birth_year(dob_raw: str) -> str:
    """Витягує рік народження з дати (напр. '15.05.1980' -> '1980 р. н.')."""
    m = re.search(r"\b(19\d{2}|20\d{2})\b", dob_raw or "")
    if m:
        return f"{m.group(1)} р. н."
    return (dob_raw or "").strip()


def _set_run_font(run, size_pt: float = 11.0, bold: bool = False, underline: bool = False) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.underline = underline
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn(f"w:{attr}"), "Times New Roman")


def _remove_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "none")
        borders.append(el)
    tblPr.append(borders)


def _set_cell_margins(cell, top=20, bottom=20, left=40, right=40) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tcMar.append(el)
    tcPr.append(tcMar)


def render_epicrisis_history(
    context: Mapping[str, str],
    output_path: Path,
    diag_title: str = "Патологоанатомічний діагноз:",
    include_head_signature: bool = True,
) -> Path:
    """Формує .docx «Епікриз в історію хвороби» із полів протоколу."""
    doc = Document()

    # Поля сторінки A4: компактні 1.2 см зверху/знизу, щоб епікриз із підписами впевнено входив на 1 сторінку
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.2)
    sec.bottom_margin = Cm(1.2)
    sec.left_margin = Cm(1.8)
    sec.right_margin = Cm(1.4)

    # Базовий стиль Normal
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(1.5)
    normal.paragraph_format.line_spacing = 1.05

    def add_p(
        text: str = "",
        align=WD_ALIGN_PARAGRAPH.LEFT,
        bold: bool = False,
        underline: bool = False,
        space_before: float = 0,
        space_after: float = 2,
        first_line_cm: float = 0.0,
    ):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        if first_line_cm:
            p.paragraph_format.first_line_indent = Cm(first_line_cm)
        if text:
            r = p.add_run(text)
            _set_run_font(r, 11.0, bold=bold, underline=underline)
        return p

    # --- Шапка по центру ---
    num = (context.get("НОМЕР_ПРОТОКОЛУ", "") or "").strip()
    dt = (context.get("ДАТА_ПРОТОКОЛУ", "") or "").strip()
    card = (context.get("КАРТА_НОМЕР", "") or "").strip()
    pib = (context.get("ПІБ", "") or "").strip()
    birth_year = (context.get("РІК_НАРОДЖЕННЯ", "") or "").strip() or extract_birth_year(
        context.get("ВІК", "")
    )

    add_p(f"До протоколу розтину № {num} від {dt}".strip(), align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_after=1)
    add_p(f"Історія хвороби № {card}".strip(), align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_after=1)
    if pib:
        add_p(pib, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_after=1)
    if birth_year:
        add_p(birth_year, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_after=6)

    # --- Лікарське свідоцтво про смерть ---
    cert_num = (context.get("СВІДОЦТВО_НОМЕР", "") or "").strip()
    cert_date = (context.get("СВІДОЦТВО_ДАТА", "") or "").strip()
    cert_line = f"Лікарське свідоцтво про смерть № {cert_num}"
    if cert_date:
        cert_line += f" (від {cert_date})"
    add_p(cert_line, bold=True, space_before=4, space_after=3)

    # --- Причини смерті (таблиця без рамок: ліва колонка І./МКХ-10/ІІ., права — текст) ---
    icd_map = resolve_cause_of_death_icd(context)
    reason_rows: list[tuple[str, str]] = []
    for idx, (letter, rtag, icd_tag) in enumerate(
        (
            ("а.", "ПРИЧИНА_1А", "МКХ10_А"),
            ("б.", "ПРИЧИНА_1Б", "МКХ10_Б"),
            ("в.", "ПРИЧИНА_1В", "МКХ10_В"),
            ("г.", "ПРИЧИНА_1Г", "МКХ10_Г"),
        )
    ):
        val = (context.get(rtag, "") or "").strip()
        if not _is_meaningful_reason(val) and idx > 0:
            continue
        left_txt = icd_map.get(icd_tag, "") or ("І." if idx == 0 else "")
        if idx == 0 and icd_map.get(icd_tag, ""):
            left_txt = f"І.  {icd_map[icd_tag]}"
        reason_rows.append((left_txt, f"{letter} {val}".strip()))

    reason_2 = (context.get("ПРИЧИНА_2", "") or "").strip() or "–"
    reason_rows.append(("ІІ.", reason_2))

    tbl_r = doc.add_table(rows=len(reason_rows), cols=2)
    tbl_r.alignment = WD_TABLE_ALIGNMENT.LEFT
    _remove_table_borders(tbl_r)
    for row_obj, (left_val, right_val) in zip(tbl_r.rows, reason_rows):
        c0, c1 = row_obj.cells[0], row_obj.cells[1]
        c0.width = Cm(2.2)
        c1.width = Cm(15.3)
        _set_cell_margins(c0, top=15, bottom=15, left=0, right=40)
        _set_cell_margins(c1, top=15, bottom=15, left=20, right=0)
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(1)
        _set_run_font(p0.add_run(left_val), 11.0)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(1)
        _set_run_font(p1.add_run(right_val), 11.0)

    # --- Патологоанатомічний діагноз ---
    add_p(diag_title, bold=True, underline=True, space_before=6, space_after=3)
    diag_text = (context.get("ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ", "") or "").replace("\r\n", "\n").replace("\r", "\n")
    for line in diag_text.split("\n"):
        if not line.strip():
            continue
        p = add_p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2)
        # Виділяємо жирним стандартні префікси (Основне захворювання:, Ускладнення:, Супутні:)
        m = re.match(r"^((?:[ІI]{1,3}\.\s*)?(?:Основн[еий][^:]*|Ускладнення[^:]*|Супутн[ійі][^:]*):)\s*(.*)$", line.strip())
        if m:
            _set_run_font(p.add_run(m.group(1) + " "), 11.0, bold=True)
            _set_run_font(p.add_run(m.group(2)), 11.0, bold=False)
        else:
            _set_run_font(p.add_run(line.strip()), 11.0, bold=False)

    # --- Клініко-патологоанатомічний епікриз ---
    add_p("Клініко-патологоанатомічний епікриз:", bold=True, underline=True, space_before=6, space_after=3)
    epic_text = (context.get("КП_ЕПІКРИЗ", "") or "").replace("\r\n", "\n").replace("\r", "\n")
    for line in epic_text.split("\n"):
        if not line.strip():
            continue
        p = add_p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2, first_line_cm=1.0)
        m = re.match(r"^(На розтині:)\s*(.*)$", line.strip())
        if m:
            _set_run_font(p.add_run(m.group(1) + " "), 11.0, bold=True)
            _set_run_font(p.add_run(m.group(2)), 11.0, bold=False)
        else:
            _set_run_font(p.add_run(line.strip()), 11.0, bold=False)

    # --- Підписи ---
    add_p("", space_before=4, space_after=0)
    sig_rows = [("Лікар-патологоанатом", (context.get("ПАТОЛОГОАНАТОМ", "") or "").strip())]
    if include_head_signature:
        sig_rows.append(
            ("Зав. Патологоанатомічного відділення", (context.get("ЗАВ_ВІДДІЛЕННЯ", "") or "").strip())
        )
    tbl_s = doc.add_table(rows=len(sig_rows), cols=2)
    tbl_s.alignment = WD_TABLE_ALIGNMENT.LEFT
    _remove_table_borders(tbl_s)
    for row_obj, (role_lbl, person_name) in zip(tbl_s.rows, sig_rows):
        c0, c1 = row_obj.cells[0], row_obj.cells[1]
        c0.width = Cm(11.0)
        c1.width = Cm(6.5)
        _set_cell_margins(c0, top=40, bottom=40, left=0, right=40)
        _set_cell_margins(c1, top=40, bottom=40, left=40, right=0)
        p0 = c0.paragraphs[0]
        _set_run_font(p0.add_run(role_lbl), 11.0)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _set_run_font(p1.add_run(person_name), 11.0)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path
