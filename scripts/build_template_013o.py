"""Створює чистий шаблон templates/form_013o/template.docx і fields.json (v2.0.0)
з копії оригінального зразка (оригінал не змінюється).
"""

from __future__ import annotations

import json
import re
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
    "w16cex": "http://schemas.openxmlformats.org/office/word/2018/wordml/cex",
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


def set_paragraph_text(p: ET.Element, text: str, keep_first_rpr: bool = True) -> None:
    """Замінює всі runs в абзаці одним run із збереженням rPr першого run."""
    runs = p.findall("w:r", NS)
    rpr_copy = None
    if keep_first_rpr and runs:
        rpr = runs[0].find("w:rPr", NS)
        if rpr is not None:
            rpr_copy = ET.fromstring(ET.tostring(rpr, encoding="utf-8"))

    for r in runs:
        p.remove(r)

    new_r = ET.SubElement(p, qn("w:r"))
    if rpr_copy is not None:
        new_r.append(rpr_copy)
    parts = text.split("\t")
    for idx, part in enumerate(parts):
        if idx > 0:
            ET.SubElement(new_r, qn("w:tab"))
        if part or len(parts) == 1:
            t = ET.SubElement(new_r, qn("w:t"))
            t.set(qn("xml:space"), "preserve")
            t.text = part


def replace_last_run_text(p: ET.Element, text: str) -> None:
    """Замінює текст останнього непорожнього run (зберігає попередні runs)."""
    runs = p.findall("w:r", NS)
    if not runs:
        set_paragraph_text(p, text)
        return
    target = runs[-1]
    rpr = target.find("w:rPr", NS)
    rpr_copy = ET.fromstring(ET.tostring(rpr, encoding="utf-8")) if rpr is not None else None
    for ch in list(target):
        target.remove(ch)
    if rpr_copy is not None:
        target.append(rpr_copy)
    t = ET.SubElement(target, qn("w:t"))
    t.set(qn("xml:space"), "preserve")
    t.text = text


def center_paragraph_clean(p: ET.Element) -> None:
    """Вирівнює абзац по центру без зайвих відступів (w:ind)."""
    pPr = p.find("w:pPr", NS)
    if pPr is None:
        pPr = ET.Element(qn("w:pPr"))
        p.insert(0, pPr)
    # Прибираємо зайві відступи
    ind = pPr.find("w:ind", NS)
    if ind is not None:
        pPr.remove(ind)
    jc = pPr.find("w:jc", NS)
    if jc is None:
        jc = ET.SubElement(pPr, qn("w:jc"))
    jc.set(qn("w:val"), "center")


