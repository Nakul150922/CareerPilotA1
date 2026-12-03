import pandas as pd
import pytest

from app.errors import ValidationFailure
from app.salary.data_quality import normalise_title, read_salary_csv, validate_salary_frame


def frame(rows):
    cols = ["job_title", "location", "years_experience", "annual_salary", "currency"]
    return pd.DataFrame(rows, columns=cols)


def test_missing_required_column_raises():
    with pytest.raises(ValidationFailure) as exc:
        validate_salary_frame(pd.DataFrame({"job_title": ["a"]}))
    assert "annual_salary" in exc.value.details["missing_columns"]


def test_missing_values_counted_and_rows_dropped():
    df = frame([["SDE", "Pune", "2", "900000", "INR"], ["SDE", "Pune", "", "800000", "INR"], ["SDE", "Pune", "3", None, "INR"]])
    clean, rep = validate_salary_frame(df)
    assert rep.rows_out == 1 and rep.missing_values["years_experience"] == 1 and rep.missing_values["annual_salary"] == 1


def test_duplicates_detected_after_normalisation():
    df = frame([["SDE", "Pune", "2", "900000", "INR"], ["Software Engineer", " pune", "2", "900,000", "INR"]])
    clean, rep = validate_salary_frame(df)
    assert rep.duplicate_rows == 1 and len(clean) == 1


@pytest.mark.parametrize("salary", ["0", "-5", "abc", "2000000000"])
def test_invalid_salary_ranges_removed(salary):
    clean, rep = validate_salary_frame(frame([["a dev", "x", "2", salary, "INR"]]))
    assert len(clean) == 0
    assert rep.invalid_salary_rows + rep.unparseable_numeric_rows == 1


@pytest.mark.parametrize("years", ["-1", "51", "ten"])
def test_invalid_experience_removed(years):
    clean, rep = validate_salary_frame(frame([["a dev", "x", years, "500000", "INR"]]))
    assert len(clean) == 0


def test_invalid_currency_codes_reported():
    clean, rep = validate_salary_frame(frame([["a dev", "x", "2", "500000", "XXX"], ["a dev", "x", "2", "500000", "inr"]]))
    assert rep.invalid_currency_rows == 1 and rep.invalid_currency_codes == ["XXX"] and len(clean) == 1
    assert clean.loc[0, "currency"] == "INR"


def test_source_tier_defaults_to_unverified_with_warning():
    _, rep = validate_salary_frame(frame([["a dev", "x", "2", "500000", "INR"]]))
    assert rep.rows_by_source_tier == {"unverified": 1} and rep.warnings


def test_input_frame_is_not_modified():
    df = frame([["SDE", "Pune", "2", "900,000", "inr"]])
    before = df.copy(deep=True)
    validate_salary_frame(df)
    pd.testing.assert_frame_equal(df, before)


def test_source_csv_not_modified(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("job_title,location,years_experience,annual_salary,currency\nSDE,Pune,2,900000,INR\nSDE,Pune,2,900000,INR\n")
    before = p.read_bytes()
    validate_salary_frame(read_salary_csv(p))
    assert p.read_bytes() == before


def test_missing_file_and_empty_file(tmp_path):
    with pytest.raises(ValidationFailure):
        read_salary_csv(tmp_path / "nope.csv")
    (tmp_path / "e.csv").write_text("")
    with pytest.raises(ValidationFailure):
        read_salary_csv(tmp_path / "e.csv")


def test_normalise_title():
    assert normalise_title("  S.D.E. ") == "sde" or normalise_title("SDE") == "software engineer"
    assert normalise_title("Sr. Software Developer") == "senior software engineer"
    assert normalise_title(None) is None and normalise_title("!!!") is None
