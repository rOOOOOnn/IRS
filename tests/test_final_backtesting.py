
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from irs_project.backtesting.backtest import christoffersen_test, kupiec_test
from irs_project.backtesting.es_calibration import (
    _equal_tailed_p,
    bootstrap_es_ci,
    es_identification,
)
from irs_project.backtesting.reporting import (
    classify_exclusions,
    common_dates,
    coverage,
    validate_and_scope,
)


def test_kupiec_no_exceedances():
    result = kupiec_test(
        np.zeros(100, dtype=int),
        0.95
    )

    assert np.isfinite(result["LR_UC"])
    assert 0 <= result["p_UC"] <= 1


def test_kupiec_expected_exception_rate():
    exceptions = [1] * 5 + [0] * 95

    result = kupiec_test(
        exceptions,
        0.95
    )

    assert result["LR_UC"] == pytest.approx(
        0, abs=1e-12
    )


def test_es_identification():

    residuals = es_identification(
        loss=[20, 0],
        var=[10, 10],
        es=[15, 15],
        confidence=0.95
    )

    assert residuals.tolist() == pytest.approx(
        [195, -5]
    )


def test_es_invalid_input():

    with pytest.raises(ValueError):
        es_identification(
            loss=[1],
            var=[3],
            es=[2],
            confidence=0.95
        )


def test_christoffersen_no_gap_crossing():

    dates = pd.to_datetime([
        "2026-01-05",
        "2026-01-06",
        "2026-01-07",
        "2026-01-08"
    ])

    group = pd.DataFrame({
        "Date": dates,
        "Forecast_As_Of": pd.to_datetime([
            "2026-01-02",
            "2026-01-05",
            "2026-01-06",
            "2026-01-07"
        ]),
        "Valid": [True, True, False, True],
        "Exception": [0, 1, np.nan, 1]
    })

    result = christoffersen_test(group)

    assert result["Transitions"] == 1
    assert result["n01"] == 1
    assert result["n11"] == 0


def test_common_sample_requires_all_models():

    rows = []

    for date in ["2026-01-05", "2026-01-06"]:
        for model in ("HS", "EWMA", "PCA_MC"):
            for level in (0.95, 0.99):

                valid = not (
                    date == "2026-01-06"
                    and model == "HS"
                )

                rows.append({
                    "Date": pd.Timestamp(date),
                    "Model": model,
                    "Confidence_Level": level,
                    "Valid": valid
                })

    df = pd.DataFrame(rows)

    levels = (0.90, 0.99)
    df["Confidence_Level"] = df["Confidence_Level"].replace({0.95: 0.90})
    common = common_dates(df, levels)
    result = coverage(df, common, levels)

    assert result == {
        "Candidate_Dates": 2,
        "Common_Valid_Dates": 1,
        "Failed_Dates": 1
    }


def test_es_bootstrap_handles_gaps():

    dates = pd.bdate_range(
        "2026-01-05",
        periods=55
    )

    forecast_dates = [
        dates[0] - pd.Timedelta(days=3),
        *dates[:-1]
    ]

    group = pd.DataFrame({
        "Date": dates,
        "Forecast_As_Of": forecast_dates,
        "Valid": [True] * 55,
        "Loss": [0.0] * 55,
        "VaR": [10.0] * 55,
        "ES": [15.0] * 55
    })

    group.loc[17, "Valid"] = False

    result = bootstrap_es_ci(
        group,
        0.95,
        simulations=100
    )

    assert result["ES_Segment_Count"] == 2

    assert result["ES_Moment_CI_Lower"] == -5
    assert result["ES_Moment_CI_Upper"] == -5


def test_information_cutoff_rejects_lookahead():

    date = pd.Timestamp("2026-01-06")

    df = pd.DataFrame({
        "Date": [date],
        "Model": ["HS"],
        "Confidence_Level": [0.95],
        "Forecast_As_Of": [date],
        "PnL_Previous_Date": [
            pd.Timestamp("2026-01-05")
        ],
        "Loss": [1.0],
        "VaR": [2.0],
        "ES": [3.0],
        "Valid": [True],
        "Exception": [0.0]
    })

    alignment = pd.DataFrame({
        "Date": [date],
        "Information_Cutoff": [date]
    })

    diagnostics = pd.DataFrame({
        "Date": [date],
        "Model": ["HS"],
        "Status": ["SUCCESS"],
        "Reason": [""]
    })

    config = {
        "splits": {
            "test": {
                "start": "2023-05-31",
                "end": None
            }
        }
    }

    result = validate_and_scope(
        df,
        alignment,
        diagnostics,
        config
    )

    assert not bool(result.loc[0, "Valid"])

    assert (
        result.loc[0, "Invalid_Reason"]
        == "TIME_ALIGNMENT"
    )


def test_duplicate_diagnostics_rejected():

    date = pd.Timestamp("2026-01-06")
    previous = pd.Timestamp("2026-01-05")

    df = pd.DataFrame({
        "Date": [date],
        "Model": ["HS"],
        "Confidence_Level": [0.95],
        "Forecast_As_Of": [previous],
        "PnL_Previous_Date": [previous],
        "Loss": [1.0],
        "VaR": [2.0],
        "ES": [3.0],
        "Valid": [True],
        "Exception": [0.0]
    })

    alignment = pd.DataFrame({
        "Date": [date],
        "Information_Cutoff": [previous]
    })

    diagnostics = pd.DataFrame({
        "Date": [date, date],
        "Model": ["HS", "HS"],
        "Status": ["SUCCESS", "SUCCESS"],
        "Reason": ["", ""]
    })

    config = {
        "splits": {
            "test": {
                "start": "2023-05-31",
                "end": None
            }
        }
    }

    with pytest.raises(ValueError, match="Duplicate"):
        validate_and_scope(
            df,
            alignment,
            diagnostics,
            config
        )



