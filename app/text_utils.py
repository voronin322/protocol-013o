"""Допоміжні функції обробки тексту під час вставки з буфера обміну."""

from __future__ import annotations


def clean_spreadsheet_paste(text: str) -> str:
    """Прибирає зовнішні лапки, які додає Google Таблиці / Excel при копіюванні
    багаторядкової комірки ("..."), і перетворює подвоєні "" на " лише в цьому випадку.

    Лапки всередині звичайного тексту не чіпаються.
    """
    if not text:
        return text

    # Google Таблиці можуть додавати один завершальний перенос рядка після закриваючої "
    trailing_nl = ""
    core = text
    if core.endswith("\r\n"):
        core = core[:-2]
        trailing_nl = "\r\n"
    elif core.endswith("\n"):
        core = core[:-1]
        trailing_nl = "\n"

    if len(core) >= 2 and core.startswith('"') and core.endswith('"'):
        inner = core[1:-1]
        # Перевіряємо, що всі внутрішні лапки парні (""), як у CSV/Google Sheets escaping.
        # Якщо трапляється непарна одинарна лапка всередині — це не обгортка Google Таблиць
        # (наприклад, звичайний текст `"слово1" і "слово2"`), тому нічого не змінюємо.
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

    return text
