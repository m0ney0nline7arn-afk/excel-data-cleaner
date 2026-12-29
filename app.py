"""Local Russian-language interface for Excel Data Cleaner."""

import hashlib
import json
import logging
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src import store
from src.downloads import report_bytes, table_bytes
from src.engine import run_rules, validate_profile_rules
from src.presets import PRESETS
from src.quality import analyze
from src.table_io import read_table, sheet_names
from src.ui_rules import METHODS, OPERATIONS, cleaning_page

st.set_page_config(page_title="Excel Data Cleaner", page_icon="▦", layout="wide")
st.markdown("""<style>
    [data-testid="stMetric"] { background: #1E293B; border: 1px solid #334155;
        border-radius: 12px; padding: 16px 18px; }
    [data-testid="stMetricLabel"] { color: #94A3B8; }
    .block-container { padding-top: 2.5rem; }
</style>""", unsafe_allow_html=True)
log = logging.getLogger("excel_data_cleaner")
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
PAGES = ["Главная", "Загрузка", "Анализ", "Очистка", "Предпросмотр", "Профили", "Экспорт", "История", "Настройки"]
for key, default in {"page": "Главная", "rules": [], "uploads": []}.items():
    if key not in st.session_state:
        st.session_state[key] = default
if "next_page" in st.session_state:
    st.session_state.page = st.session_state.pop("next_page")


def go(page):
    st.session_state.next_page = page


def signature():
    return json.dumps([st.session_state.get("file_id"), st.session_state.rules], ensure_ascii=False, sort_keys=True)


def result_data():
    sig = signature()
    cached = st.session_state.get("computed")
    if not cached or cached[0] != sig:
        data, report = run_rules(st.session_state.source, st.session_state.rules)
        st.session_state.computed = (sig, data, report)
    return st.session_state.computed[1:]


def require_source():
    if "source" not in st.session_state:
        st.info("Сначала загрузите таблицу Excel или CSV.")
        st.button("Перейти к загрузке", on_click=go, args=("Загрузка",))
        return False
    st.caption(f"Файл в работе · {st.session_state.filename}")
    return True


def metrics(items):
    for box, (label, value) in zip(st.columns(len(items)), items):
        box.metric(label, value)


def dashboard():
    st.title("Excel Data Cleaner")
    st.write("Подготовка таблиц, контроль качества и повторяемая очистка.")
    history = store.list_history()
    successful = [h for h in history if h["status"] == "success"]
    metrics([("Обработано файлов", len(successful)),
             ("Строк на входе", sum(h["rows_before"] for h in successful)),
             ("Проблем обнаружено", sum(h["problems"] for h in successful)),
             ("Изменено значений", sum(h["changed_values"] for h in successful))])
    st.button("Новая очистка", type="primary", on_click=go, args=("Загрузка",))
    if not history:
        st.info("История пока пуста. Загрузите первый файл, настройте правила и подтвердите результат.")
    else:
        st.subheader("Активность обработки")
        chart = pd.DataFrame(successful)
        if not chart.empty:
            chart["Дата"] = pd.to_datetime(chart["created"], utc=True).dt.date.astype(str)
            counts = chart.groupby("Дата").size().reset_index(name="Файлы")
            fig = px.bar(counts, x="Дата", y="Файлы", color_discrete_sequence=["#38BDF8"])
            fig.update_xaxes(type="category")
            fig.update_layout(height=280, margin=dict(l=20, r=20, t=10, b=20))
            st.plotly_chart(fig, use_container_width=True)
        st.subheader("Последние операции")
        recent = pd.DataFrame(history[:10])[["created", "filename", "rows_before", "changed_values", "status"]]
        recent = recent.rename(columns={"created": "Дата", "filename": "Файл", "rows_before": "Строк",
                                        "changed_values": "Изменено", "status": "Статус"})
        recent["Статус"] = recent["Статус"].map({"success": "Готово", "error": "Ошибка"})
        st.dataframe(recent, hide_index=True)
    if st.session_state.uploads:
        st.subheader("Недавно загруженные в этой сессии")
        st.dataframe(pd.DataFrame(st.session_state.uploads[:10]), hide_index=True)


