"""Sequential, copy-on-write cleaning rules and change reports."""

from decimal import Decimal
import re
import unicodedata

import pandas as pd

from src.quality import EMAIL, analyze, date_value, iqr_bounds, missing_mask

SUPPORTED_OPS = {"text", "fill_missing", "drop_missing", "drop_missing_columns", "drop_empty_columns",
                 "drop_duplicates", "number", "date", "phone", "outliers", "rename", "normalize_headers",
                 "drop_columns", "reorder", "split", "join", "type", "check"}


def validate_profile_rules(rules: list[dict], schema: list[str]) -> None:
    """Validate rule envelopes before saving. Data-dependent checks run on application."""
    if not isinstance(rules, list):
        raise ValueError("Правила должны быть списком объектов.")
    known = set(schema)
    dynamic = False
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("op") not in SUPPORTED_OPS:
            raise ValueError("В профиле есть неизвестная операция.")
        cols = rule.get("columns", [])
        if not isinstance(cols, list) or any(not isinstance(c, str) for c in cols):
            raise ValueError("Столбцы правила должны быть списком имён.")
        if not dynamic and set(cols) - known:
            raise ValueError("В правиле указаны столбцы вне ожидаемой структуры.")
        if rule["op"] == "rename":
            mapping = rule.get("mapping", {})
            if not isinstance(mapping, dict) or not mapping or (not dynamic and set(mapping) - known):
                raise ValueError("Проверьте переименование столбцов.")
            known.difference_update(mapping)
            known.update(mapping.values())
        elif rule["op"] == "drop_columns":
            known.difference_update(cols)
        elif rule["op"] == "join":
            if not rule.get("name"):
                raise ValueError("Укажите имя объединённого столбца.")
            known.add(rule["name"])
        elif rule["op"] in {"split", "normalize_headers"}:
            # Resulting names can depend on actual input values.
            dynamic = True


def _number(value, decimal: str, thousands: str):
    if not isinstance(value, str):
        return value
    text = value.strip()
    if thousands and thousands == decimal:
        raise ValueError("Десятичный разделитель совпадает с разделителем тысяч.")
    sign = r"[+-]?"
    integer = r"\d+"
    if thousands:
        integer = rf"(?:\d+|\d{{1,3}}(?:{re.escape(thousands)}\d{{3}})+)"
    pattern = rf"{sign}{integer}(?:{re.escape(decimal)}\d+)?"
    if not re.fullmatch(pattern, text):
        return value
    # Leading zero identifiers and long integers must remain intact.
    digits = text.lstrip("+-").split(decimal)[0].replace(thousands, "") if thousands else text.lstrip("+-").split(decimal)[0]
    if len(digits) > 1 and digits.startswith("0") or len(digits) > 15:
        return value
    if thousands:
        text = text.replace(thousands, "")
    text = text.replace(decimal, ".")
    if "." in text:
        numeric = float(text)
        return numeric if Decimal(str(numeric)) == Decimal(text) else value
    return int(text)


