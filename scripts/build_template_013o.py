"""Створює чистий шаблон templates/form_013o/template.docx і fields.json (v2.1.0)
з копії оригінального зразка (оригінал не змінюється).
Уніфікує шрифти (Times New Roman), кеглі, виправляє блок 18 (підкреслення 1-6)
та квадратики МКХ-10 (9 pt в один рядок).
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W_NS}

PREFIXES = {
    "w": W_NS,
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "o": "urn:schemas-microsoft-com:office:office",
    "v": "urn:schemas-microsoft-com:vml",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
    "w16": "http://schemas.microsoft.com/office/word/2018/wordml",
    "w16cid": "http://schemas.openxmlformats.org/office/word/2016/wordml/cid",
    "w16cex": "http://schemas.microsoft.com/office/word/2018/wordml/cex",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "w10": "urn:schemas-microsoft-com:office:word",
    "wne": "http://schemas.microsoft.com/office/word/2006/wordml",
    "sl": "http://schemas.openxmlformats.org/schemaLibrary/2006/main",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
}
for pfx, uri in PREFIXES.items():
    ET.register_namespace(pfx, uri)


def qn(tag: str) -> str:
    pfx, local = tag.split(":")
    if pfx == "xml":
        return f"{{{XML_NS}}}{local}"
    return f"{{{PREFIXES[pfx]}}}{local}"


def ensure_rpr_font(rpr: ET.Element, font_name: str = "Times New Roman", sz: str | None = None) -> None:
    rf = rpr.find("w:rFonts", NS)
    if rf is None:
        rf = ET.Element(qn("w:rFonts"))
        rpr.insert(0, rf)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn(f"w:{attr}"), font_name)
    if sz is not None:
        for stag in ("w:sz", "w:szCs"):
            el = rpr.find(stag, NS)
            if el is None:
                el = ET.SubElement(rpr, qn(stag))
            el.set(qn("w:val"), sz)


def set_paragraph_runs(
    p: ET.Element,
    segments: list[tuple[str, bool]],
    sz: str = "22",
) -> None:
    """Замінює runs в абзаці списком сегментів (текст, bold) із єдиним шрифтом Times New Roman."""
    runs = p.findall("w:r", NS)
    for r in runs:
        p.remove(r)

    for text, is_bold in segments:
        new_r = ET.SubElement(p, qn("w:r"))
        rpr = ET.SubElement(new_r, qn("w:rPr"))
        ensure_rpr_font(rpr, "Times New Roman", sz=sz)
        b_val = "1" if is_bold else "0"
        for btag in ("w:b", "w:bCs"):
            bel = ET.SubElement(rpr, qn(btag))
            bel.set(qn("w:val"), b_val)
        parts = text.split("\t")
        for idx, part in enumerate(parts):
            if idx > 0:
                ET.SubElement(new_r, qn("w:tab"))
            if part or len(parts) == 1:
                t = ET.SubElement(new_r, qn("w:t"))
                t.set(qn("xml:space"), "preserve")
                t.text = part


def set_cell_heading_and_body(tc: ET.Element, heading: str, body_tag: str, sz: str = "22") -> None:
    """Робить у комірці два абзаци: 1-й — жирний заголовок розділу з двокрапкою, 2-й — текст тегу з нового рядка."""
    ps = tc.findall("w:p", NS)
    p0 = ps[0]
    for extra in ps[1:]:
        tc.remove(extra)
    set_paragraph_runs(p0, [(heading, True)], sz=sz)
    p1 = ET.SubElement(tc, qn("w:p"))
    pPr0 = p0.find("w:pPr", NS)
    if pPr0 is not None:
        p1.append(ET.fromstring(ET.tostring(pPr0, encoding="utf-8")))
    set_paragraph_runs(p1, [(body_tag, False)], sz=sz)


def set_paragraph_text(
    p: ET.Element,
    text: str,
    keep_first_rpr: bool = True,
    sz: str | None = None,
) -> None:
    runs = p.findall("w:r", NS)
    rpr_copy = None
    if keep_first_rpr and runs:
        rpr = runs[0].find("w:rPr", NS)
        if rpr is not None:
            rpr_copy = ET.fromstring(ET.tostring(rpr, encoding="utf-8"))
    if rpr_copy is None:
        rpr_copy = ET.Element(qn("w:rPr"))
    ensure_rpr_font(rpr_copy, "Times New Roman", sz=sz)

    for r in runs:
        p.remove(r)

    new_r = ET.SubElement(p, qn("w:r"))
    new_r.append(rpr_copy)
    parts = text.split("\t")
    for idx, part in enumerate(parts):
        if idx > 0:
            ET.SubElement(new_r, qn("w:tab"))
        if part or len(parts) == 1:
            t = ET.SubElement(new_r, qn("w:t"))
            t.set(qn("xml:space"), "preserve")
            t.text = part


def replace_last_run_text(p: ET.Element, text: str, sz: str = "22") -> None:
    runs = p.findall("w:r", NS)
    if not runs:
        set_paragraph_text(p, text, sz=sz)
        return
    target = runs[-1]
    rpr = target.find("w:rPr", NS)
    rpr_copy = ET.fromstring(ET.tostring(rpr, encoding="utf-8")) if rpr is not None else ET.Element(qn("w:rPr"))
    ensure_rpr_font(rpr_copy, "Times New Roman", sz=sz)
    for ch in list(target):
        target.remove(ch)
    target.append(rpr_copy)
    t = ET.SubElement(target, qn("w:t"))
    t.set(qn("xml:space"), "preserve")
    t.text = text


def center_paragraph_clean(p: ET.Element) -> None:
    pPr = p.find("w:pPr", NS)
    if pPr is None:
        pPr = ET.Element(qn("w:pPr"))
        p.insert(0, pPr)
    ind = pPr.find("w:ind", NS)
    if ind is not None:
        pPr.remove(ind)
    jc = pPr.find("w:jc", NS)
    if jc is None:
        jc = ET.SubElement(pPr, qn("w:jc"))
    jc.set(qn("w:val"), "center")


def unify_all_fonts(root: ET.Element, font_name: str = "Times New Roman") -> None:
    """Приводить усі шрифти у XML до єдиного Times New Roman."""
    for rf in root.findall(".//w:rFonts", NS):
        for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
            rf.set(qn(f"w:{attr}"), font_name)
    for r in root.findall(".//w:r", NS):
        rpr = r.find("w:rPr", NS)
        if rpr is None:
            rpr = ET.Element(qn("w:rPr"))
            r.insert(0, rpr)
        ensure_rpr_font(rpr, font_name)


def patch_styles(xml_bytes: bytes) -> bytes:
    """Встановлює Times New Roman 11 pt (sz=22) як єдиний базовий шрифт документа."""
    root = ET.fromstring(xml_bytes)
    doc_def = root.find("w:docDefaults", NS)
    if doc_def is not None:
        rpr_def = doc_def.find("w:rPrDefault/w:rPr", NS)
        if rpr_def is not None:
            ensure_rpr_font(rpr_def, "Times New Roman", sz="22")
    unify_all_fonts(root, "Times New Roman")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def clean_table_xml(root: ET.Element) -> None:
    for trPr in root.findall(".//w:trPr", NS):
        for tag in ("w:tblHeader", "w:cantSplit"):
            el = trPr.find(tag, NS)
            if el is not None:
                val = el.attrib.get(qn("w:val"), "1")
                if val in ("0", "false"):
                    trPr.remove(el)

    for el in root.iter():
        for attr_name in (qn("w:w"), qn("w:val")):
            if attr_name in el.attrib:
                val = el.attrib[attr_name]
                if re.match(r"^\d+\.\d+$", val):
                    el.attrib[attr_name] = str(round(float(val)))


def patch_header1(xml_bytes: bytes) -> bytes:
    root = ET.fromstring(xml_bytes)
    p = root.find(".//w:p", NS)
    if p is not None:
        set_paragraph_text(
            p,
            "Продовження протоколу патологоанатомічного дослідження: № {{НОМЕР_ПРОТОКОЛУ}} від {{ДАТА_ПРОТОКОЛУ}}",
            sz="22",
        )
    unify_all_fonts(root, "Times New Roman")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def patch_footer(xml_bytes: bytes) -> bytes:
    root = ET.fromstring(xml_bytes)
    for t in root.findall(".//w:t", NS):
        if t.text is None:
            continue
        if t.text.strip() in ("7/26", "{{НОМЕР_ПРОТОКОЛУ}}"):
            t.text = "{{НОМЕР_ПРОТОКОЛУ}}"
        elif "жовтня 2026" in t.text or t.text.strip() == "{{ДАТА_ПРОТОКОЛУ}}":
            t.text = "{{ДАТА_ПРОТОКОЛУ}}"
    unify_all_fonts(root, "Times New Roman")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def patch_document(xml_bytes: bytes) -> bytes:
    root = ET.fromstring(xml_bytes)
    clean_table_xml(root)

    body = root.find("w:body", NS)
    tbls = body.findall("w:tbl", NS)
    t1 = tbls[1].findall("w:tr", NS)
    t2 = tbls[2].findall("w:tr", NS)

    def cell_ps(rows, r_idx, c_idx=0):
        return rows[r_idx].findall("w:tc", NS)[c_idx].findall("w:p", NS)

    # --- Шапка форми: Заклад охорони здоров'я ---
    set_paragraph_text(cell_ps(t1, 2, 1)[0], "{{ЗАКЛАД_МІНІСТЕРСТВО}}")
    ps_inst = cell_ps(t1, 4, 1)
    set_paragraph_text(ps_inst[0], "{{ЗАКЛАД_НАЗВА}}")
    if len(ps_inst) > 1:
        set_paragraph_text(ps_inst[1], "{{ЗАКЛАД_АДРЕСА}}")
    for idx in range(1, 9):
        set_paragraph_text(cell_ps(t1, 5, idx)[0], f"{{{{ЄДРПОУ_{idx}}}}}")

    # --- Таблиця 1 (основна форма) ---
    ps = cell_ps(t1, 7)
    set_paragraph_text(ps[2], "патолого-анатомічного дослідження № {{НОМЕР_ПРОТОКОЛУ}}", sz="22")
    set_paragraph_text(ps[3], "{{ДАТА_ПРОТОКОЛУ}}", sz="22")

    set_paragraph_runs(cell_ps(t1, 8)[0], [("Карта стаціонарного хворого № ", True), ("{{КАРТА_НОМЕР}}", False)], sz="22")
    set_paragraph_runs(cell_ps(t1, 9)[0], [("1. Прізвище, ім’я, по батькові померлого: ", True), ("{{ПІБ}}", False)], sz="22")
    set_paragraph_runs(
        cell_ps(t1, 10)[0],
        [("2. Стать: ", True), ("{{СТАТЬ}}. ", False), ("3. Дата народження: ", True), ("{{ВІК}}", False)],
        sz="22",
    )
    set_paragraph_runs(cell_ps(t1, 11)[0], [("4. Місце проживання: ", True), ("{{ПРОЖИВАННЯ}}", False)], sz="22")
    set_paragraph_runs(cell_ps(t1, 12)[0], [("5. Професія (посада): ", True), ("{{ПРОФЕСІЯ}}", False)], sz="22")
    set_paragraph_runs(cell_ps(t1, 13)[0], [("6. Доставлений(а): ", True), ("{{ДОСТАВЛЕНИЙ}}", False)], sz="22")
    set_paragraph_runs(
        cell_ps(t1, 14)[0],
        [("7. Проведено ліжко-днів: ", True), ("{{ЛІЖКО_ДНІВ}}", False)],
        sz="22",
    )
    # Розносимо п. 7 і п. 8 на окремі рядки таблиці (клонуємо рядок 14 для п. 8)
    row14 = t1[14]
    row_p8 = ET.fromstring(ET.tostring(row14, encoding="utf-8"))
    set_paragraph_runs(
        row_p8.findall("w:tc", NS)[0].findall("w:p", NS)[0],
        [("8. Дата смерті: ", True), ("{{ДАТА_СМЕРТІ}}", False)],
        sz="22",
    )
    tbl1_el = tbls[1]
    tbl1_el.insert(list(tbl1_el).index(row14) + 1, row_p8)
    set_paragraph_runs(cell_ps(t1, 15)[0], [("9. Дата розтину: ", True), ("{{ДАТА_РОЗТИНУ}}", False)], sz="22")
    set_paragraph_runs(cell_ps(t1, 16)[0], [("10. Лікуючий лікар: ", True), ("{{ЛІКУЮЧИЙ_ЛІКАР}}", False)], sz="22")
    set_paragraph_runs(cell_ps(t1, 17)[0], [("11. Були присутні на розтині: ", True), ("{{ПРИСУТНІ}}", False)], sz="22")

    # Розділи 12–17: жирний заголовок із двокрапкою + текст з нового рядка
    set_cell_heading_and_body(
        t1[18].findall("w:tc", NS)[0],
        "12. Діагноз закладу, що направив:",
        "{{ДІАГНОЗ_НАПРАВ}}",
    )
    set_cell_heading_and_body(
        t1[19].findall("w:tc", NS)[0],
        "13. Діагноз при надходженні:",
        "{{ДІАГНОЗ_НАДХОДЖ}}",
    )
    set_cell_heading_and_body(
        t1[20].findall("w:tc", NS)[0],
        "14. Клінічний діагноз у стаціонарі і дата його встановлення:",
        "{{КЛІНІЧНИЙ_ДІАГНОЗ}}",
    )
    set_cell_heading_and_body(
        t1[21].findall("w:tc", NS)[0],
        "15. Заключний діагноз і дата його встановлення (основне захворювання, ускладнення, супутні захворювання):",
        "{{ЗАКЛЮЧНИЙ_ДІАГНОЗ}}",
    )
    set_cell_heading_and_body(
        t1[22].findall("w:tc", NS)[0],
        "16. Патолого-анатомічний діагноз (основне захворювання, ускладнення, супутні захворювання):",
        "{{ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ}}",
    )
    set_cell_heading_and_body(
        t1[23].findall("w:tc", NS)[0],
        "17. Результати клінічно-лабораторних досліджень:",
        "{{ЛАБОРАТОРНІ_ДОСЛІДЖЕННЯ}}",
    )

    # R24: п. 18 Помилки клінічної діагностики
    ps18 = cell_ps(t1, 24)
    set_paragraph_runs(ps18[0], [("18. Помилки клінічної діагностики (підкреслити, вписати):", True)], sz="22")
    set_paragraph_text(ps18[2], "за основним захворюванням\t{{РОЗБІЖНІСТЬ_ОСНОВНИЙ}}", sz="22")
    set_paragraph_text(ps18[3], "за ускладненнями\t\t\t{{РОЗБІЖНІСТЬ_УСКЛАДНЕННЯ}}", sz="22")
    set_paragraph_text(ps18[4], "за супутніми захворюваннями\t{{РОЗБІЖНІСТЬ_СУПУТНІЙ}}", sz="22")
    set_paragraph_text(ps18[6], "основного захворювання\t\t{{ПІЗНЯ_ОСНОВНИЙ}}", sz="22")
    set_paragraph_text(ps18[7], "смертельного ускладнення\t\t{{ПІЗНЯ_УСКЛАДНЕННЯ}}", sz="22")
    set_paragraph_text(ps18[8], "Причини розбіжності діагнозів:", sz="22")

    # R25: п. 19 Причина смерті + номер і дата свідоцтва про смерть
    set_paragraph_runs(
        cell_ps(t1, 25)[0],
        [
            ("19. Причина смерті ", True),
            (
                "(із пункту 11 облікової форми № 106/о “Лікарське свідоцтво про смерть”"
                "{% if СВІДОЦТВО_НОМЕР %} № {{СВІДОЦТВО_НОМЕР}}{% endif %}"
                "{% if СВІДОЦТВО_ДАТА %} від {{СВІДОЦТВО_ДАТА}}{% endif %}):",
                False,
            ),
        ],
        sz="22",
    )

    # Прибираємо зайву горизонтальну полоску зліва під першим квадратиком МКХ-10 (t1[27] c0 top border)
    tc_stray = t1[27].findall("w:tc", NS)[0]
    bdr_top = tc_stray.find(".//w:tcBorders/w:top", NS)
    if bdr_top is not None:
        bdr_top.set(qn("w:val"), "nil")
        bdr_top.set(qn("w:sz"), "0")

    # R26..R38: п. 19 Причина смерті + 4 квадратики МКХ-10 (9 pt = sz 18, щоб C19.0 вліз в 1 рядок!)
    for row_idx, icd_tag in ((26, "{{МКХ10_А}}"), (28, "{{МКХ10_Б}}"), (30, "{{МКХ10_В}}"), (32, "{{МКХ10_Г}}")):
        p_box = cell_ps(t1, row_idx, 1)[0]
        set_paragraph_text(p_box, icd_tag, sz="18")
        center_paragraph_clean(p_box)

    set_paragraph_text(cell_ps(t1, 26, 4)[0], "{{ПРИЧИНА_1А}}", sz="22")
    set_paragraph_text(cell_ps(t1, 28, 4)[0], "{{ПРИЧИНА_1Б}}", sz="22")
    set_paragraph_text(cell_ps(t1, 30, 4)[0], "{{ПРИЧИНА_1В}}", sz="22")
    set_paragraph_text(cell_ps(t1, 32, 4)[0], "{{ПРИЧИНА_1Г}}", sz="22")
    set_paragraph_text(cell_ps(t1, 35, 4)[0], "{{ПРИЧИНА_2}}", sz="22")
    set_paragraph_text(cell_ps(t1, 36, 4)[1], "{{АКУШЕРСЬКИЙ_АНАМНЕЗ}}", sz="22")
    p_icd_bottom = cell_ps(t1, 38, 0)[0]
    set_paragraph_text(p_icd_bottom, "{{МКХ10}}", sz="22")
    center_paragraph_clean(p_icd_bottom)

    # R39: п. 20-21 Епікриз (жирний заголовок + текст з нового рядка)
    ps39 = cell_ps(t1, 39)
    set_paragraph_runs(ps39[0], [("20-21. Клінічно-патолого-анатомічний епікриз:", True)], sz="22")
    set_paragraph_runs(ps39[1], [("{{КП_ЕПІКРИЗ}}", False)], sz="22")

    # R40..R41 (один пробіл замість \t\t + відмінювання сторінці/сторінках)
    set_paragraph_text(
        cell_ps(t1, 40)[0],
        "Протокольна частина на {{СТОРІНОК}} "
        "{% if (СТОРІНОК|string).strip().endswith('1') and not (СТОРІНОК|string).strip().endswith('11') %}"
        "сторінці{% else %}сторінках{% endif %} додається.",
        sz="22",
    )
    set_paragraph_text(cell_ps(t1, 41, 1)[0], "{{ПАТОЛОГОАНАТОМ}}", sz="22")
    set_paragraph_text(cell_ps(t1, 41, 3)[0], "{{ЗАВ_ВІДДІЛЕННЯ}}", sz="22")

    # --- Таблиця 2 (протокольна частина, п. 22–25) ---
    # Ставимо pageBreakBefore саме на мікро-абзац МІЖ Таблицею 1 і Таблицею 2 (а НЕ на саму Таблицю 2):
    # - якщо Таблиця 1 закінчується посередині сторінки -> цей абзац переносить Таблицю 2 на наступну сторінку;
    # - якщо Таблиця 1 закінчується впритул до самого низу сторінки -> цей абзац уже опиняється на початку
    #   наступної сторінки, тому pageBreakBefore НЕ створює порожньої сторінки, і Таблиця 2 починається одразу там!
    for child in list(body):
        if child.tag == qn("w:p"):
            for br in list(child.findall(".//w:br", NS)):
                if br.attrib.get(qn("w:type")) == "page":
                    for r in child.findall("w:r", NS):
                        if br in list(r):
                            r.remove(br)
                    pPr_sep = child.find("w:pPr", NS)
                    if pPr_sep is None:
                        pPr_sep = ET.Element(qn("w:pPr"))
                        child.insert(0, pPr_sep)
                    if pPr_sep.find("w:pageBreakBefore", NS) is None:
                        ET.SubElement(pPr_sep, qn("w:pageBreakBefore"))
                    sp = pPr_sep.find("w:spacing", NS)
                    if sp is None:
                        sp = ET.SubElement(pPr_sep, qn("w:spacing"))
                    sp.set(qn("w:before"), "0")
                    sp.set(qn("w:after"), "0")
                    sp.set(qn("w:line"), "20")
                    sp.set(qn("w:lineRule"), "exact")
                    rPr_sep = pPr_sep.find("w:rPr", NS)
                    if rPr_sep is None:
                        rPr_sep = ET.SubElement(pPr_sep, qn("w:rPr"))
                    ensure_rpr_font(rPr_sep, "Times New Roman", sz="2")

    p22 = cell_ps(t2, 0)[0]
    set_paragraph_runs(p22, [("22. Результати патолого-анатомічного дослідження:", True)], sz="24")
    center_paragraph_clean(p22)

    set_paragraph_text(cell_ps(t2, 2, 0)[0], "{{ЗРІСТ}}", sz="22")
    set_paragraph_text(cell_ps(t2, 2, 1)[0], "{{ВАГА_ТІЛА}}", sz="22")

    set_paragraph_text(cell_ps(t2, 4, 2)[0], "{{ВАГА_МОЗОК}}", sz="22")
    set_paragraph_text(cell_ps(t2, 4, 3)[0], "{{ВАГА_СЕРЦЕ}}", sz="22")
    set_paragraph_text(cell_ps(t2, 4, 4)[0], "{{ВАГА_ЛЕГЕНІ}}", sz="20")
    set_paragraph_text(cell_ps(t2, 4, 5)[0], "{{ВАГА_ПЕЧІНКА}}", sz="22")
    set_paragraph_text(cell_ps(t2, 4, 6)[0], "{{ВАГА_СЕЛЕЗІНКА}}", sz="22")
    set_paragraph_text(cell_ps(t2, 4, 7)[0], "{{ВАГА_НИРКА_ЛІВА}}", sz="22")
    set_paragraph_text(cell_ps(t2, 4, 8)[0], "{{ВАГА_НИРКА_ПРАВА}}", sz="22")

    ps_mat = cell_ps(t2, 5)
    set_paragraph_text(
        ps_mat[0],
        "Взято шматочків для патолого-гістологічного дослідження: {{ШМАТОЧКІВ}}",
        sz="22",
    )
    set_paragraph_text(ps_mat[1], "Виготовлено блоків: {{БЛОКІВ}}", sz="22")
    set_paragraph_text(
        ps_mat[2],
        "Взято матеріал для інших методів дослідження: {{ІНШИЙ_МАТЕРІАЛ}}",
        sz="22",
    )

    set_paragraph_runs(cell_ps(t2, 6)[0], [("23. Текст протоколу:", True)], sz="24")
    center_paragraph_clean(cell_ps(t2, 6)[0])
    set_paragraph_runs(cell_ps(t2, 6)[1], [("{{ТЕКСТ_ПРОТОКОЛУ}}", False)], sz="22")

    set_paragraph_runs(cell_ps(t2, 7)[0], [("24. Місцевий стан:", True)], sz="24")
    center_paragraph_clean(cell_ps(t2, 7)[0])
    set_paragraph_runs(cell_ps(t2, 7)[1], [("{{STATUS_LOCALIS}}", False)], sz="22")

    set_paragraph_runs(cell_ps(t2, 8)[0], [("25. Результати гістологічного дослідження:", True)], sz="24")
    center_paragraph_clean(cell_ps(t2, 8)[0])
    set_paragraph_runs(cell_ps(t2, 8)[1], [("{{ГІСТОЛОГІЯ}}", False)], sz="22")

    set_paragraph_text(
        cell_ps(t2, 9)[0],
        "Додаток на {{ДОДАТОК_АРКУШІВ}} "
        "{% if (ДОДАТОК_АРКУШІВ|string).strip().endswith('1') and not (ДОДАТОК_АРКУШІВ|string).strip().endswith('11') %}"
        "аркуші{% else %}аркушах{% endif %}",
        sz="22",
    )
    set_paragraph_text(cell_ps(t2, 10)[0], "Схеми, таблиці, малюнки (скільки) {{СХЕМИ_МАЛЮНКИ}}", sz="22")
    set_paragraph_text(cell_ps(t2, 11)[0], "Дата обговорення на конференції {{ДАТА_КОНФЕРЕНЦІЇ}}", sz="22")
    set_paragraph_text(cell_ps(t2, 12, 2)[0], "{{ПАТОЛОГОАНАТОМ}}", sz="22")

    unify_all_fonts(root, "Times New Roman")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


FIELDS_SPEC = {
    "name": "Форма № 013/о — Протокол патолого-анатомічного дослідження",
    "version": "2.6.0",
    "description": "Офіційна форма первинної облікової документації № 013/о (Наказ МОЗ України № 110 від 14.02.2012)",
    "tabs": [
        "Загальне",
        "Діагнози",
        "Пункти 17–19",
        "Тексти",
        "Антропометрія",
        "Кінцеве",
    ],
    "fields": [
        # --- Загальне ---
        {"tag": "НОМЕР_ПРОТОКОЛУ", "label": "Номер протоколу", "type": "text", "tab": "Загальне", "order": 1, "placeholder": "напр. 7/26"},
        {"tag": "ДАТА_ПРОТОКОЛУ", "label": "Дата протоколу", "type": "text", "tab": "Загальне", "order": 2, "placeholder": "напр. 2 жовтня 2026 року (збігається з датою розтину та свідоцтва)"},
        {"tag": "КАРТА_НОМЕР", "label": "Карта стаціонарного хворого №", "type": "text", "tab": "Загальне", "order": 3, "placeholder": "напр. 12345/2027"},
        {"tag": "ПІБ", "label": "1. Прізвище, ім’я, по батькові померлого", "type": "text", "tab": "Загальне", "order": 4, "placeholder": "Прізвище Ім’я По батькові повністю"},
        {"tag": "СТАТЬ", "label": "2. Стать", "type": "choice", "options": ["чол.", "жін."], "tab": "Загальне", "order": 5, "placeholder": "оберіть: чол. або жін."},
        {"tag": "ВІК", "label": "3. Дата народження", "type": "text", "tab": "Загальне", "order": 6, "placeholder": "ДД.ММ.РРРР (рік автоматично підтягнеться в епікриз)"},
        {"tag": "ПРОЖИВАННЯ", "label": "4. Місце проживання", "type": "text", "tab": "Загальне", "order": 7, "placeholder": "напр. м. Київ, вул. ..., буд. ..., кв. ..."},
        {"tag": "ПРОФЕСІЯ", "label": "5. Професія (посада)", "type": "text", "tab": "Загальне", "order": 8, "placeholder": "посада, пенсіонер, не працював(ла) або «-»"},
        {"tag": "ДОСТАВЛЕНИЙ", "label": "6. Доставлений(а) (дата госпіталізації)", "type": "text", "tab": "Загальне", "order": 9, "placeholder": "ДД.ММ.РРРР (використовується для автопідрахунку ліжко-днів)"},
        {"tag": "ЛІЖКО_ДНІВ", "label": "7. Проведено ліжко-днів", "type": "text", "tab": "Загальне", "order": 10, "placeholder": "розраховується автоматично (день надходження і вибуття = 1 день), можна змінити"},
        {"tag": "ДАТА_СМЕРТІ", "label": "8. Дата смерті", "type": "text", "tab": "Загальне", "order": 11, "placeholder": "ДД.ММ.РРРР р. ГГ:ХХ"},
        {"tag": "ДАТА_РОЗТИНУ", "label": "9. Дата розтину", "type": "text", "tab": "Загальне", "order": 12, "placeholder": "ДД.ММ.РРРР р. ГГ:ХХ (дата має збігатися з датою протоколу)"},
        {"tag": "ЛІКУЮЧИЙ_ЛІКАР", "label": "10. Лікуючий лікар", "type": "text", "tab": "Загальне", "order": 13, "placeholder": "Прізвище І. Б."},
        {"tag": "ПРИСУТНІ", "label": "11. Були присутні на розтині", "type": "text", "tab": "Загальне", "order": 14, "placeholder": "Прізвища та ініціали присутніх лікарів (через кому) або «-»"},

        # --- Діагнози ---
        {"tag": "ДІАГНОЗ_НАПРАВ", "label": "12. Діагноз закладу, що направив", "type": "textarea", "tab": "Діагнози", "order": 1, "placeholder": "Код МКХ-10 та формулювання діагнозу закладу, що направив (або «-» при самозверненні)"},
        {"tag": "ДІАГНОЗ_НАДХОДЖ", "label": "13. Діагноз при надходженні", "type": "textarea", "tab": "Діагнози", "order": 2, "placeholder": "Діагноз приймального відділення при госпіталізації"},
        {"tag": "КЛІНІЧНИЙ_ДІАГНОЗ", "label": "14. Клінічний діагноз у стаціонарі і дата його встановлення", "type": "textarea", "tab": "Діагнози", "order": 3, "placeholder": "І. Основне захворювання: ...\nІІ. Ускладнення основного захворювання: ...\nІІІ. Супутні захворювання: ..."},
        {"tag": "ЗАКЛЮЧНИЙ_ДІАГНОЗ", "label": "15. Заключний діагноз і дата його встановлення", "type": "textarea", "tab": "Діагнози", "order": 4, "placeholder": "Заключний клінічний діагноз (основне, ускладнення, супутні) та дата його встановлення"},
        {"tag": "ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ", "label": "16. Патолого-анатомічний діагноз", "type": "textarea", "tab": "Діагнози", "order": 5, "placeholder": "І. Основне захворювання: ...\nІІ. Ускладнення основного захворювання: ...\nІІІ. Супутні захворювання: ... (синхронізується з вкладкою «Епікриз в історію»)"},

        # --- Пункти 17–19 ---
        {"tag": "ЛАБОРАТОРНІ_ДОСЛІДЖЕННЯ", "label": "17. Результати клінічно-лабораторних досліджень", "type": "textarea", "tab": "Пункти 17–19", "order": 1, "placeholder": "Ключові результати КТ/МРТ, ендоскопії, біопсій, посівів, аналізів крові та сечі в динаміці"},
        {"tag": "РОЗБІЖНІСТЬ_ОСНОВНИЙ", "label": "18. Розбіжність діагнозів — за основним захворюванням", "type": "text", "tab": "Пункти 17–19", "order": 2, "placeholder": "немає / є (вказати категорію)"},
        {"tag": "РОЗБІЖНІСТЬ_УСКЛАДНЕННЯ", "label": "18. Розбіжність діагнозів — за ускладненнями", "type": "text", "tab": "Пункти 17–19", "order": 3, "placeholder": "немає / є"},
        {"tag": "РОЗБІЖНІСТЬ_СУПУТНІЙ", "label": "18. Розбіжність діагнозів — за супутніми захворюваннями", "type": "text", "tab": "Пункти 17–19", "order": 4, "placeholder": "немає / є"},
        {"tag": "ПІЗНЯ_ОСНОВНИЙ", "label": "18. Пізня діагностика — основного захворювання", "type": "text", "tab": "Пункти 17–19", "order": 5, "placeholder": "немає / є або «-»"},
        {"tag": "ПІЗНЯ_УСКЛАДНЕННЯ", "label": "18. Пізня діагностика — смертельного ускладнення", "type": "text", "tab": "Пункти 17–19", "order": 6, "placeholder": "немає / є або «-»"},
        {
            "tag": "ПРИЧИНИ_ПІДКРЕСЛЕННЯ",
            "label": "18. Причини розбіжності діагнозів (підкреслити в документі)",
            "type": "checklist",
            "options": [
                "1: об’єктивні труднощі діагностики – 1",
                "2: короткочасне перебування у лікарні – 2",
                "3: недообстеження хворого – 3",
                "4: переоцінка даних обстеження – 4",
                "5: рідкісне захворювання – 5",
                "6: неправильне оформлення діагнозу – 6",
            ],
            "tab": "Пункти 17–19",
            "order": 7,
        },
        {"tag": "СВІДОЦТВО_НОМЕР", "label": "19. Лікарське свідоцтво про смерть №", "type": "text", "tab": "Пункти 17–19", "order": 8, "placeholder": "напр. 72 (відображається в п. 19 і в епікризі)"},
        {"tag": "СВІДОЦТВО_ДАТА", "label": "19. Дата лікарського свідоцтва", "type": "text", "tab": "Пункти 17–19", "order": 9, "placeholder": "збігається з датою протоколу та розтину"},
        {"tag": "ПРИЧИНА_1А", "label": "19. І. а) Безпосередня причина смерті", "type": "text", "tab": "Пункти 17–19", "order": 10, "placeholder": "безпосередня причина смерті (напр. інтоксикація, гостре малокрів’я)"},
        {"tag": "ПРИЧИНА_1Б", "label": "19. І. б) Стан, що зумовив безпосередню причину", "type": "text", "tab": "Пункти 17–19", "order": 11, "placeholder": "захворювання/ускладнення, що спричинило пункт (а)"},
        {"tag": "ПРИЧИНА_1В", "label": "19. І. в) Основна причина смерті / попередній стан", "type": "text", "tab": "Пункти 17–19", "order": 12, "placeholder": "первісна причина смерті (код МКХ-10 стане біля останнього заповненого рядка)"},
        {"tag": "ПРИЧИНА_1Г", "label": "19. І. г) Додатковий стан", "type": "text", "tab": "Пункти 17–19", "order": 13, "placeholder": "заповнюється за потреби, якщо ланцюг причин має 4 ланки"},
        {"tag": "ПРИЧИНА_2", "label": "19. ІІ. Інші суттєві стани, які сприяли смерті", "type": "textarea", "tab": "Пункти 17–19", "order": 14, "placeholder": "конкуруючі, поєднані чи фонові стани, не пов’язані з основною причиною (або «-»)"},
        {"tag": "АКУШЕРСЬКИЙ_АНАМНЕЗ", "label": "19. Акушерський анамнез (у разі смерті жінок)", "type": "text", "tab": "Пункти 17–19", "order": 15, "placeholder": "тиждень вагітності / день післяпологового періоду (якщо не стосується — залиште порожнім або «-»)"},
        {"tag": "МКХ10", "label": "Код за МКХ-10", "type": "text", "tab": "Пункти 17–19", "order": 16, "placeholder": "напр. C19.0 або M46.25 (автоматично вставляється біля останнього рядка І та в рядок МКХ-10)"},

        # --- Тексти ---
        {"tag": "КП_ЕПІКРИЗ", "label": "20–21. Клінічно-патолого-анатомічний епікриз", "type": "textarea_large", "tab": "Тексти", "order": 1, "placeholder": "Короткий клінічний перебіг, ключові знахідки на розтині, танатогенез і зіставлення клінічного та патологоанатомічного діагнозів (синхронізується з вкладкою «Епікриз в історію»)"},
        {"tag": "ТЕКСТ_ПРОТОКОЛУ", "label": "23. Текст протоколу", "type": "textarea_large", "tab": "Тексти", "order": 2, "placeholder": "Зовнішній огляд, сліди медичних втручань, порожнина черепа, грудна та черевна порожнини, опис органів (маси органів у тексті автоматично звіряються з вкладкою «Антропометрія»)"},
        {"tag": "STATUS_LOCALIS", "label": "24. Місцевий стан", "type": "textarea_large", "tab": "Тексти", "order": 3, "placeholder": "Результати патолого-анатомічного дослідження місцевої ділянки органа, патологія якого призвела до смерті хворого (п. 25 Інструкції МОЗ № 110). Якщо детально описано в п. 23 — залиште порожнім або вкажіть «описано у п. 23»."},
        {"tag": "ГІСТОЛОГІЯ", "label": "25. Результати гістологічного дослідження", "type": "textarea_large", "tab": "Тексти", "order": 4, "placeholder": "Мікроскопічний опис препаратів за органами та патологічними вогнищами"},

        # --- Антропометрія ---
        {"tag": "ЗРІСТ", "label": "Зріст (см)", "type": "text", "tab": "Антропометрія", "order": 1, "placeholder": "напр. 170"},
        {"tag": "ВАГА_ТІЛА", "label": "Вага тіла (кг)", "type": "text", "tab": "Антропометрія", "order": 2, "placeholder": "напр. 75"},
        {"tag": "ВАГА_МОЗОК", "label": "Вага мозку (г)", "type": "text", "tab": "Антропометрія", "order": 3, "placeholder": "напр. 1350"},
        {"tag": "ВАГА_СЕРЦЕ", "label": "Вага серця (г)", "type": "text", "tab": "Антропометрія", "order": 4, "placeholder": "напр. 380"},
        {"tag": "ВАГА_ЛЕГЕНІ", "label": "Вага легень (г) — права / ліва", "type": "text", "tab": "Антропометрія", "order": 5, "placeholder": "650/600"},
        {"tag": "ВАГА_ПЕЧІНКА", "label": "Вага печінки (г)", "type": "text", "tab": "Антропометрія", "order": 6, "placeholder": "напр. 1600"},
        {"tag": "ВАГА_СЕЛЕЗІНКА", "label": "Вага селезінки (г)", "type": "text", "tab": "Антропометрія", "order": 7, "placeholder": "напр. 180"},
        {"tag": "ВАГА_НИРКА_ЛІВА", "label": "Вага нирки — ліва (г)", "type": "text", "tab": "Антропометрія", "order": 8, "placeholder": "напр. 160"},
        {"tag": "ВАГА_НИРКА_ПРАВА", "label": "Вага нирки — права (г)", "type": "text", "tab": "Антропометрія", "order": 9, "placeholder": "напр. 165"},
        {"tag": "ШМАТОЧКІВ", "label": "Взято шматочків для гістології", "type": "text", "tab": "Антропометрія", "order": 10, "placeholder": "кількість шматочків, напр. 25"},
        {"tag": "БЛОКІВ", "label": "Виготовлено блоків", "type": "text", "tab": "Антропометрія", "order": 11, "placeholder": "кількість парафінових блоків, напр. 20"},
        {"tag": "ІНШИЙ_МАТЕРІАЛ", "label": "Взято матеріал для інших методів дослідження", "type": "text", "tab": "Антропометрія", "order": 12, "placeholder": "бактеріологічне, вірусологічне, токсикологічне дослідження або «-»"},

        # --- Кінцеве ---
        {"tag": "СТОРІНОК", "label": "Протокольна частина на (сторінках)", "type": "text", "tab": "Кінцеве", "order": 1, "placeholder": "розраховується автоматично через MS Word (або введіть вручну)"},
        {"tag": "ДОДАТОК_АРКУШІВ", "label": "Додаток на (аркушах)", "type": "text", "tab": "Кінцеве", "order": 2, "placeholder": "якщо додатків немає — залиште порожнім або поставте «-»"},
        {"tag": "СХЕМИ_МАЛЮНКИ", "label": "Схеми, таблиці, малюнки (скільки)", "type": "text", "tab": "Кінцеве", "order": 3, "placeholder": "кількість або «-», якщо немає"},
        {"tag": "ДАТА_КОНФЕРЕНЦІЇ", "label": "Дата обговорення на конференції", "type": "text", "tab": "Кінцеве", "order": 4, "placeholder": "ДД.ММ.РРРР або «-», якщо не обговорювався"},
        {"tag": "ПАТОЛОГОАНАТОМ", "label": "Патологоанатом (прізвище, ініціали)", "type": "text", "tab": "Кінцеве", "order": 5, "placeholder": "напр. Прізвище І. Б."},
        {"tag": "ЗАВ_ВІДДІЛЕННЯ", "label": "Завідувач відділення (прізвище, ініціали)", "type": "text", "tab": "Кінцеве", "order": 6, "placeholder": "напр. Прізвище І. Б."},
    ],
}

AUTO_COMPUTED_TAGS = {
    "ЗАКЛАД_МІНІСТЕРСТВО",
    "ЗАКЛАД_НАЗВА",
    "ЗАКЛАД_АДРЕСА",
    "ЄДРПОУ_1",
    "ЄДРПОУ_2",
    "ЄДРПОУ_3",
    "ЄДРПОУ_4",
    "ЄДРПОУ_5",
    "ЄДРПОУ_6",
    "ЄДРПОУ_7",
    "ЄДРПОУ_8",
    "МКХ10_А",
    "МКХ10_Б",
    "МКХ10_В",
    "МКХ10_Г",
}


def build():
    root_dir = Path(__file__).resolve().parent.parent
    if len(sys.argv) < 2:
        raise SystemExit("Використання: python scripts/build_template_013o.py <шлях_до_зразка.docx>")
    src = Path(sys.argv[1])
    out_dir = root_dir / "templates" / "form_013o"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_docx = out_dir / "template.docx"
    out_json = out_dir / "fields.json"

    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(out_docx, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = patch_document(data)
            elif item.filename == "word/styles.xml":
                data = patch_styles(data)
            elif item.filename == "word/header1.xml":
                data = patch_header1(data)
            elif item.filename in ("word/footer1.xml", "word/footer2.xml"):
                data = patch_footer(data)
            zout.writestr(item, data)

    out_json.write_text(
        json.dumps(FIELDS_SPEC, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    found_tags = set()
    with zipfile.ZipFile(out_docx, "r") as z:
        for name in z.namelist():
            if name.endswith(".xml"):
                txt = z.read(name).decode("utf-8", errors="ignore")
                found_tags.update(re.findall(r"\{\{([^}]+)\}\}", txt))

    expected_tags = (
        {f["tag"] for f in FIELDS_SPEC["fields"] if f["type"] != "checklist"}
        | AUTO_COMPUTED_TAGS
    )
    print(f"Created: {out_docx} ({out_docx.stat().st_size} bytes)")
    print(f"Created: {out_json}")
    print(f"Unique tags in docx: {len(found_tags)}, expected: {len(expected_tags)}")
    assert found_tags == expected_tags, f"Mismatch: {found_tags ^ expected_tags}"
    print("ALL v2.1 TAGS MATCH 100%!")


if __name__ == "__main__":
    build()