@pytest.mark.parametrize("corroborated", [True, False])
def test_interval_exclusion_with_nonbusiness_cutoff(corroborated):
    date = pd.Timestamp("2026-01-06")
    cutoff = date - pd.Timedelta(days=1)
    status = "PNL_INTERVAL_MISMATCH"
    aligned = pd.DataFrame({
        "Date": [date, date],
        "Model": ["HS", "HS"],
        "Confidence_Level": [0.95, 0.99],
        "Status": ["FAILED", "FAILED"],
        "Reason": ["ValueError: Realized PnL interval differs from forecast horizon"] * 2,
        "Invalid_Reason": ["TIME_ALIGNMENT"] * 2,
        "Alignment_Status": [status] * 2,
        "Information_Cutoff": [cutoff] * 2,
        "PnL_Previous_Date": [cutoff - pd.Timedelta(days=1)] * 2,
        "Valid": [False, False],
    })
    alignment = pd.DataFrame({
        "Date": [date],
        "Data_Issues": [
            "NONBUSINESS_CUTOFF;PNL_INTERVAL_MISMATCH"
            if corroborated else "NONBUSINESS_CUTOFF"
        ],
    })
    diagnostics = pd.DataFrame({
        "Date": [date],
        "Model": ["HS"],
        "Information_Cutoff": [cutoff],
        "PnL_Alignment_Status": [status],
    })

    excluded, summary = classify_exclusions(
        aligned, aligned.iloc[:0], alignment, diagnostics
    )
    expected = "REALIZED_PNL_INTERVAL_MISMATCH" if corroborated else "OTHER_UNCLASSIFIED"
    assert excluded["Failure_Category"].tolist() == [expected, expected]
    assert excluded["Reason"].tolist() == aligned["Reason"].tolist()
    assert excluded["Invalid_Reason"].tolist() == aligned["Invalid_Reason"].tolist()
    assert excluded["Failure_Category_Detail"].str.len().gt(0).all()
    counts = summary.set_index("Failure_Category")
    assert counts.loc[expected].tolist() == [1, 2]
    assert counts.loc["TOTAL"].tolist() == [1, 2]



def test_equal_tailed_test_inverts_pivotal_interval_and_handles_ties():
    draws = np.repeat([-2.0, 0.0, 1.0, 5.0], [2, 46, 48, 4])
    left, right = np.quantile(draws, [0.025, 0.975])
    for observed in [-10, left - 0.001, left, 0, right, right + 0.001, 10]:
        p = _equal_tailed_p(draws, observed)
        assert (p < 0.05) == (not left <= observed <= right)
        assert 0 < p <= 1
    assert _equal_tailed_p(np.zeros(100), 0) == 1


def test_legacy_backtesting_entry_point_cannot_write_outputs(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = root / "outputs/backtesting/backtest_results.csv"
    original = output.read_bytes()
    result = subprocess.run(
        [sys.executable, "-m", "irs_project.backtesting.backtest"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "scripts/run_backtesting.py" in result.stderr
    assert output.read_bytes() == original
    assert not list(tmp_path.iterdir())


def test_joint_coverage_uses_transition_endpoints():
    from math import log

    from irs_project.backtesting.backtest import conditional_coverage_test

    dates = pd.date_range("2026-01-01", periods=22, freq="D")
    as_of = dates - pd.Timedelta(days=1)
    # Both segment starts are exceptions and must not enter the joint likelihood.
    as_of = as_of.to_series(index=range(22))
    as_of.iloc[11] -= pd.Timedelta(days=1)
    exceptions = [1, 0, 0, 1, 0, 1, 1, 0, 0, 1, 0] * 2
    group = pd.DataFrame({"Date": dates, "Forecast_As_Of": as_of,
                          "Exception": exceptions, "Valid": True})
    transitions = christoffersen_test(group)
    assert transitions["Transitions"] == 20
    n00, n01, n10, n11 = (transitions[k] for k in ("n00", "n01", "n10", "n11"))
    alt = sum(n * log(n / total) for n, total in (
        (n00, n00 + n01), (n01, n00 + n01), (n10, n10 + n11), (n11, n10 + n11)
    ))
    null = (n00 + n10) * log(0.95) + (n01 + n11) * log(0.05)
    joint = conditional_coverage_test(transitions, 0.95)["LR_CC"]
    assert joint == pytest.approx(2 * (alt - null))
    assert joint != pytest.approx(
        kupiec_test(exceptions, 0.95)["LR_UC"] + transitions["LR_IND"]
    )


def test_backtesting_fails_on_stale_risk_inputs(tmp_path):
    import hashlib
    import json
    import runpy

    script = Path(__file__).resolve().parents[1] / "scripts/run_backtesting.py"
    validate = runpy.run_path(str(script))["validate_risk_manifest"]
    source = "outputs/pricing/irs_mtm_pnl.csv"
    pricing = tmp_path / source
    pricing.parent.mkdir(parents=True)
    pricing.write_bytes(b"Date,Loss\r\n2023-06-01,0\r\n")
    risk = tmp_path / "outputs/risk"
    risk.mkdir()
    digest = hashlib.sha256(pricing.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    (risk / "risk_run_manifest.json").write_text(json.dumps({"source_sha256": {source: digest}}))
    validate(tmp_path)
    pricing.write_bytes(b"Date,Loss\n2023-06-01,9\n")
    with pytest.raises(ValueError, match="Stale risk forecast source"):
        validate(tmp_path)