def _apply(df: pd.DataFrame, rule: dict) -> tuple[pd.DataFrame, dict]:
    op = rule.get("op")
    cols = rule.get("columns", [])
    if not isinstance(cols, list) or any(c not in df.columns for c in cols):
        raise ValueError("В правиле указаны отсутствующие столбцы.")
    if len(cols) != len(set(cols)):
        raise ValueError("Столбцы в правиле повторяются.")
    if op not in {"drop_duplicates", "drop_empty_columns", "normalize_headers", "reorder", "rename"} and not cols:
        raise ValueError("Выберите хотя бы один столбец.")
    info = {"duplicates_removed": 0, "missing_filled": 0, "issues": []}
    if op == "drop_missing":
        mask = pd.concat([missing_mask(df[c]) for c in cols], axis=1)
        df = df.loc[~mask.any(axis=1)].copy()
    elif op == "drop_missing_columns":
        df = df.drop(columns=[c for c in cols if missing_mask(df[c]).any()])
    elif op == "drop_empty_columns":
        df = df.drop(columns=[c for c in df if missing_mask(df[c]).all()])
    elif op == "fill_missing":
        method = rule.get("method", "value")
        for c in cols:
            s = df[c].astype(object)
            mask = missing_mask(s)
            s = s.mask(mask, pd.NA)
            if method == "value":
                filled = s.fillna(rule.get("value", ""))
            elif method in {"mean", "median"}:
                nums = pd.to_numeric(s, errors="coerce")
                value = nums.mean() if method == "mean" else nums.median()
                filled = s.fillna(value) if pd.notna(value) else s
            elif method == "mode":
                modes = s.mode(dropna=True)
                filled = s.fillna(modes.iloc[0]) if len(modes) else s
            elif method == "forward":
                filled = s.ffill()
            elif method == "backward":
                filled = s.bfill()
            else:
                raise ValueError("Неизвестный способ заполнения.")
            info["missing_filled"] += int((mask & ~missing_mask(filled)).sum())
            df[c] = filled
    elif op == "drop_duplicates":
        keep = rule.get("keep", "first")
        if keep not in {"first", "last"}:
            raise ValueError("Выберите первую или последнюю запись.")
        before = len(df)
        if cols and rule.get("preserve_missing", True):
            incomplete = pd.concat([missing_mask(df[c]) for c in cols], axis=1).any(axis=1)
            df = df.loc[~df.index.isin(df.loc[~incomplete].duplicated(subset=cols, keep=keep).loc[lambda s: s].index)].copy()
        else:
            df = df.drop_duplicates(subset=cols or None, keep=keep).copy()
        info["duplicates_removed"] = before - len(df)
    elif op == "text":
        action = rule.get("action")
        if action not in {"trim", "spaces", "lower", "upper", "title", "invisible", "tokens", "remove_chars"}:
            raise ValueError("Неизвестное текстовое правило.")
        def transform(x):
            if not isinstance(x, str):
                return x
            if action == "trim":
                return x.strip()
            if action == "spaces":
                return re.sub(r"\s+", " ", x).strip()
            if action == "lower":
                return x.lower()
            if action == "upper":
                return x.upper()
            if action == "title":
                return x.title()
            if action == "invisible":
                return re.sub(r"[\u200b-\u200d\ufeff]", "", x)
            if action == "tokens":
                tokens = {str(v).casefold() for v in rule.get("tokens", [])}
                return pd.NA if x.strip().casefold() in tokens else x
            if action == "remove_chars":
                chars = rule.get("value", "")
                return x.translate(str.maketrans("", "", chars))
            raise ValueError("Неизвестное текстовое правило.")
        for c in cols:
            df[c] = df[c].astype(object).map(transform)
    elif op == "number":
        decimal = rule.get("decimal", ".")
        thousands = rule.get("thousands", "")
        if decimal not in {".", ","} or thousands not in {"", ".", ",", " ", "\u00a0"} or decimal == thousands:
            raise ValueError("Некорректные числовые разделители.")
        for c in cols:
            converted = df[c].astype(object).map(lambda x: _number(x, decimal, thousands))
            invalid = converted.map(lambda x: isinstance(x, str) and bool(x.strip()))
            if rule.get("invalid", "keep") not in {"keep", "missing"}:
                raise ValueError("Неизвестное действие с некорректными числами.")
            if invalid.any():
                info["issues"].append(f"{c}: не преобразовано {int(invalid.sum())} значений")
            df[c] = converted.mask(invalid, pd.NA) if rule.get("invalid") == "missing" else converted
            if rule.get("decimals") is not None:
                places = int(rule["decimals"])
                if not 0 <= places <= 10:
                    raise ValueError("Точность должна быть от 0 до 10.")
                df[c] = df[c].map(lambda x: round(x, places) if isinstance(x, (int, float)) else x)
    elif op == "phone":
        for c in cols:
            def phone(x):
                if not isinstance(x, str):
                    return x
                if not re.fullmatch(r"\+?[\d\s().-]+", x.strip()):
                    return x
                return re.sub(r"[\s().-]", "", x.strip())
            df[c] = df[c].astype(object).map(phone)
    elif op == "date":
        order = rule.get("order", "reject")
        formats = {"iso": "%Y-%m-%d", "dmy": "%d.%m.%Y", "mdy": "%m/%d/%Y"}
        if order not in {"reject", "dmy", "mdy"} or rule.get("format", "iso") not in formats:
            raise ValueError("Некорректная настройка даты.")
        fmt = formats[rule.get("format", "iso")]
        for c in cols:
            s = df[c].astype(object)
            parsed = s.map(lambda x: date_value(x, order))
            invalid = ~missing_mask(s) & parsed.isna()
            if invalid.any():
                info["issues"].append(f"{c}: неверных или неоднозначных дат {int(invalid.sum())}")
            df[c] = pd.Series([p.strftime(fmt) if p is not None and not pd.isna(p) else v
                               for v, p in zip(s, parsed)], index=s.index, dtype=object)
    elif op == "rename":
        mapping = rule.get("mapping", {})
        if not mapping or any(c not in df for c in mapping) or any(not isinstance(v, str) or not v.strip() for v in mapping.values()):
            raise ValueError("Укажите корректные имена столбцов.")
        names = [mapping.get(c, c) for c in df]
        if len(names) != len(set(names)):
            raise ValueError("Переименование создаёт одинаковые заголовки.")
        df = df.rename(columns=mapping)
    elif op == "normalize_headers":
        names = [re.sub(r"\W+", "_", unicodedata.normalize("NFKC", str(c)).strip().lower()).strip("_") for c in df]
        if any(not n for n in names) or len(set(names)) != len(names):
            raise ValueError("Нормализация создаёт пустые или одинаковые заголовки.")
        df = df.copy()
        df.columns = names
    elif op == "drop_columns":
        df = df.drop(columns=cols)
    elif op == "reorder":
        if len(cols) != len(df.columns):
            raise ValueError("Укажите все столбцы в нужном порядке.")
        df = df.loc[:, cols].copy()
    elif op == "split":
        if len(cols) != 1 or not rule.get("separator"):
            raise ValueError("Для разделения нужны один столбец и разделитель.")
        parts = df[cols[0]].astype("string").str.split(rule["separator"], regex=False, expand=True)
        names = [f"{cols[0]}_{i+1}" for i in range(parts.shape[1])]
        if set(names) & set(df.columns):
            raise ValueError("Имена новых столбцов уже существуют.")
        parts.columns = names
        df = pd.concat([df.drop(columns=cols), parts], axis=1)
    elif op == "join":
        name = str(rule.get("name", "")).strip()
        if not name or name in df:
            raise ValueError("Укажите уникальное имя нового столбца.")
        df[name] = df[cols].fillna("").astype(str).agg(rule.get("separator", " ").join, axis=1)
    elif op == "outliers":
        action = rule.get("action", "keep")
        if action not in {"keep", "drop", "clip"}:
            raise ValueError("Неизвестное действие с выбросами.")
        mask = pd.Series(False, index=df.index)
        for c in cols:
            nums = pd.to_numeric(df[c], errors="coerce")
            bounds = iqr_bounds(nums)
            if not bounds:
                continue
            low, high = bounds
            bad = (nums < low) | (nums > high)
            mask |= bad
            if bad.any():
                info["issues"].append(f"{c}: возможных выбросов {int(bad.sum())}")
            if action == "clip":
                df[c] = df[c].astype(object)
                df.loc[bad, c] = nums[bad].clip(low, high)
        if action == "drop":
            df = df.loc[~mask].copy()
    elif op == "check":
        kind = rule.get("kind")
        for c in cols:
            s = df[c]
            if kind == "required":
                bad = missing_mask(s)
            elif kind == "email":
                bad = ~missing_mask(s) & ~s.map(lambda x: bool(EMAIL.fullmatch(str(x).strip())))
            elif kind == "allowed":
                bad = ~missing_mask(s) & ~s.astype(str).isin(rule.get("values", []))
            elif kind == "nonnegative":
                nums = pd.to_numeric(s, errors="coerce")
                bad = ~missing_mask(s) & (nums.isna() | (nums < 0))
            elif kind == "phone":
                bad = ~missing_mask(s) & ~s.map(lambda x: 7 <= len(re.sub(r"\D", "", str(x))) <= 15)
            else:
                raise ValueError("Неизвестная проверка.")
            if bad.any():
                info["issues"].append(f"{c}: {kind}, нарушений {int(bad.sum())}")
    elif op == "type":
        target = rule.get("type")
        if target not in {"text", "number"}:
            raise ValueError("Неизвестный тип.")
        for c in cols:
            if target == "text":
                df[c] = df[c].astype("string")
            else:
                if df[c].map(lambda x: isinstance(x, str) and bool(x.strip()) and
                             not isinstance(_number(x, ".", ""), (int, float))).any():
                    raise ValueError(f"{c}: есть значения, которые нельзя преобразовать без потери информации.")
                nums = pd.to_numeric(df[c], errors="coerce")
                bad = ~missing_mask(df[c]) & nums.isna()
                if bad.any():
                    raise ValueError(f"{c}: есть значения, которые нельзя преобразовать в число.")
                # Refuse to erase leading zeros.
                if df[c].map(lambda x: isinstance(x, str) and bool(re.match(r"^[+-]?0\d", x.strip()))).any():
                    raise ValueError(f"{c}: преобразование удалит ведущие нули.")
                df[c] = nums
    else:
        raise ValueError(f"Неизвестное правило: {op}")
    return df, info