def upload_page(settings):
    st.title("Загрузка файла")
    upload = st.file_uploader("Перетащите файл сюда или выберите его", type=["xlsx", "csv"],
                              help=f"До {settings['max_file_mb']} МБ. Данные обрабатываются локально.")
    if upload is None:
        return
    data = upload.getvalue()
    if len(data) > settings["max_file_mb"] * 1024 * 1024:
        st.error("Файл превышает лимит из настроек.")
        return
    try:
        sheets = sheet_names(data, upload.name)
    except ValueError as exc:
        st.error(str(exc))
        return
    sheet = st.selectbox("Лист Excel", sheets) if sheets else 0
    encoding, separator = "auto", "auto"
    if not sheets:
        encodings = ["auto", "utf-8-sig", "cp1251", "utf-8"]
        encoding = st.selectbox("Кодировка CSV", encodings, index=encodings.index(settings["csv_encoding"]))
        separators = ["auto", ",", ";", "\t", "|"]
        separator = st.selectbox("Разделитель CSV", separators, index=separators.index(settings["csv_separator"]),
                                 format_func=lambda x: {"auto": "Авто", "\t": "Табуляция"}.get(x, x))
    header = st.number_input("Строка заголовков", min_value=1, max_value=1000, value=1, step=1)
    if st.button("Прочитать и открыть", type="primary"):
        try:
            df = read_table(data, upload.name, sheet=sheet, header=header, encoding=encoding, separator=separator)
        except ValueError as exc:
            st.error(str(exc))
            log.warning("Table import failed")
            store.add_history(upload.name, {}, status="error", error="Ошибка чтения файла")
            return
        file_id = hashlib.sha256(data + json.dumps([sheet, header, encoding, separator]).encode()).hexdigest()
        if st.session_state.get("file_id") != file_id:
            st.session_state.rules = []
            for k in ["computed", "confirmed", "rule_preview"]:
                st.session_state.pop(k, None)
        st.session_state.source = df
        st.session_state.file_id = file_id
        st.session_state.filename = Path(upload.name).name
        st.session_state.uploads = [{"Файл": Path(upload.name).name, "Строк": len(df), "Столбцов": len(df.columns)}] + st.session_state.uploads[:19]
        go("Анализ")
        st.rerun()


def analysis_page(settings):
    st.title("Анализ данных")
    if not require_source():
        return
    df = st.session_state.source
    q = analyze(df)
    metrics([("Строк", q["rows"]), ("Столбцов", q["columns"]), ("Пропусков", q["missing"]),
             ("Дубликатов строк", q["duplicates"]), ("Оценка", f"{q['score']}/100")])
    with st.expander("Как рассчитывается оценка"):
        st.write("Условная оценка учитывает долю пропусков и отмеченных ячеек с весом 70% "
                 "и долю полных дубликатов с весом 30%. Проверки форматов, пробелов и IQR эвристические.")
    st.subheader("Исходные данные")
    st.dataframe(df.head(settings["preview_rows"]), use_container_width=True)
    st.subheader("По столбцам")
    st.dataframe(pd.DataFrame(q["column_stats"]), hide_index=True, use_container_width=True)
    st.subheader("Подозрительные значения")
    if q["issues"]:
        st.dataframe(pd.DataFrame(q["issues"]), hide_index=True)
        with st.expander("Примеры подозрительных значений"):
            st.dataframe(pd.DataFrame(q["samples"]), hide_index=True)
    else:
        st.success("Эвристические проверки не нашли проблем.")
    selected = st.multiselect("Проверить повторы по столбцам", list(df.columns))
    if selected:
        repeats = df[df.duplicated(subset=selected, keep=False)]
        st.write(f"Записей в группах повторов · {len(repeats)}")
        st.dataframe(repeats.head(settings["preview_rows"]))
    st.button("Настроить очистку", on_click=go, args=("Очистка",))


def preview_page(settings):
    st.title("Предварительный просмотр")
    if not require_source():
        return
    try:
        result, report = result_data()
    except ValueError as exc:
        st.error(str(exc))
        return
    metrics([("Строк до", report["rows_before"]), ("Строк после", report["rows_after"]),
             ("Изменено значений", report["changed_values"]), ("Затронуто строк", report["affected_rows"])])
    if not report["changed_values"] and report["rows_before"] == report["rows_after"] and not report["added_columns"] and not report["removed_columns"]:
        st.info("Правила не изменили данные. Проверки могут содержать замечания.")
    if report["added_columns"] or report["removed_columns"]:
        st.write("Добавлены", report["added_columns"], "Удалены", report["removed_columns"])
    view = st.radio("Таблица", ["Исходная", "Обработанная"], horizontal=True)
    st.dataframe((st.session_state.source if view == "Исходная" else result).head(settings["preview_rows"]),
                 use_container_width=True)
    with st.expander("Изменённые значения и удалённые строки"):
        if report["changes_sample"]:
            st.dataframe(pd.DataFrame(report["changes_sample"]), hide_index=True)
        if report["deleted_sample"]:
            st.dataframe(pd.DataFrame(report["deleted_sample"]), hide_index=True)
        if not report["changes_sample"] and not report["deleted_sample"]:
            st.caption("Изменённых ячеек и удалённых строк нет.")
        st.caption("Показано до 100 примеров каждого типа.")
    with st.expander("Результаты правил и оставшиеся замечания"):
        for step in report["steps"]:
            st.write(f"{OPERATIONS.get(step['rule']['op'], step['rule']['op'])} · изменено {step['changed_values']} · удалено {step['removed_rows']}")
            for issue in step["issues"]:
                st.warning(issue)
        for issue in report["remaining_issues"]:
            st.write(issue)
        for issue in report["remaining_checks"]:
            st.warning(issue)
    if st.button("Подтвердить результат", type="primary"):
        store.add_history(st.session_state.filename, report)
        st.session_state.confirmed = signature()
        log.info("Cleaning result confirmed")
        go("Экспорт")
        st.rerun()
    st.button("Изменить правила", on_click=go, args=("Очистка",))


