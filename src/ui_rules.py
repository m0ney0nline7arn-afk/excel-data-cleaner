"""Streamlit controls for building and previewing cleaning rules."""

import json

import pandas as pd
import streamlit as st

from src.engine import run_rules
from src.quality import iqr_bounds

OPERATIONS = {
    "text": "Очистка текста", "fill_missing": "Заполнение пропусков",
    "drop_missing": "Удаление строк с пропусками", "drop_missing_columns": "Удаление столбцов с пропусками",
    "drop_empty_columns": "Удаление пустых столбцов", "drop_duplicates": "Удаление дубликатов",
    "number": "Преобразование чисел", "date": "Нормализация дат", "outliers": "Выбросы IQR",
    "phone": "Нормализация телефонов",
    "rename": "Переименование столбца", "normalize_headers": "Нормализация заголовков",
    "drop_columns": "Удаление столбцов", "reorder": "Порядок столбцов", "split": "Разделение столбца",
    "join": "Объединение столбцов", "type": "Преобразование типа", "check": "Проверка данных",
}
TEXT_ACTIONS = {"trim": "Обрезать края", "spaces": "Свести пробелы", "lower": "Нижний регистр",
                "upper": "Верхний регистр", "title": "Каждое слово с заглавной",
                "invisible": "Удалить невидимые символы", "tokens": "Заменить маркеры на пропуски",
                "remove_chars": "Удалить указанные символы"}
METHODS = {"value": "Заданное значение", "mean": "Среднее", "median": "Медиана", "mode": "Мода",
           "forward": "Предыдущее", "backward": "Следующее"}


def build_rule(columns: list[str], settings: dict) -> dict:
    op = st.selectbox("Операция", list(OPERATIONS), format_func=OPERATIONS.get)
    global_op = op in {"drop_empty_columns", "normalize_headers"}
    cols = [] if global_op else st.multiselect("Столбцы", columns,
                                               help="Для полных дубликатов оставьте список пустым.")
    rule = {"op": op, "columns": cols}
    if op == "text":
        action = st.selectbox("Действие", list(TEXT_ACTIONS), format_func=TEXT_ACTIONS.get)
        rule["action"] = action
        if action == "tokens":
            rule["tokens"] = [x.strip() for x in st.text_input("Маркеры через запятую", "N/A,NULL,None").split(",")]
        if action == "remove_chars":
            rule["value"] = st.text_input("Символы для удаления")
    elif op == "fill_missing":
        method = st.selectbox("Способ", list(METHODS), index=list(METHODS).index(settings["missing_method"]),
                              format_func=METHODS.get)
        rule["method"] = method
        if method == "value":
            rule["value"] = st.text_input("Значение")
    elif op == "drop_duplicates":
        rule["keep"] = st.selectbox("Сохранить", ["first", "last"], format_func=lambda x: {"first": "Первую", "last": "Последнюю"}[x])
        if cols:
            rule["preserve_missing"] = st.checkbox("Сохранять строки с неполным ключом", value=True)
    elif op == "number":
        rule["decimal"] = st.selectbox("Десятичный разделитель", [".", ","])
        choices = ["", " ", ".", ","]
        choices.remove(rule["decimal"])
        rule["thousands"] = st.selectbox("Разделитель тысяч", choices, format_func=lambda x: x or "Нет")
        rule["invalid"] = st.selectbox("Некорректные значения", ["keep", "missing"],
                                       format_func=lambda x: {"keep": "Сохранить", "missing": "Заменить пропуском"}[x])
        if st.checkbox("Округлить"):
            rule["decimals"] = st.number_input("Знаков после запятой", 0, 10, 2)
    elif op == "date":
        rule["order"] = st.selectbox("Даты со слешем", ["reject", "dmy", "mdy"],
                                    format_func=lambda x: {"reject": "Не угадывать", "dmy": "День/месяц/год", "mdy": "Месяц/день/год"}[x])
        formats = {"iso": "ГГГГ-ММ-ДД", "dmy": "ДД.ММ.ГГГГ", "mdy": "ММ/ДД/ГГГГ"}
        rule["format"] = st.selectbox("Формат результата", list(formats), index=list(formats).index(settings["date_format"]),
                                     format_func=formats.get)
    elif op == "outliers":
        rule["action"] = st.selectbox("Действие", ["keep", "clip", "drop"],
                                      format_func=lambda x: {"keep": "Только показать", "clip": "Ограничить границами", "drop": "Удалить строки"}[x])
    elif op == "rename":
        rule["mapping"] = {cols[0]: st.text_input("Новое имя")} if len(cols) == 1 else {}
    elif op == "split":
        rule["separator"] = st.text_input("Разделитель", " ")
    elif op == "join":
        rule["name"] = st.text_input("Имя нового столбца")
        rule["separator"] = st.text_input("Разделитель", " ")
    elif op == "reorder":
        st.caption("Выберите все столбцы в желаемом порядке.")
    elif op == "type":
        rule["type"] = st.selectbox("Тип", ["text", "number"], format_func=lambda x: {"text": "Текст", "number": "Число"}[x])
    elif op == "check":
        kinds = {"required": "Обязательное поле", "email": "Формат email", "phone": "Длина телефона",
                 "nonnegative": "Неотрицательное число", "allowed": "Допустимые значения"}
        rule["kind"] = st.selectbox("Проверка", list(kinds), format_func=kinds.get)
        if rule["kind"] == "allowed":
            rule["values"] = [x.strip() for x in st.text_input("Допустимые значения через запятую").split(",")]
    return rule


