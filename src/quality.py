"""Explainable, heuristic data quality checks."""

import re
from datetime import date, datetime

import pandas as pd
from pandas.api.types import is_bool_dtype, is_datetime64_any_dtype, is_numeric_dtype

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def missing_mask(series: pd.Series) -> pd.Series:
    """Treat actual nulls and blank strings as missing."""
    return series.isna() | series.map(lambda x: isinstance(x, str) and not x.strip())


def date_value(value, order: str = "reject"):
    """Parse known formats without guessing ambiguous slash dates."""
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return pd.Timestamp(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    formats = ["%Y-%m-%d", "%d.%m.%Y", "%Y/%m/%d"]
    if order == "dmy":
        formats.append("%d/%m/%Y")
    elif order == "mdy":
        formats.append("%m/%d/%Y")
    for fmt in formats:
        try:
            return pd.Timestamp(datetime.strptime(value, fmt))
        except ValueError:
            pass
    return None


def iqr_bounds(series: pd.Series) -> tuple[float, float] | None:
    """Return Tukey bounds when at least four numeric values exist."""
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) < 4:
        return None
    q1, q3 = values.quantile([0.25, 0.75])
    return float(q1 - 1.5 * (q3 - q1)), float(q3 + 1.5 * (q3 - q1))


def analyze(df: pd.DataFrame) -> dict:
    """Summarize quality. The score penalizes missing, duplicate and flagged cells."""
    columns = []
    flags = []
    samples = []
    total_missing = 0
    flagged_cells = 0
    for col in df.columns:
        s = df[col]
        missing = missing_mask(s)
        total_missing += int(missing.sum())
        present = s[~missing]
        issues = []
        whitespace = present.map(lambda x: isinstance(x, str) and (x != x.strip() or bool(re.search(r"\s{2,}|[\u200b-\u200d\ufeff]", x))))
        if whitespace.any():
            issues.append(("Пробелы или невидимые символы", whitespace))
        if "email" in str(col).lower() or "почт" in str(col).lower():
            bad = ~present.map(lambda x: bool(EMAIL.fullmatch(str(x).strip())))
            if bad.any():
                issues.append(("Формат email", bad))
        if "date" in str(col).lower() or "дата" in str(col).lower():
            bad = ~present.map(lambda x: date_value(x) is not None)
            if bad.any():
                issues.append(("Дата неверна или неоднозначна", bad))
        nums = pd.to_numeric(present, errors="coerce")
        if len(present) and 0 < nums.notna().sum() < len(present) and nums.notna().mean() >= 0.7:
            issues.append(("Смешанный числовой формат", nums.isna()))
        identifier = bool(re.search(r"(^|_)(id|sku|phone|телефон|артикул)($|_)", str(col).lower()))
        numeric_like = is_numeric_dtype(s) or (len(present) >= 4 and nums.notna().mean() >= 0.8)
        bounds = iqr_bounds(nums) if numeric_like and not identifier else None
        if bounds:
            bad = (nums < bounds[0]) | (nums > bounds[1])
            if bad.any():
                issues.append(("Возможные выбросы IQR", bad))
        flagged_indices = set()
        for label, mask in issues:
            flagged_indices.update(mask[mask].index)
            flags.append({"Столбец": str(col), "Проблема": label, "Количество": int(mask.sum())})
            for idx in mask[mask].index[:max(0, 100 - len(samples))]:
                samples.append({"Индекс строки": str(idx), "Столбец": str(col), "Проблема": label, "Значение": str(s.loc[idx])})
        flagged_cells += len(flagged_indices)
        kind = ("Дата" if is_datetime64_any_dtype(s) else "Логический" if is_bool_dtype(s)
                else "Число" if is_numeric_dtype(s) else "Текст")
        if kind == "Текст" and numeric_like and not identifier:
            kind = "Число в тексте"
        columns.append({"Столбец": str(col), "Тип": kind, "Уникальных": int(present.nunique()),
                        "Пропусков": int(missing.sum()), "Заполнено, %": round(100 * len(present) / max(1, len(s)), 1),
                        "Пусто, %": round(100 * int(missing.sum()) / max(1, len(s)), 1),
                        "Подозрительных": len(flagged_indices)})
    duplicates = int(df.duplicated().sum()) if len(df.columns) else 0
    cells = max(1, df.size)
    score = max(0, round(100 * (1 - min(1, (total_missing + flagged_cells) / cells * 0.7
                                          + duplicates / max(1, len(df)) * 0.3))))
    return {"rows": len(df), "columns": len(df.columns), "missing": total_missing,
            "duplicates": duplicates, "flagged": flagged_cells, "score": score,
            "problems": total_missing + duplicates + flagged_cells,
            "column_stats": columns, "issues": flags, "samples": samples}