def apply_profile(profile, key):
    if "source" not in st.session_state:
        st.info("Загрузите файл, чтобы применить профиль.")
        return
    diff = store.schema_difference(profile["schema"], list(st.session_state.source.columns))
    if diff["missing"]:
        st.warning("Отсутствуют столбцы · " + ", ".join(diff["missing"]))
        return
    accepted = True
    if diff["extra"]:
        st.warning("Дополнительные столбцы · " + ", ".join(diff["extra"]))
        accepted = st.checkbox("Использовать профиль с дополнительными столбцами", key=f"extra_{key}")
    if st.button("Применить профиль", key=f"apply_{key}", disabled=not accepted):
        try:
            run_rules(st.session_state.source, profile["rules"])
        except ValueError as exc:
            st.error(str(exc))
            return
        st.session_state.rules = profile["rules"]
        st.session_state.pop("rule_preview", None)
        go("Предпросмотр")
        st.rerun()


def profiles_page():
    st.title("Профили очистки")
    st.write("Сохраняйте последовательности правил для файлов с одинаковой структурой.")
    profiles = store.list_profiles()
    mode = st.radio("Раздел", ["Сохранённые", "Готовые сценарии", "Создать или изменить"], horizontal=True)
    if mode == "Сохранённые":
        if not profiles:
            st.info("Сохранённых профилей пока нет.")
        for p in profiles:
            with st.expander(p["name"]):
                st.write(p["description"])
                show_rules(p["rules"])
                apply_profile(p, p["id"])
                confirm = st.checkbox("Подтверждаю удаление", key=f"delcheck_{p['id']}")
                if st.button("Удалить профиль", key=f"del_{p['id']}", disabled=not confirm):
                    store.delete_profile(p["id"])
                    st.rerun()
    elif mode == "Готовые сценарии":
        for name, preset in PRESETS.items():
            with st.expander(name):
                st.caption("Минимальные обязательные столбцы · " + ", ".join(preset["schema"]))
                show_rules(preset["rules"])
                apply_profile(preset, name)
                if st.button("Сохранить копию", key=f"copy_{name}"):
                    try:
                        store.save_profile(name, "Готовый сценарий", preset["schema"], preset["rules"])
                        st.success("Профиль сохранён.")
                    except ValueError as exc:
                        st.error(str(exc))
    else:
        choices = {"Новый из текущих правил": None, **{p["name"]: p for p in profiles}}
        selected = st.selectbox("Профиль", list(choices))
        p = choices[selected]
        schema = p["schema"] if p else list(st.session_state.source.columns) if "source" in st.session_state else []
        rules = p["rules"] if p else st.session_state.rules
        name = st.text_input("Название", value=p["name"] if p else "")
        desc = st.text_input("Описание", value=p["description"] if p else "")
        schema_text = st.text_area("Ожидаемые столбцы, JSON", value=json.dumps(schema, ensure_ascii=False))
        rules_text = st.text_area("Правила, JSON", value=json.dumps(rules, ensure_ascii=False, indent=2), height=260)
        if st.button("Сохранить профиль", type="primary"):
            try:
                schema, rules = json.loads(schema_text), json.loads(rules_text)
                if not isinstance(schema, list) or not schema or any(not isinstance(c, str) or not c for c in schema) or len(set(schema)) != len(schema):
                    raise ValueError("Укажите уникальные имена столбцов.")
                if not isinstance(rules, list) or any(not isinstance(r, dict) for r in rules):
                    raise ValueError("Правила должны быть списком объектов.")
                validate_profile_rules(rules, schema)
                store.save_profile(name, desc, schema, rules, p["id"] if p else None)
                st.success("Профиль сохранён.")
            except (ValueError, TypeError) as exc:
                st.error(str(exc))


