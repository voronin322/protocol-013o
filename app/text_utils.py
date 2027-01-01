"""Допоміжні функції обробки тексту під час вставки з буфера обміну."""

from __future__ import annotations


def clean_spreadsheet_paste(text: str) -> str:
    """Прибирає зовнішні лапки, які додають Google Таблиці / Excel при копіюванні
    комірки ("..."), і перетворює подвоєні "" на " лише в цьому випадку.

    Лапки всередині звичайного тексту не чіпаються.
    """
    if not text:
        return text

    core = text
    # Google Таблиці можуть додавати пробіли/переноси після закриваючої "
    core_stripped = core.rstrip("\r\n")
    if len(core_stripped) >= 2 and core_stripped.startswith('"') and core_stripped.endswith('"'):
        inner = core_stripped[1:-1]
        # Перевіряємо, чи це обгортка CSV/Google Таблиць:
        # усі внутрішні лапки парні (""), АБО це багаторядковий текст, де зовнішні " огортають увесь блок
        i = 0
        valid_csv_quoted = True
        while i < len(inner):
            if inner[i] == '"':
                if i + 1 < len(inner) and inner[i + 1] == '"':
                    i += 2
                    continue
                valid_csv_quoted = False
                break
            i += 1
        if valid_csv_quoted:
            return inner.replace('""', '"')
        if "\n" in inner and '"' not in inner:
            return inner

    return text