def clean_table_xml(root: ET.Element) -> None:
    """Виправляє технічні артефакти OOXML:
    - прибирає зайві <w:tblHeader w:val="0"/> і <w:cantSplit w:val="0"/>;
    - округлює дробові twips (float) у w:w та w:val на tblW / trHeight.
    """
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
        )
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
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def patch_document(xml_bytes: bytes) -> bytes:
    root = ET.fromstring(xml_bytes)
    clean_table_xml(root)

    body = root.find("w:body", NS)
    tbls = body.findall("w:tbl", NS)
    t1 = tbls[1].findall("w:tr", NS)  # Основна таблиця (43 рядки)
    t2 = tbls[2].findall("w:tr", NS)  # Протокольна частина (14 рядків)

    def cell_ps(rows, r_idx, c_idx=0):
        return rows[r_idx].findall("w:tc", NS)[c_idx].findall("w:p", NS)

    # --- Шапка форми: Заклад охорони здоров'я (реквізити МОЗ № 110 і № 013/о НЕ змінюємо) ---
    set_paragraph_text(cell_ps(t1, 2, 1)[0], "{{ЗАКЛАД_МІНІСТЕРСТВО}}")
    ps_inst = cell_ps(t1, 4, 1)
    set_paragraph_text(ps_inst[0], "{{ЗАКЛАД_НАЗВА}}")
    if len(ps_inst) > 1:
        set_paragraph_text(ps_inst[1], "{{ЗАКЛАД_АДРЕСА}}")
    # 8 клітинок коду ЄДРПОУ (c1..c8)
    for idx in range(1, 9):
        set_paragraph_text(cell_ps(t1, 5, idx)[0], f"{{{{ЄДРПОУ_{idx}}}}}")

    # --- Таблиця 1 (основна форма) ---
    ps = cell_ps(t1, 7)
    set_paragraph_text(ps[2], "патолого-анатомічного дослідження № {{НОМЕР_ПРОТОКОЛУ}}")
    set_paragraph_text(ps[3], "{{ДАТА_ПРОТОКОЛУ}}")

    set_paragraph_text(cell_ps(t1, 8)[0], "Карта стаціонарного хворого №{{КАРТА_НОМЕР}}")
    set_paragraph_text(cell_ps(t1, 9)[0], "1. Прізвище, ім’я, по батькові померлого: {{ПІБ}}")
    set_paragraph_text(cell_ps(t1, 10)[0], "2. Стать: {{СТАТЬ}}. 3. Дата народження: {{ВІК}}")
    set_paragraph_text(cell_ps(t1, 11)[0], "4. Місце проживання: {{ПРОЖИВАННЯ}}")
    set_paragraph_text(cell_ps(t1, 12)[0], "5. Професія (посада) {{ПРОФЕСІЯ}}")
    replace_last_run_text(cell_ps(t1, 13)[0], "Доставлений(а): {{ДОСТАВЛЕНИЙ}}")
    set_paragraph_text(
        cell_ps(t1, 14)[0],
        "7. Проведено {{ЛІЖКО_ДНІВ}} ліжко-днів. 8. Дата смерті {{ДАТА_СМЕРТІ}}",
    )
    set_paragraph_text(cell_ps(t1, 15)[0], "9. Дата розтину: {{ДАТА_РОЗТИНУ}}")
    set_paragraph_text(cell_ps(t1, 16)[0], "10. Лікуючий лікар: {{ЛІКУЮЧИЙ_ЛІКАР}}")
    set_paragraph_text(cell_ps(t1, 17)[0], "11. Були присутні на розтині: {{ПРИСУТНІ}}")
    set_paragraph_text(cell_ps(t1, 18)[0], "12. Діагноз закладу, що направив: {{ДІАГНОЗ_НАПРАВ}}")
    set_paragraph_text(cell_ps(t1, 19)[0], "13. Діагноз при надходженні: {{ДІАГНОЗ_НАДХОДЖ}}")
    replace_last_run_text(
        cell_ps(t1, 20)[0],
        "Клінічний діагноз у стаціонарі і дата його встановлення: {{КЛІНІЧНИЙ_ДІАГНОЗ}}",
    )
    set_paragraph_text(
        cell_ps(t1, 21)[0],
        "15. Заключний діагноз і дата його встановлення (основне захворювання, ускладнення, супутні захворювання): {{ЗАКЛЮЧНИЙ_ДІАГНОЗ}}",
    )
    replace_last_run_text(
        cell_ps(t1, 22)[0],
        "Патолого-анатомічний діагноз (основне захворювання, ускладнення, супутні захворювання): {{ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ}}",
    )
    set_paragraph_text(
        cell_ps(t1, 23)[0],
        "17. Результати клінічно-лабораторних досліджень: {{ЛАБОРАТОРНІ_ДОСЛІДЖЕННЯ}}",
    )

    # R24: п. 18 Помилки клінічної діагностики
    ps18 = cell_ps(t1, 24)
    set_paragraph_text(ps18[2], "за основним захворюванням\t{{РОЗБІЖНІСТЬ_ОСНОВНИЙ}}")
    set_paragraph_text(ps18[3], "за ускладненнями\t\t\t{{РОЗБІЖНІСТЬ_УСКЛАДНЕННЯ}}")
    set_paragraph_text(ps18[4], "за супутніми захворюваннями\t{{РОЗБІЖНІСТЬ_СУПУТНІЙ}}")
    set_paragraph_text(ps18[6], "основного захворювання\t\t{{ПІЗНЯ_ОСНОВНИЙ}}")
    set_paragraph_text(ps18[7], "смертельного ускладнення\t\t{{ПІЗНЯ_УСКЛАДНЕННЯ}}")
    set_paragraph_text(ps18[8], "Причини розбіжності діагнозів: {{ПРИЧИНА_РОЗБІЖНОСТІ}}")

    # R26..R38: п. 19 Причина смерті + 4 квадратики МКХ-10 (а, б, в, г) + рядок Код за МКХ-10
    for row_idx, icd_tag in ((26, "{{МКХ10_А}}"), (28, "{{МКХ10_Б}}"), (30, "{{МКХ10_В}}"), (32, "{{МКХ10_Г}}")):
        p_box = cell_ps(t1, row_idx, 1)[0]
        set_paragraph_text(p_box, icd_tag)
        center_paragraph_clean(p_box)

    set_paragraph_text(cell_ps(t1, 26, 4)[0], "{{ПРИЧИНА_1А}}")
    set_paragraph_text(cell_ps(t1, 28, 4)[0], "{{ПРИЧИНА_1Б}}")
    set_paragraph_text(cell_ps(t1, 30, 4)[0], "{{ПРИЧИНА_1В}}")
    set_paragraph_text(cell_ps(t1, 32, 4)[0], "{{ПРИЧИНА_1Г}}")
    set_paragraph_text(cell_ps(t1, 35, 4)[0], "{{ПРИЧИНА_2}}")
    set_paragraph_text(cell_ps(t1, 36, 4)[1], "{{АКУШЕРСЬКИЙ_АНАМНЕЗ}}")
    p_icd_bottom = cell_ps(t1, 38, 0)[0]
    set_paragraph_text(p_icd_bottom, "{{МКХ10}}")
    center_paragraph_clean(p_icd_bottom)

    # R39: п. 20-21 Епікриз
    ps39 = cell_ps(t1, 39)
    set_paragraph_text(ps39[0], "20-21. Клінічно-патолого-анатомічний епікриз:")
    set_paragraph_text(ps39[1], "{{КП_ЕПІКРИЗ}}")

    # R40..R41
    set_paragraph_text(cell_ps(t1, 40)[0], "Протокольна частина на\t\t{{СТОРІНОК}} сторінках додається.")
    set_paragraph_text(cell_ps(t1, 41, 1)[0], "{{ПАТОЛОГОАНАТОМ}}")
    set_paragraph_text(cell_ps(t1, 41, 3)[0], "{{ЗАВ_ВІДДІЛЕННЯ}}")

    # --- Таблиця 2 (протокольна частина, п. 22–25) ---
    # Центруємо заголовки п. 22, 23, 24, 25 без зайвих відступів
    center_paragraph_clean(cell_ps(t2, 0)[0])

    set_paragraph_text(cell_ps(t2, 2, 0)[0], "{{ЗРІСТ}}")
    set_paragraph_text(cell_ps(t2, 2, 1)[0], "{{ВАГА_ТІЛА}}")

    set_paragraph_text(cell_ps(t2, 4, 2)[0], "{{ВАГА_МОЗОК}}")
    set_paragraph_text(cell_ps(t2, 4, 3)[0], "{{ВАГА_СЕРЦЕ}}")
    set_paragraph_text(cell_ps(t2, 4, 4)[0], "{{ВАГА_ЛЕГЕНІ}}")
    set_paragraph_text(cell_ps(t2, 4, 5)[0], "{{ВАГА_ПЕЧІНКА}}")
    set_paragraph_text(cell_ps(t2, 4, 6)[0], "{{ВАГА_СЕЛЕЗІНКА}}")
    set_paragraph_text(cell_ps(t2, 4, 7)[0], "{{ВАГА_НИРКА_ЛІВА}}")
    set_paragraph_text(cell_ps(t2, 4, 8)[0], "{{ВАГА_НИРКА_ПРАВА}}")

    ps_mat = cell_ps(t2, 5)
    set_paragraph_text(
        ps_mat[0],
        "Взято шматочків для патолого-гістологічного дослідження: {{ШМАТОЧКІВ}}",
    )
    set_paragraph_text(ps_mat[1], "Виготовлено блоків: {{БЛОКІВ}}")
    set_paragraph_text(
        ps_mat[2],
        "Взято матеріал для інших методів дослідження: {{ІНШИЙ_МАТЕРІАЛ}}",
    )

    # п. 23
    center_paragraph_clean(cell_ps(t2, 6)[0])
    set_paragraph_text(cell_ps(t2, 6)[1], "{{ТЕКСТ_ПРОТОКОЛУ}}")

    # п. 24 (виправлено status localis + вирівняно по центру)
    set_paragraph_text(cell_ps(t2, 7)[0], "24. Місцевий стан (status localis)")
    center_paragraph_clean(cell_ps(t2, 7)[0])
    set_paragraph_text(cell_ps(t2, 7)[1], "{{STATUS_LOCALIS}}")

    # п. 25
    center_paragraph_clean(cell_ps(t2, 8)[0])
    set_paragraph_text(cell_ps(t2, 8)[1], "{{ГІСТОЛОГІЯ}}")

    set_paragraph_text(cell_ps(t2, 9)[0], "Додаток на {{ДОДАТОК_АРКУШІВ}} аркушах")
    set_paragraph_text(cell_ps(t2, 10)[0], "Схеми, таблиці, малюнки (скільки) {{СХЕМИ_МАЛЮНКИ}}")
    set_paragraph_text(cell_ps(t2, 11)[0], "Дата обговорення на конференції {{ДАТА_КОНФЕРЕНЦІЇ}}")
    set_paragraph_text(cell_ps(t2, 12, 2)[0], "{{ПАТОЛОГОАНАТОМ}}")

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


