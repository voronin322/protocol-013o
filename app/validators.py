"""Автопідрахунок ліжко-днів та неблокуючі перевірки перед формуванням DOCX."""

from __future__ import annotations

import re
from datetime import date
from typing import Mapping

from .models import FieldSpec

UA_MONTHS = {
    "січня": 1,
    "лютого": 2,
    "березня": 3,
    "квітня": 4,
    "травня": 5,
    "червня": 6,
    "липня": 7,
    "серпня": 8,
    "вересня": 9,
    "жовтня": 10,
    "листопада": 11,
    "грудня": 12,
}


def parse_date(raw: str) -> date | None:
    """Розпізнає дату з українського медичного тексту:
    '28.08.2026', '01.10.2026 р. 14:50', '2026-10-01', '2 жовтня 2026 року'.
    """
    if not raw or not raw.strip():
        return None
    s = raw.strip()

    # ДД.ММ.РРРР або ДД/ММ/РРРР
    m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(y, mo, d)
        except ValueError:
            return None

    # РРРР-ММ-ДД
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(y, mo, d)
        except ValueError:
            return None

    # '2 жовтня 2026'
    m = re.search(
        r"(\d{1,2})\s+([а-яіїєґА-ЯІЇЄҐ]+)\s+(\d{4})",
        s,
    )
    if m:
        d = int(m.group(1))
        month_name = m.group(2).lower()
        y = int(m.group(3))
        mo = UA_MONTHS.get(month_name)
        if mo:
            try:
                return date(y, mo, d)
            except ValueError:
                return None

    return None


def calculate_bed_days(admit_raw: str, death_raw: str) -> int | None:
    """Рахує ліжко-дні: день надходження і день вибуття (смерті) = один день.
    Якщо дата смерті раніше дати надходження — повертає None.
    """
    d_admit = parse_date(admit_raw)
    d_death = parse_date(death_raw)
    if d_admit is None or d_death is None:
        return None
    diff = (d_death - d_admit).days
    if diff < 0:
        return None
    return max(1, diff)


