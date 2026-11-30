"""Validate Phase 1 standardized output schemas and invariants."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from .inspect import configured_path, load_config
from .preprocess import infer_rate_decimal

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "ois_quotes_long.csv": [
        "Date",
        "Ticker",
        "Tenor",
        "Rate_Raw",
        "Rate_Decimal",
        "Source",
        "Field",
        "Security_Description",
        "Quality_Flag",
    ],
    "ois_par_rates_wide.csv": [
        "Date",
        "OIS_1M",
        "OIS_3M",
        "OIS_6M",
        "OIS_1Y",
        "OIS_2Y",
        "OIS_3Y",
        "OIS_4Y",
        "OIS_5Y",
        "OIS_7Y",
        "OIS_10Y",
    ],
    "ois_curve_inputs_5y.csv": [
        "Date",
        "OIS_1M",
        "OIS_3M",
        "OIS_6M",
        "OIS_1Y",
        "OIS_2Y",
        "OIS_3Y",
        "OIS_4Y",
        "OIS_5Y",
    ],
    "incomplete_curve_dates.csv": [
        "Date",
        "Missing_Required_Tenor_Count",
        "Missing_Required_Tenors",
        "Split",
        "Treatment",
    ],
    "ois_curve_missingness_by_tenor.csv": [
        "Tenor",
        "Total_Dates",
        "Missing_Dates",
        "Missing_Rate",
        "Required_For_5Y_Curve",
        "Treatment",
    ],
    "sofr_fixings.csv": ["Date", "SOFR_Raw", "SOFR_Decimal", "Quality_Flag"],
    "sofr_index.csv": ["Date", "SOFR_Index", "Quality_Flag"],
    "data_coverage.csv": [
        "File_Name",
        "Ticker",
        "First_Valid_Observation",
        "Last_Valid_Observation",
    ],
    "data_manifest.csv": ["File_Name", "Relative_Path", "SHA256", "Processing_Status"],
}


def validate_outputs(config: dict[str, Any]) -> list[str]:
    output_directory = configured_path(config, "processed_directory")
    errors: list[str] = []
    frames: dict[str, pd.DataFrame] = {}
    for name, columns in REQUIRED_COLUMNS.items():
        path = output_directory / name
        if not path.exists():
            errors.append(f"Missing output: {name}")
            continue
        frame = pd.read_csv(path)
        frames[name] = frame
        missing_columns = [column for column in columns if column not in frame.columns]
        if missing_columns:
            errors.append(f"{name} missing columns: {missing_columns}")

    long = frames.get("ois_quotes_long.csv")
    if long is not None and {"Date", "Ticker", "Rate_Raw", "Rate_Decimal"} <= set(long):
        if long.duplicated(["Date", "Ticker"]).any():
            errors.append("ois_quotes_long.csv contains duplicate Date/Ticker rows")
        for ticker, quotes in long.groupby("Ticker"):
            declared_unit = config["series"].get(ticker, {}).get("expected_unit")
            raw = pd.to_numeric(quotes["Rate_Raw"], errors="coerce")
            expected, _ = infer_rate_decimal(raw, declared_unit)
            actual = pd.to_numeric(quotes["Rate_Decimal"], errors="coerce")
            matches = (actual - expected).abs().lt(1e-12) | (actual.isna() & expected.isna())
            if not matches.all():
                errors.append(f"{ticker}: Rate_Decimal is inconsistent with configured rate units")

    wide = frames.get("ois_par_rates_wide.csv")
    if wide is not None and not wide.empty:
        dates = pd.to_datetime(wide["Date"], errors="coerce")
        if (dates < pd.Timestamp(config["data"]["main_sample_start"])).any():
            errors.append("ois_par_rates_wide.csv includes pre-main-sample dates")
        if dates.duplicated().any():
            errors.append("ois_par_rates_wide.csv contains duplicate dates")
    curve_inputs = frames.get("ois_curve_inputs_5y.csv")
    incomplete = frames.get("incomplete_curve_dates.csv")
    if curve_inputs is not None:
        required_columns = [column for column in curve_inputs.columns if column.startswith("OIS_")]
        if curve_inputs[required_columns].isna().any().any():
            errors.append("ois_curve_inputs_5y.csv contains missing required tenors")
    if wide is not None and incomplete is not None:
        required_columns = [
            "OIS_1M",
            "OIS_3M",
            "OIS_6M",
            "OIS_1Y",
            "OIS_2Y",
            "OIS_3Y",
            "OIS_4Y",
            "OIS_5Y",
        ]
        expected_incomplete = int(wide[required_columns].isna().any(axis=1).sum())
        if expected_incomplete != len(incomplete):
            errors.append("incomplete_curve_dates.csv does not reconcile to required 1M-5Y nodes")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=None)
    arguments = parser.parse_args()
    errors = validate_outputs(load_config(arguments.config))
    if errors:
        raise SystemExit("Validation failed:\n- " + "\n- ".join(errors))
    print("All required Phase 1 outputs passed validation.")


if __name__ == "__main__":
    main()