FIELDS_SPEC = {
    "name": "Форма № 013/о — Протокол патолого-анатомічного дослідження",
    "version": "2.0.0",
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
        {"tag": "ДАТА_ПРОТОКОЛУ", "label": "Дата протоколу", "type": "text", "tab": "Загальне", "order": 2, "placeholder": "напр. 2 жовтня 2026 року"},
        {"tag": "КАРТА_НОМЕР", "label": "Карта стаціонарного хворого №", "type": "text", "tab": "Загальне", "order": 3, "placeholder": "напр. 12345/2027"},
        {"tag": "ПІБ", "label": "1. Прізвище, ім’я, по батькові померлого", "type": "text", "tab": "Загальне", "order": 4},
        {"tag": "СТАТЬ", "label": "2. Стать", "type": "choice", "options": ["чол.", "жін."], "tab": "Загальне", "order": 5},
        {"tag": "ВІК", "label": "3. Дата народження", "type": "text", "tab": "Загальне", "order": 6, "placeholder": "ДД.ММ.РРРР"},
        {"tag": "ПРОЖИВАННЯ", "label": "4. Місце проживання", "type": "text", "tab": "Загальне", "order": 7},
        {"tag": "ПРОФЕСІЯ", "label": "5. Професія (посада)", "type": "text", "tab": "Загальне", "order": 8},
        {"tag": "ДОСТАВЛЕНИЙ", "label": "6. Доставлений(а) (дата госпіталізації)", "type": "text", "tab": "Загальне", "order": 9, "placeholder": "ДД.ММ.РРРР"},
        {"tag": "ЛІЖКО_ДНІВ", "label": "7. Проведено ліжко-днів", "type": "text", "tab": "Загальне", "order": 10, "placeholder": "розраховується автоматично"},
        {"tag": "ДАТА_СМЕРТІ", "label": "8. Дата смерті", "type": "text", "tab": "Загальне", "order": 11, "placeholder": "ДД.ММ.РРРР р. ГГ:ХХ"},
        {"tag": "ДАТА_РОЗТИНУ", "label": "9. Дата розтину", "type": "text", "tab": "Загальне", "order": 12, "placeholder": "ДД.ММ.РРРР р. ГГ:ХХ"},
        {"tag": "ЛІКУЮЧИЙ_ЛІКАР", "label": "10. Лікуючий лікар", "type": "text", "tab": "Загальне", "order": 13},
        {"tag": "ПРИСУТНІ", "label": "11. Були присутні на розтині", "type": "text", "tab": "Загальне", "order": 14},

        # --- Діагнози ---
        {"tag": "ДІАГНОЗ_НАПРАВ", "label": "12. Діагноз закладу, що направив", "type": "textarea", "tab": "Діагнози", "order": 1},
        {"tag": "ДІАГНОЗ_НАДХОДЖ", "label": "13. Діагноз при надходженні", "type": "textarea", "tab": "Діагнози", "order": 2},
        {"tag": "КЛІНІЧНИЙ_ДІАГНОЗ", "label": "14. Клінічний діагноз у стаціонарі і дата його встановлення", "type": "textarea", "tab": "Діагнози", "order": 3},
        {"tag": "ЗАКЛЮЧНИЙ_ДІАГНОЗ", "label": "15. Заключний діагноз і дата його встановлення", "type": "textarea", "tab": "Діагнози", "order": 4},
        {"tag": "ПАТОЛОГОАНАТОМІЧНИЙ_ДІАГНОЗ", "label": "16. Патолого-анатомічний діагноз", "type": "textarea", "tab": "Діагнози", "order": 5},

        # --- Пункти 17–19 ---
        {"tag": "ЛАБОРАТОРНІ_ДОСЛІДЖЕННЯ", "label": "17. Результати клінічно-лабораторних досліджень", "type": "textarea", "tab": "Пункти 17–19", "order": 1},
        {"tag": "РОЗБІЖНІСТЬ_ОСНОВНИЙ", "label": "18. Розбіжність діагнозів — за основним захворюванням", "type": "text", "tab": "Пункти 17–19", "order": 2, "placeholder": "немає / є"},
        {"tag": "РОЗБІЖНІСТЬ_УСКЛАДНЕННЯ", "label": "18. Розбіжність діагнозів — за ускладненнями", "type": "text", "tab": "Пункти 17–19", "order": 3, "placeholder": "немає / є"},
        {"tag": "РОЗБІЖНІСТЬ_СУПУТНІЙ", "label": "18. Розбіжність діагнозів — за супутніми захворюваннями", "type": "text", "tab": "Пункти 17–19", "order": 4, "placeholder": "немає / є"},
        {"tag": "ПІЗНЯ_ОСНОВНИЙ", "label": "18. Пізня діагностика — основного захворювання", "type": "text", "tab": "Пункти 17–19", "order": 5},
        {"tag": "ПІЗНЯ_УСКЛАДНЕННЯ", "label": "18. Пізня діагностика — смертельного ускладнення", "type": "text", "tab": "Пункти 17–19", "order": 6},
        {"tag": "ПРИЧИНА_РОЗБІЖНОСТІ", "label": "18. Причини розбіжності діагнозів (код 1–6 або текст)", "type": "text", "tab": "Пункти 17–19", "order": 7},
        {"tag": "ПРИЧИНА_1А", "label": "19. І. а) Безпосередня причина смерті", "type": "text", "tab": "Пункти 17–19", "order": 8},
        {"tag": "ПРИЧИНА_1Б", "label": "19. І. б) Стан, що зумовив безпосередню причину", "type": "text", "tab": "Пункти 17–19", "order": 9},
        {"tag": "ПРИЧИНА_1В", "label": "19. І. в) Основна причина смерті / попередній стан", "type": "text", "tab": "Пункти 17–19", "order": 10},
        {"tag": "ПРИЧИНА_1Г", "label": "19. І. г) Додатковий стан", "type": "text", "tab": "Пункти 17–19", "order": 11},
        {"tag": "ПРИЧИНА_2", "label": "19. ІІ. Інші суттєві стани, які сприяли смерті", "type": "textarea", "tab": "Пункти 17–19", "order": 12},
        {"tag": "АКУШЕРСЬКИЙ_АНАМНЕЗ", "label": "19. Акушерський анамнез (у разі смерті жінок)", "type": "text", "tab": "Пункти 17–19", "order": 13},
        {"tag": "МКХ10", "label": "Код за МКХ-10", "type": "text", "tab": "Пункти 17–19", "order": 14, "placeholder": "напр. M46.25"},

        # --- Тексти ---
        {"tag": "КП_ЕПІКРИЗ", "label": "20–21. Клінічно-патолого-анатомічний епікриз", "type": "textarea_large", "tab": "Тексти", "order": 1},
        {"tag": "ТЕКСТ_ПРОТОКОЛУ", "label": "23. Текст протоколу", "type": "textarea_large", "tab": "Тексти", "order": 2},
        {"tag": "STATUS_LOCALIS", "label": "24. Місцевий стан (status localis)", "type": "textarea_large", "tab": "Тексти", "order": 3},
        {"tag": "ГІСТОЛОГІЯ", "label": "25. Результати гістологічного дослідження", "type": "textarea_large", "tab": "Тексти", "order": 4},

        # --- Антропометрія ---
        {"tag": "ЗРІСТ", "label": "Зріст (см)", "type": "text", "tab": "Антропометрія", "order": 1},
        {"tag": "ВАГА_ТІЛА", "label": "Вага тіла (кг)", "type": "text", "tab": "Антропометрія", "order": 2},
        {"tag": "ВАГА_МОЗОК", "label": "Вага мозку (г)", "type": "text", "tab": "Антропометрія", "order": 3},
        {"tag": "ВАГА_СЕРЦЕ", "label": "Вага серця (г)", "type": "text", "tab": "Антропометрія", "order": 4},
        {"tag": "ВАГА_ЛЕГЕНІ", "label": "Вага легень (г) — права / ліва", "type": "text", "tab": "Антропометрія", "order": 5, "placeholder": "650/600"},
        {"tag": "ВАГА_ПЕЧІНКА", "label": "Вага печінки (г)", "type": "text", "tab": "Антропометрія", "order": 6},
        {"tag": "ВАГА_СЕЛЕЗІНКА", "label": "Вага селезінки (г)", "type": "text", "tab": "Антропометрія", "order": 7},
        {"tag": "ВАГА_НИРКА_ЛІВА", "label": "Вага нирки — ліва (г)", "type": "text", "tab": "Антропометрія", "order": 8},
        {"tag": "ВАГА_НИРКА_ПРАВА", "label": "Вага нирки — права (г)", "type": "text", "tab": "Антропометрія", "order": 9},
        {"tag": "ШМАТОЧКІВ", "label": "Взято шматочків для гістології", "type": "text", "tab": "Антропометрія", "order": 10},
        {"tag": "БЛОКІВ", "label": "Виготовлено блоків", "type": "text", "tab": "Антропометрія", "order": 11},
        {"tag": "ІНШИЙ_МАТЕРІАЛ", "label": "Взято матеріал для інших методів дослідження", "type": "text", "tab": "Антропометрія", "order": 12},

        # --- Кінцеве ---
        {"tag": "СТОРІНОК", "label": "Протокольна частина на (сторінках)", "type": "text", "tab": "Кінцеве", "order": 1, "placeholder": "розраховується автоматично через MS Word (залиште порожнім або введіть вручну)"},
        {"tag": "ДОДАТОК_АРКУШІВ", "label": "Додаток на (аркушах)", "type": "text", "tab": "Кінцеве", "order": 2},
        {"tag": "СХЕМИ_МАЛЮНКИ", "label": "Схеми, таблиці, малюнки (скільки)", "type": "text", "tab": "Кінцеве", "order": 3},
        {"tag": "ДАТА_КОНФЕРЕНЦІЇ", "label": "Дата обговорення на конференції", "type": "text", "tab": "Кінцеве", "order": 4},
        {"tag": "ПАТОЛОГОАНАТОМ", "label": "Патологоанатом (прізвище, ініціали)", "type": "text", "tab": "Кінцеве", "order": 5},
        {"tag": "ЗАВ_ВІДДІЛЕННЯ", "label": "Завідувач відділення (прізвище, ініціали)", "type": "text", "tab": "Кінцеве", "order": 6},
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
    import sys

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
            elif item.filename == "word/header1.xml":
                data = patch_header1(data)
            elif item.filename in ("word/footer1.xml", "word/footer2.xml"):
                data = patch_footer(data)
            zout.writestr(item, data)

    out_json.write_text(json.dumps(FIELDS_SPEC, ensure_ascii=False, indent=2), encoding="utf-8")

    found_tags = set()
    with zipfile.ZipFile(out_docx, "r") as z:
        for name in z.namelist():
            if name.endswith(".xml"):
                txt = z.read(name).decode("utf-8", errors="ignore")
                found_tags.update(re.findall(r"\{\{([^}]+)\}\}", txt))

    expected_tags = {f["tag"] for f in FIELDS_SPEC["fields"]} | AUTO_COMPUTED_TAGS
    print(f"Created: {out_docx} ({out_docx.stat().st_size} bytes)")
    print(f"Created: {out_json}")
    print(f"Unique tags in docx: {len(found_tags)}, expected: {len(expected_tags)}")
    assert found_tags == expected_tags, f"Mismatch: {found_tags ^ expected_tags}"
    print("ALL v2 TAGS MATCH 100%!")


if __name__ == "__main__":
    build()