def show_rules(rules):
    for i, rule in enumerate(rules, 1):
        title = OPERATIONS.get(rule.get("op"), rule.get("op", ""))
        st.write(f"{i}. {title} · {', '.join(rule.get('columns', [])) or 'вся таблица'}")


def export_page():
    st.title("Экспорт результата")
    if not require_source():
        return
    if st.session_state.get("confirmed") != signature():
        st.info("Сначала подтвердите текущий результат на странице предпросмотра.")
        st.button("К предпросмотру", on_click=go, args=("Предпросмотр",))
        return
    result, report = result_data()
    st.write(f"Готово строк · {len(result)}")
    fmt = st.selectbox("Формат таблицы", ["xlsx", "csv"])
    if st.button("Подготовить файл"):
        try:
            st.session_state.download = (signature(), fmt, table_bytes(result, fmt))
        except ValueError as exc:
            st.error(str(exc))
    prepared = st.session_state.get("download")
    if prepared and prepared[:2] == (signature(), fmt):
        st.download_button("Скачать таблицу", prepared[2], file_name=f"cleaned_data.{fmt}")
    st.download_button("Скачать отчёт JSON", report_bytes(report), file_name="cleaning_report.json",
                       mime="application/json")


def history_page():
    st.title("История операций")
    history = store.list_history()
    if not history:
        st.info("Операций пока нет.")
    for h in history:
        with st.expander(f"{h['created']} · {h['filename']} · {'Готово' if h['status'] == 'success' else 'Ошибка'}"):
            st.write(f"Строки · {h['rows_before']} → {h['rows_after']}")
            st.write(f"Столбцы · {h['columns_before']} → {h['columns_after']}")
            st.write(f"Проблем · {h['problems']} · Изменено значений · {h['changed_values']}")
            st.write("Правила", [OPERATIONS.get(r.get("op"), r.get("op")) for r in h["rules"]])
            if h["error"]:
                st.error(h["error"])


def settings_page(settings):
    st.title("Настройки")
    formats = ["iso", "dmy", "mdy"]
    separators = ["auto", ",", ";", "\t", "|"]
    encodings = ["auto", "utf-8-sig", "cp1251", "utf-8"]
    date_fmt = st.selectbox("Формат дат по умолчанию", formats, index=formats.index(settings["date_format"]),
                            format_func=lambda x: {"iso": "ГГГГ-ММ-ДД", "dmy": "ДД.ММ.ГГГГ", "mdy": "ММ/ДД/ГГГГ"}[x])
    sep = st.selectbox("Разделитель CSV", separators, index=separators.index(settings["csv_separator"]),
                       format_func=lambda x: {"auto": "Авто", "\t": "Табуляция"}.get(x, x))
    enc = st.selectbox("Кодировка CSV", encodings, index=encodings.index(settings["csv_encoding"]))
    method = st.selectbox("Способ заполнения пропусков", list(METHODS),
                          index=list(METHODS).index(settings["missing_method"]), format_func=METHODS.get)
    rows = st.number_input("Строк в предпросмотре", 10, 1000, settings["preview_rows"], step=10)
    size = st.number_input("Лимит файла, МБ", 1, 25, settings["max_file_mb"])
    if st.button("Сохранить настройки", type="primary"):
        store.save_settings(dict(date_format=date_fmt, csv_separator=sep, csv_encoding=enc,
                                 missing_method=method, preview_rows=rows, max_file_mb=size))
        st.success("Настройки сохранены.")
    st.subheader("Локальная история")
    confirm = st.checkbox("Подтверждаю удаление всей истории")
    if st.button("Очистить историю", disabled=not confirm):
        store.clear_history()
        st.success("История очищена.")
    st.button("Управление профилями", on_click=go, args=("Профили",))


settings = store.get_settings()
with st.sidebar:
    st.markdown("## ▦ Data Cleaner")
    st.caption("Рабочее пространство")
    st.radio("Навигация", PAGES, key="page", label_visibility="collapsed")
    st.divider()
    st.caption("Локальная обработка")

page = st.session_state.page
if page == "Главная":
    dashboard()
elif page == "Загрузка":
    upload_page(settings)
elif page == "Анализ":
    analysis_page(settings)
elif page == "Очистка":
    if require_source():
        cleaning_page(st.session_state.source, settings)
elif page == "Предпросмотр":
    preview_page(settings)
elif page == "Профили":
    profiles_page()
elif page == "Экспорт":
    export_page()
elif page == "История":
    history_page()
elif page == "Настройки":
    settings_page(settings)
