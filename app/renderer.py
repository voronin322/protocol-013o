"""Рендеринг DOCX-шаблонів через docxtpl (autoescape=True), багаторядкові абзаци,
підкреслення причин розбіжності у п. 18, розміщення МКХ-10 у частині I причини смерті
та точний підрахунок сторінок протокольної частини через встановлений Microsoft Word (COM).
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from docxtpl import DocxTemplate
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
W = f"{{{W_NS}}}"
XML_SPACE = f"{{{XML_NS}}}space"

PARA_SPLIT_MARKER = "\uE000\uE001PARA\uE001\uE000"

DISCREPANCY_PHRASES = {
    "1": r"об[’']єктивні труднощі діагностики\s*[–-]\s*1",
    "2": r"короткочасне перебування у лікарні\s*[–-]\s*2",
    "3": r"недообстеження хворого\s*[–-]\s*3",
    "4": r"переоцінка даних обстеження\s*[–-]\s*4",
    "5": r"рідкісне захворювання\s*[–-]\s*5",
    "6": r"неправильне оформлення діагнозу\s*[–-]\s*6",
}


@dataclass
class RenderReport:
    output_path: Path
    protocol_pages: int | None
    total_pages: int | None
    word_used: bool
    word_warning: str = ""


def _normalize_newlines(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _is_meaningful_reason(val: str) -> bool:
    """Рядок причини смерті вважається заповненим, лише якщо там не порожньо і не прочерк (-, –, —)."""
    s = (val or "").strip()
    if not s:
        return False
    if re.fullmatch(r"[\-–—_.\s]+", s):
        return False
    if s.lower() in ("немає", "відсутні", "відсутня", "н/д"):
        return False
    return True


def resolve_cause_of_death_icd(context: Mapping[str, str]) -> dict[str, str]:
    """Визначає, біля якого рядка частини I (а, б, в, г) ставити код МКХ-10.
    Код ставиться у квадратик біля останнього реально заповненого рядка (прочерки '-' ігноруються);
    інші 3 порожні.
    """
    icd_code = (context.get("МКХ10", "") or "").strip()
    rows = [
        ("ПРИЧИНА_1А", "МКХ10_А"),
        ("ПРИЧИНА_1Б", "МКХ10_Б"),
        ("ПРИЧИНА_1В", "МКХ10_В"),
        ("ПРИЧИНА_1Г", "МКХ10_Г"),
    ]
    result = {icd_tag: "" for _, icd_tag in rows}
    if not icd_code:
        return result

    last_filled_icd_tag: str | None = None
    for reason_tag, icd_tag in rows:
        if _is_meaningful_reason(context.get(reason_tag, "")):
            last_filled_icd_tag = icd_tag

    if last_filled_icd_tag is not None:
        result[last_filled_icd_tag] = icd_code
    return result


def _apply_discrepancy_underlines(container: etree._Element, selected_raw: str) -> None:
    """Підкреслює вибрані причини розбіжності діагнозів (1–6) у блоці 18."""
    codes = {ch for ch in re.findall(r"[1-6]", selected_raw or "")}
    if not codes:
        return

    active_patterns = [
        re.compile(DISCREPANCY_PHRASES[c], re.I) for c in sorted(codes) if c in DISCREPANCY_PHRASES
    ]
    if not active_patterns:
        return

    for p in container.findall(f".//{W}p"):
        full_text = "".join(t.text or "" for t in p.findall(f".//{W}t"))
        if not full_text:
            continue
        # Шукаємо діапазони збігів у тексті абзацу
        spans: list[tuple[int, int]] = []
        for pat in active_patterns:
            for m in pat.finditer(full_text):
                spans.append((m.start(), m.end()))
        if not spans:
            continue

        spans.sort()
        # Беремо rPr першого run для збереження шрифту/кегля
        runs = p.findall(f"{W}r")
        base_rpr = runs[0].find(f"{W}rPr") if runs else None
        for r in runs:
            p.remove(r)

        def add_run(seg: str, underline: bool) -> None:
            if not seg:
                return
            r = etree.SubElement(p, f"{W}r")
            rpr = deepcopy(base_rpr) if base_rpr is not None else etree.Element(f"{W}rPr")
            u_el = rpr.find(f"{W}u")
            if underline:
                if u_el is None:
                    u_el = etree.SubElement(rpr, f"{W}u")
                u_el.set(f"{W}val", "single")
            else:
                if u_el is not None:
                    rpr.remove(u_el)
            r.append(rpr)
            t = etree.SubElement(r, f"{W}t")
            t.set(XML_SPACE, "preserve")
            t.text = seg

        pos = 0
        for s, e in spans:
            if s > pos:
                add_run(full_text[pos:s], False)
            add_run(full_text[s:e], True)
            pos = e
        if pos < len(full_text):
            add_run(full_text[pos:], False)


def _split_marked_paragraphs(container: etree._Element) -> None:
    """Розбиває абзаци з маркером PARA_SPLIT_MARKER на окремі <w:p>."""
    paragraphs = list(container.findall(f".//{W}p"))
    for p in paragraphs:
        full_text = "".join(t.text or "" for t in p.findall(f".//{W}t"))
        if PARA_SPLIT_MARKER not in full_text:
            continue

        parent = p.getparent()
        if parent is None:
            continue

        p_pr = p.find(f"{W}pPr")
        new_para_children: list[list[etree._Element]] = [[]]

        for child in list(p):
            if child.tag == f"{W}pPr":
                continue
            if child.tag != f"{W}r":
                new_para_children[-1].append(deepcopy(child))
                continue

            run_text = "".join(t.text or "" for t in child.findall(f".//{W}t"))
            if PARA_SPLIT_MARKER not in run_text:
                new_para_children[-1].append(deepcopy(child))
                continue

            r_pr = child.find(f"{W}rPr")
            for sub in child:
                if sub.tag == f"{W}rPr":
                    continue
                if sub.tag == f"{W}t":
                    text_val = sub.text or ""
                    if PARA_SPLIT_MARKER in text_val:
                        segments = text_val.split(PARA_SPLIT_MARKER)
                        for seg_idx, seg in enumerate(segments):
                            if seg_idx > 0:
                                new_para_children.append([])
                            if seg:
                                new_r = etree.Element(f"{W}r")
                                if r_pr is not None:
                                    new_r.append(deepcopy(r_pr))
                                new_t = etree.SubElement(new_r, f"{W}t")
                                new_t.set(XML_SPACE, "preserve")
                                new_t.text = seg
                                new_para_children[-1].append(new_r)
                    else:
                        new_r = etree.Element(f"{W}r")
                        if r_pr is not None:
                            new_r.append(deepcopy(r_pr))
                        new_r.append(deepcopy(sub))
                        new_para_children[-1].append(new_r)
                else:
                    new_r = etree.Element(f"{W}r")
                    if r_pr is not None:
                        new_r.append(deepcopy(r_pr))
                    new_r.append(deepcopy(sub))
                    new_para_children[-1].append(new_r)

        insert_pos = parent.index(p)
        for children_list in new_para_children:
            new_p = etree.Element(f"{W}p")
            if p_pr is not None:
                new_p.append(deepcopy(p_pr))
            for ch in children_list:
                new_p.append(ch)
            parent.insert(insert_pos, new_p)
            insert_pos += 1

        parent.remove(p)


def render_protocol(
    template_path: Path,
    context: Mapping[str, str],
    output_path: Path,
) -> Path:
    """Рендерить шаблон із контекстом (autoescape=True) і зберігає .docx."""
    merged = dict(context)
    merged.update(resolve_cause_of_death_icd(merged))

    render_ctx: dict[str, str] = {}
    for key, val in merged.items():
        text = "" if val is None else str(val)
        normalized = _normalize_newlines(text)
        if "\n" in normalized:
            render_ctx[key] = normalized.replace("\n", PARA_SPLIT_MARKER)
        else:
            render_ctx[key] = normalized

    tpl = DocxTemplate(str(template_path))
    tpl.render(render_ctx, autoescape=True)

    doc = tpl.docx
    _split_marked_paragraphs(doc.element.body)
    _apply_discrepancy_underlines(doc.element.body, merged.get("ПРИЧИНИ_ПІДКРЕСЛЕННЯ", ""))

    for section in doc.sections:
        for part in (
            section.header,
            section.first_page_header,
            section.even_page_header,
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        ):
            if part is not None and not part.is_linked_to_previous:
                _split_marked_paragraphs(part._element)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tpl.save(str(output_path))
    return output_path


def count_protocol_pages_word(docx_path: Path) -> tuple[int, int]:
    """Визначає через встановлений Microsoft Word (COM):
    (кількість_сторінок_протокольної_частини_від_п22, загальна_кількість_сторінок).
    """
    import pythoncom
    import win32com.client

    WD_STATISTIC_PAGES = 2
    WD_ACTIVE_END_PAGE_NUMBER = 3

    pythoncom.CoInitialize()
    word = None
    doc = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        doc = word.Documents.Open(str(docx_path.resolve()), ReadOnly=True)
        doc.Repaginate()
        total_pages = int(doc.ComputeStatistics(WD_STATISTIC_PAGES))

        rng = doc.Content
        find = rng.Find
        find.ClearFormatting()
        found = find.Execute(FindText="22. Результати")
        if found:
            page_22 = int(rng.Information(WD_ACTIVE_END_PAGE_NUMBER))
            protocol_pages = max(1, total_pages - page_22 + 1)
        else:
            raise RuntimeError("У документі не знайдено заголовок пункту 22.")

        return protocol_pages, total_pages
    finally:
        if doc is not None:
            try:
                doc.Close(False)
            except Exception:
                pass
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass
        pythoncom.CoUninitialize()


def render_protocol_with_page_count(
    template_path: Path,
    context: Mapping[str, str],
    output_path: Path,
    auto_count_pages: bool = True,
) -> RenderReport:
    """Рендерить DOCX і автоматично рахує кількість сторінок протокольної частини через MS Word COM."""
    ctx = dict(context)
    user_pages = (ctx.get("СТОРІНОК", "") or "").strip()

    if not auto_count_pages:
        render_protocol(template_path, ctx, output_path)
        return RenderReport(
            output_path=output_path,
            protocol_pages=None,
            total_pages=None,
            word_used=False,
        )

    first_ctx = dict(ctx)
    if not user_pages:
        first_ctx["СТОРІНОК"] = "1"
    render_protocol(template_path, first_ctx, output_path)

    try:
        pages_1, total_1 = count_protocol_pages_word(output_path)
    except Exception as exc:
        if not user_pages:
            render_protocol(template_path, ctx, output_path)
        return RenderReport(
            output_path=output_path,
            protocol_pages=None,
            total_pages=None,
            word_used=False,
            word_warning=(
                "Microsoft Word недоступний для автоматичного підрахунку сторінок "
                f"протокольної частини ({exc}). Вкажіть кількість сторінок вручну у вкладці «Кінцеве»."
            ),
        )

    ctx["СТОРІНОК"] = str(pages_1)
    render_protocol(template_path, ctx, output_path)
    try:
        pages_2, total_2 = count_protocol_pages_word(output_path)
        if pages_2 != pages_1:
            ctx["СТОРІНОК"] = str(pages_2)
            render_protocol(template_path, ctx, output_path)
            pages_1, total_1 = pages_2, total_2
    except Exception:
        pass

    return RenderReport(
        output_path=output_path,
        protocol_pages=pages_1,
        total_pages=total_1,
        word_used=True,
    )
