"""Reusable salary-data validation and cleaning.

The functions here never modify the source CSV or the DataFrame passed in;
they return a cleaned *copy* plus a :class:`QualityReport` that describes
exactly what was found and what was removed.

Typical use::

    df = read_salary_csv("salaries.csv")
    clean, report = validate_salary_frame(df)
    print(report.to_dict())
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from ..errors import ValidationFailure

REQUIRED_COLUMNS = ("job_title", "location", "years_experience", "annual_salary", "currency")
OPTIONAL_COLUMNS = ("industry", "education", "company_size", "observation_year", "source", "source_tier")

# ISO 4217 codes the project knows how to format. Extend deliberately.
VALID_CURRENCIES = frozenset({"USD", "EUR", "GBP", "INR", "CAD", "AUD", "SGD", "AED", "JPY", "CHF"})

# Plausibility bounds for annual salaries expressed in *any* supported currency.
# JPY and INR need large ceilings; the lower bound only rejects non-positive and
# obviously truncated values. These are sanity checks, not market claims.
MIN_ANNUAL_SALARY = 1
MAX_ANNUAL_SALARY = 1_000_000_000
MAX_YEARS_EXPERIENCE = 50

SOURCE_TIERS = ("government", "verified_employer", "licensed_dataset", "voluntary_submission", "unverified")

# Small, explicit alias table. Real deployments should grow this from data.
TITLE_ALIASES = {
    "sde": "software engineer",
    "sde 1": "software engineer",
    "sde i": "software engineer",
    "sde 2": "software engineer",
    "swe": "software engineer",
    "software developer": "software engineer",
    "software dev": "software engineer",
    "sw engineer": "software engineer",
    "jr software engineer": "junior software engineer",
    "junior software developer": "junior software engineer",
    "jr software developer": "junior software engineer",
    "sr software engineer": "senior software engineer",
    "senior software developer": "senior software engineer",
    "sr software developer": "senior software engineer",
    "ml engineer": "machine learning engineer",
    "pm": "product manager",
}


def normalise_title(title: object) -> str | None:
    """Lower-case, strip punctuation/whitespace and apply known aliases."""
    if title is None or (isinstance(title, float) and pd.isna(title)):
        return None
    text = re.sub(r"[^a-z0-9]+", " ", str(title).lower()).strip()
    if not text:
        return None
    return TITLE_ALIASES.get(text, text)


@dataclass
class QualityReport:
    rows_in: int = 0
    rows_out: int = 0
    missing_columns: list[str] = field(default_factory=list)
    missing_values: dict[str, int] = field(default_factory=dict)
    duplicate_rows: int = 0
    invalid_salary_rows: int = 0
    invalid_experience_rows: int = 0
    invalid_currency_rows: int = 0
    invalid_currency_codes: list[str] = field(default_factory=list)
    unparseable_numeric_rows: int = 0
    titles_normalised: int = 0
    unique_titles_after: int = 0
    rows_by_currency: dict[str, int] = field(default_factory=dict)
    rows_by_source_tier: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def rows_dropped(self) -> int:
        return self.rows_in - self.rows_out

    def to_dict(self) -> dict:
        data = self.__dict__.copy()
        data["rows_dropped"] = self.rows_dropped
        return data


def read_salary_csv(path: str | Path) -> pd.DataFrame:
    """Read a CSV read-only. Raises :class:`ValidationFailure` for unreadable input."""
    path = Path(path)
    if not path.is_file():
        raise ValidationFailure(f"Dataset not found: {path}")
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=True, skipinitialspace=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise ValidationFailure(f"Could not parse {path.name} as CSV: {exc}") from exc


def validate_salary_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    """Validate and clean a salary DataFrame. Returns ``(clean_copy, report)``.

    Rows are dropped (and counted) when they have missing required values, a
    non-numeric or out-of-range salary/experience, an unsupported currency, or
    are exact duplicates after normalisation. Nothing is silently imputed.
    """
    report = QualityReport(rows_in=len(df))
    work = df.copy()
    work.columns = [str(c).strip().lower() for c in work.columns]

    report.missing_columns = [c for c in REQUIRED_COLUMNS if c not in work.columns]
    if report.missing_columns:
        raise ValidationFailure(
            "Dataset is missing required columns: " + ", ".join(report.missing_columns),
            {"missing_columns": report.missing_columns, "required": list(REQUIRED_COLUMNS)},
        )

    # 1. Missing values in required columns (counted, then dropped).
    for col in REQUIRED_COLUMNS:
        blank = work[col].isna() | (work[col].astype(str).str.strip() == "")
        if blank.any():
            report.missing_values[col] = int(blank.sum())
            work.loc[blank, col] = pd.NA
    work = work.dropna(subset=list(REQUIRED_COLUMNS))

    # 2. Numeric coercion.
    salary = pd.to_numeric(work["annual_salary"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    years = pd.to_numeric(work["years_experience"], errors="coerce")
    bad_numeric = salary.isna() | years.isna()
    report.unparseable_numeric_rows = int(bad_numeric.sum())
    work = work.assign(annual_salary=salary, years_experience=years)[~bad_numeric]

    # 3. Range checks.
    bad_salary = ~work["annual_salary"].between(MIN_ANNUAL_SALARY, MAX_ANNUAL_SALARY)
    report.invalid_salary_rows = int(bad_salary.sum())
    work = work[~bad_salary]
    bad_exp = ~work["years_experience"].between(0, MAX_YEARS_EXPERIENCE)
    report.invalid_experience_rows = int(bad_exp.sum())
    work = work[~bad_exp]

    # 4. Currency validation.
    work = work.assign(currency=work["currency"].astype(str).str.strip().str.upper())
    bad_cur = ~work["currency"].isin(VALID_CURRENCIES)
    report.invalid_currency_rows = int(bad_cur.sum())
    report.invalid_currency_codes = sorted(work.loc[bad_cur, "currency"].unique().tolist())
    work = work[~bad_cur]

    # 5. Normalise categorical text.
    original_titles = work["job_title"].astype(str)
    work = work.assign(job_title=work["job_title"].map(normalise_title))
    work = work.dropna(subset=["job_title"])
    report.titles_normalised = int((original_titles.loc[work.index].str.strip() != work["job_title"]).sum())
    work = work.assign(location=work["location"].astype(str).str.strip().str.lower())
    for col in ("industry", "education"):
        if col in work.columns:
            work[col] = work[col].astype(str).str.strip().str.lower().replace({"nan": pd.NA, "": pd.NA})
    if "source_tier" in work.columns:
        tiers = work["source_tier"].astype(str).str.strip().str.lower()
        unknown = ~tiers.isin(SOURCE_TIERS)
        if unknown.any():
            report.warnings.append(
                f"{int(unknown.sum())} rows have a missing or unknown source_tier; treated as 'unverified'."
            )
        work["source_tier"] = tiers.where(~unknown, "unverified")
    else:
        work["source_tier"] = "unverified"
        report.warnings.append("No source_tier column: every row is treated as 'unverified'.")

    # 6. Duplicates (after normalisation so 'SDE' and 'software engineer' collide).
    before = len(work)
    work = work.drop_duplicates()
    report.duplicate_rows = before - len(work)

    work = work.reset_index(drop=True)
    report.rows_out = len(work)
    report.unique_titles_after = int(work["job_title"].nunique())
    report.rows_by_currency = {k: int(v) for k, v in work["currency"].value_counts().items()}
    report.rows_by_source_tier = {k: int(v) for k, v in work["source_tier"].value_counts().items()}
    if report.rows_out == 0:
        report.warnings.append("No rows survived validation.")
    return work, report