def run_rules(source: pd.DataFrame, rules: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Apply rules to a copy and return a report without storing source data."""
    if not source.columns.is_unique:
        raise ValueError("Заголовки должны быть уникальными.")
    original = source.reset_index(drop=True).copy(deep=True)
    result = original.copy(deep=True)
    steps, changes, deleted = [], [], []
    affected = set()
    for rule in rules:
        before = result.copy(deep=True)
        try:
            result, info = _apply(result.copy(deep=True), rule)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Правило «{rule.get('op', '?')}»: {exc}") from exc
        removed = before.index.difference(result.index)
        if len(removed) and len(deleted) < 100:
            deleted.extend(before.loc[removed].head(100 - len(deleted)).assign(
                **{"_строка_данных": lambda x: x.index + 1}).to_dict("records"))
        common_rows = before.index.intersection(result.index)
        changed = 0
        touched = set(removed)
        if set(before.columns) != set(result.columns):
            touched.update(common_rows)
        for c in before.columns.intersection(result.columns):
            old = before.loc[common_rows, c].astype(object)
            new = result.loc[common_rows, c].astype(object)
            equal = old.eq(new).fillna(False) | (old.isna() & new.isna())
            different = equal.index[~equal]
            changed += len(different)
            touched.update(different)
            for idx in different[:max(0, 100 - len(changes))]:
                changes.append({"Строка": int(idx) + 1, "Столбец": str(c),
                                "Было": str(old.loc[idx]), "Стало": str(new.loc[idx])})
        affected.update(touched)
        steps.append({"rule": rule, "changed_values": changed, "removed_rows": len(removed),
                      "touched_rows": len(touched), **info})
    quality = analyze(result)
    initial_quality = analyze(original)
    remaining_checks = []
    for rule in rules:
        if rule.get("op") == "check" and all(c in result.columns for c in rule.get("columns", [])):
            _, check = _apply(result.copy(deep=True), rule)
            remaining_checks.extend(check["issues"])
    report = {"rows_before": len(original), "columns_before": len(original.columns),
              "rows_after": len(result), "columns_after": len(result.columns),
              "duplicates_removed": sum(s["duplicates_removed"] for s in steps),
              "missing_filled": sum(s["missing_filled"] for s in steps),
              "changed_values": sum(s["changed_values"] for s in steps),
              "added_columns": list(result.columns.difference(original.columns)),
              "removed_columns": list(original.columns.difference(result.columns)),
              "affected_rows": len(affected), "problems": initial_quality["problems"],
              "steps": steps, "remaining_issues": quality["issues"],
              "remaining_checks": list(dict.fromkeys(remaining_checks)),
              "remaining_missing": quality["missing"], "remaining_duplicates": quality["duplicates"],
              "changes_sample": changes, "deleted_sample": deleted}
    return result.reset_index(drop=True), report