def cleaning_page(source: pd.DataFrame, settings: dict) -> None:
    rules = st.session_state.rules
    st.title("Настройка очистки")
    st.caption("Правила выполняются сверху вниз. Исходная таблица остаётся неизменной.")
    try:
        sig = json.dumps([st.session_state.file_id, rules], ensure_ascii=False, sort_keys=True)
        cached = st.session_state.get("computed")
        if not cached or cached[0] != sig:
            data, report = run_rules(source, rules)
            st.session_state.computed = (sig, data, report)
        current, report = st.session_state.computed[1:]
    except ValueError as exc:
        st.error(str(exc))
        current, report = source, None
    if rules:
        for i, rule in enumerate(rules):
            a, up, down, b = st.columns([5, 1, 1, 1])
            a.write(f"{i + 1}. {OPERATIONS.get(rule.get('op'), rule.get('op'))} · {', '.join(rule.get('columns', [])) or 'вся таблица'}")
            if up.button("↑", key=f"up_{i}", disabled=i == 0):
                updated = rules.copy()
                updated[i-1], updated[i] = updated[i], updated[i-1]
                st.session_state.rules = updated
                st.rerun()
            if down.button("↓", key=f"down_{i}", disabled=i == len(rules)-1):
                updated = rules.copy()
                updated[i+1], updated[i] = updated[i], updated[i+1]
                st.session_state.rules = updated
                st.rerun()
            if b.button("Убрать", key=f"remove_{i}"):
                st.session_state.rules = rules[:i] + rules[i+1:]
                st.rerun()
        if st.button("К предварительному просмотру", on_click=lambda: st.session_state.update(page="Предпросмотр")):
            pass
    st.subheader("Добавить правило")
    candidate = build_rule(list(current.columns), settings)
    signature = json.dumps([rules, candidate, st.session_state.file_id], ensure_ascii=False, sort_keys=True)
    if st.button("Проверить правило", disabled=report is None):
        try:
            preview, candidate_report = run_rules(source, rules + [candidate])
            st.session_state.rule_preview = (signature, preview, candidate_report)
        except ValueError as exc:
            st.session_state.pop("rule_preview", None)
            st.error(str(exc))
    pending = st.session_state.get("rule_preview")
    if pending and pending[0] == signature:
        _, preview, candidate_report = pending
        step = candidate_report["steps"][-1]
        st.info(f"Правило удалит строк: {step['removed_rows']}. Изменит значений: {step['changed_values']}. "
                f"Столбцов после правила: {len(preview.columns)}.")
        removed_cols = set(current.columns) - set(preview.columns)
        if removed_cols:
            st.warning(f"Будет удалено столбцов: {len(removed_cols)} · {', '.join(sorted(removed_cols))}")
        if candidate_report["changes_sample"]:
            with st.expander("Примеры изменения ячеек"):
                st.dataframe(pd.DataFrame(candidate_report["changes_sample"]), hide_index=True)
        if step["removed_rows"]:
            st.dataframe(pd.DataFrame(candidate_report["deleted_sample"]).tail(step["removed_rows"]).head(100))
        if candidate["op"] == "drop_duplicates":
            cols = candidate["columns"] or list(current.columns)
            st.caption("Повторяющиеся записи до удаления")
            st.dataframe(current.loc[current.duplicated(subset=cols, keep=False)].head(100))
        if candidate["op"] == "outliers":
            mask = pd.Series(False, index=current.index)
            for col in candidate["columns"]:
                nums = pd.to_numeric(current[col], errors="coerce")
                bounds = iqr_bounds(nums)
                if bounds:
                    mask |= (nums < bounds[0]) | (nums > bounds[1])
            st.caption("Возможные выбросы до изменения")
            st.dataframe(current.loc[mask].head(100))
        st.dataframe(preview.head(settings["preview_rows"]))
        if st.button("Добавить проверенное правило", type="primary"):
            st.session_state.rules = rules + [candidate]
            st.session_state.pop("rule_preview", None)
            st.rerun()