def _extract_ints(val: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", val or "")]


def _check_organ_weights(values: Mapping[str, str]) -> list[str]:
    """Порівнює масу органів у полях антропометрії з масою, згаданою в ТЕКСТ_ПРОТОКОЛУ."""
    protocol_text = values.get("ТЕКСТ_ПРОТОКОЛУ", "") or ""
    if not protocol_text.strip():
        return []

    warnings: list[str] = []
    # Розбиваємо текст на речення для точнішого зв'язування органа з його масою
    sentences = re.split(r"[.!?\n]+", protocol_text)

    # 1. Непарні органи
    single_organs = [
        ("ВАГА_МОЗОК", "Мозок", r"\b(?:головн\w+\s+)?моз[оа]к\w*"),
        ("ВАГА_СЕРЦЕ", "Серце", r"\bсерц[еяі]\b"),
        ("ВАГА_ПЕЧІНКА", "Печінка", r"\bпечінк\w*"),
        ("ВАГА_СЕЛЕЗІНКА", "Селезінка", r"\bселезінк\w*"),
    ]
    weight_pat = re.compile(r"(?:мас(?:а|ою|и)?|ваг(?:а|ою|и)?)\s*(?:[—–\-:]|\s)*\s*(\d{2,4})\s*г\b", re.I)

    for tag, title, organ_regex in single_organs:
        field_nums = _extract_ints(values.get(tag, ""))
        if not field_nums:
            continue
        expected = field_nums[0]
        organ_re = re.compile(organ_regex, re.I)
        found_weights: list[int] = []
        for sent in sentences:
            if organ_re.search(sent):
                for wm in weight_pat.finditer(sent):
                    found_weights.append(int(wm.group(1)))
        if found_weights and expected not in found_weights:
            found_str = ", ".join(f"{w} г" for w in sorted(set(found_weights)))
            warnings.append(
                f"Маса органа «{title}»: у полі вказано {expected} г, "
                f"а в тексті протоколу знайдено {found_str}."
            )

    # 2. Легені (у полі часто '650/600' або одне число)
    lung_nums = _extract_ints(values.get("ВАГА_ЛЕГЕНІ", ""))
    if lung_nums:
        lung_re = re.compile(r"\bлеген[яіь]\w*", re.I)
        found_lung_weights: list[int] = []
        for sent in sentences:
            if lung_re.search(sent):
                for wm in weight_pat.finditer(sent):
                    found_lung_weights.append(int(wm.group(1)))
        if found_lung_weights:
            # Перевіряємо, чи всі знайдені маси узгоджуються з полем (або їхньою сумою)
            allowed = set(lung_nums)
            if len(lung_nums) == 2:
                allowed.add(sum(lung_nums))
            mismatched = [w for w in found_lung_weights if w not in allowed]
            if mismatched:
                warnings.append(
                    f"Маса органа «Легені»: у полі вказано «{values.get('ВАГА_ЛЕГЕНІ', '').strip()}», "
                    f"а в тексті протоколу знайдено {', '.join(f'{w} г' for w in sorted(set(found_lung_weights)))}."
                )

    # 3. Ліва та права нирка (особлива увага до лівої/правої!)
    left_nums = _extract_ints(values.get("ВАГА_НИРКА_ЛІВА", ""))
    right_nums = _extract_ints(values.get("ВАГА_НИРКА_ПРАВА", ""))
    left_expected = left_nums[0] if left_nums else None
    right_expected = right_nums[0] if right_nums else None

    if left_expected is not None or right_expected is not None:
        left_found: list[int] = []
        right_found: list[int] = []

        # Шукаємо фрази з явною стороною + нирка + маса
        pat_left_before = re.compile(
            r"лів(?:а|ої|ій|у)\s+нирк\w*[^.;\n]{0,120}?(?:мас(?:а|ою|и)?|ваг(?:а|ою|и)?)\s*(?:[—–\-:]|\s)*\s*(\d{2,4})\s*г\b",
            re.I,
        )
        pat_right_before = re.compile(
            r"прав(?:а|ої|ій|у)\s+нирк\w*[^.;\n]{0,120}?(?:мас(?:а|ою|и)?|ваг(?:а|ою|и)?)\s*(?:[—–\-:]|\s)*\s*(\d{2,4})\s*г\b",
            re.I,
        )
        pat_left_after = re.compile(
            r"нирк\w*\s+(?:ліва|зліва)[^.;\n]{0,120}?(?:мас(?:а|ою|и)?|ваг(?:а|ою|и)?)\s*(?:[—–\-:]|\s)*\s*(\d{2,4})\s*г\b",
            re.I,
        )
        pat_right_after = re.compile(
            r"нирк\w*\s+(?:права|справа)[^.;\n]{0,120}?(?:мас(?:а|ою|и)?|ваг(?:а|ою|и)?)\s*(?:[—–\-:]|\s)*\s*(\d{2,4})\s*г\b",
            re.I,
        )

        for m in pat_left_before.finditer(protocol_text):
            left_found.append(int(m.group(1)))
        for m in pat_left_after.finditer(protocol_text):
            left_found.append(int(m.group(1)))
        for m in pat_right_before.finditer(protocol_text):
            right_found.append(int(m.group(1)))
        for m in pat_right_after.finditer(protocol_text):
            right_found.append(int(m.group(1)))

        if left_expected is not None and left_found and left_expected not in left_found:
            swap_hint = (
                " (можливо, переплутано з правою ниркою!)"
                if right_expected is not None and right_expected in left_found
                else ""
            )
            warnings.append(
                f"Маса лівої нирки: у полі вказано {left_expected} г, "
                f"а в тексті протоколу знайдено {', '.join(f'{w} г' for w in sorted(set(left_found)))}{swap_hint}."
            )

        if right_expected is not None and right_found and right_expected not in right_found:
            swap_hint = (
                " (можливо, переплутано з лівою ниркою!)"
                if left_expected is not None and left_expected in right_found
                else ""
            )
            warnings.append(
                f"Маса правої нирки: у полі вказано {right_expected} г, "
                f"а в тексті протоколу знайдено {', '.join(f'{w} г' for w in sorted(set(right_found)))}{swap_hint}."
            )

    return warnings


def validate_protocol(
    fields: list[FieldSpec],
    values: Mapping[str, str],
) -> list[str]:
    """Повертає список неблокуючих попереджень перед формуванням DOCX."""
    warnings: list[str] = []

    # 1. Дати: смерть раніше госпіталізації, розтин раніше смерті, узгодженість дат протоколу/розтину/свідоцтва
    d_admit = parse_date(values.get("ДОСТАВЛЕНИЙ", ""))
    d_death = parse_date(values.get("ДАТА_СМЕРТІ", ""))
    d_autopsy = parse_date(values.get("ДАТА_РОЗТИНУ", ""))
    d_protocol = parse_date(values.get("ДАТА_ПРОТОКОЛУ", ""))
    d_cert = parse_date(values.get("СВІДОЦТВО_ДАТА", ""))

    if d_admit and d_death and d_death < d_admit:
        warnings.append(
            f"Дата смерті ({d_death.strftime('%d.%m.%Y')}) раніше за дату госпіталізації "
            f"({d_admit.strftime('%d.%m.%Y')})!"
        )
    if d_death and d_autopsy and d_autopsy < d_death:
        warnings.append(
            f"Дата розтину ({d_autopsy.strftime('%d.%m.%Y')}) раніше за дату смерті "
            f"({d_death.strftime('%d.%m.%Y')})!"
        )
    if d_protocol and d_autopsy and d_protocol != d_autopsy:
        warnings.append(
            f"Дата протоколу ({d_protocol.strftime('%d.%m.%Y')}) не збігається з датою розтину "
            f"({d_autopsy.strftime('%d.%m.%Y')})."
        )
    if d_protocol and d_cert and d_protocol != d_cert:
        warnings.append(
            f"Дата свідоцтва про смерть ({d_cert.strftime('%d.%m.%Y')}) не збігається з датою протоколу "
            f"({d_protocol.strftime('%d.%m.%Y')})."
        )
    elif d_autopsy and d_cert and d_autopsy != d_cert:
        warnings.append(
            f"Дата свідоцтва про смерть ({d_cert.strftime('%d.%m.%Y')}) не збігається з датою розтину "
            f"({d_autopsy.strftime('%d.%m.%Y')})."
        )

    # 2. Маса органів у тексті протоколу vs поля антропометрії
    warnings.extend(_check_organ_weights(values))

    # 3. Порожні поля
    empty_labels = [
        f.label for f in fields if not (values.get(f.tag, "") or "").strip()
    ]
    if empty_labels:
        preview = ", ".join(empty_labels[:10])
        suffix = f" ... (усього порожніх: {len(empty_labels)})" if len(empty_labels) > 10 else f" (усього: {len(empty_labels)})"
        warnings.append(f"Незаповнені поля: {preview}{suffix}.")

    return warnings
