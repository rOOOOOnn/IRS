
"""Final IRS out-of-sample backtesting runner.

Reads existing forecasts and pricing outputs.
Does not rerun risk models or IRS pricing.
"""

import json
from pathlib import Path

import pandas as pd
import yaml

from irs_project.backtesting import backtest
from irs_project.backtesting.es_calibration import bootstrap_es_ci
from irs_project.backtesting.reporting import (
    classify_exclusions,
    common_dates,
    coverage,
    plot_loss_vs_var,
    render_report,
    validate_and_scope,
)
from irs_project.risk.rolling import source_sha256


def validate_risk_manifest(root):
    path = root / "outputs/risk/risk_run_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    hashes = manifest["source_sha256"]
    if manifest.get("partial_run") or "outputs/pricing/irs_mtm_pnl.csv" not in hashes:
        raise ValueError("Backtesting requires a full risk run with pricing provenance")
    for source, digest in hashes.items():
        if source_sha256(root / source) != digest:
            raise ValueError(
                f"Stale risk forecast source: {source}. Rerun scripts/run_risk_models.py"
            )



def decision(p_value):
    """5% significance-level decision."""

    if pd.isna(p_value):
        return "INSUFFICIENT"

    return (
        "REJECT"
        if p_value < 0.05
        else "NOT_REJECT"
    )


def summarize_sample(shared, sample_name):
    """Apply identical VaR and ES diagnostics to a validated sample."""
    results = backtest.summarize_models(
        shared,
        sample_name
    )

    # ---------------------------------------
    # 5. Add ES calibration and average risk
    # ---------------------------------------

    additions = []

    for (model, confidence), group in shared.groupby(
        ["Model", "Confidence_Level"]
    ):

        valid = group[group["Valid"]]

        es_result = bootstrap_es_ci(
            group,
            confidence,
            block_length=10,
            simulations=2000
        )

        additions.append({
            "Model": model,
            "Confidence_Level": confidence,
            "Mean_VaR": valid["VaR"].mean(),
            "Mean_ES": valid["ES"].mean(),
            **es_result
        })

    additions = pd.DataFrame(additions)

    results = results.drop(
        columns=["ES_Moment_Mean"],
        errors="ignore"
    )

    results = results.merge(
        additions,
        on=["Model", "Confidence_Level"],
        validate="one_to_one"
    )

    # ---------------------------------------
    # 6. Statistical decisions
    # ---------------------------------------

    results["UC_Decision_5pct"] = (
        results["p_UC"].map(decision)
    )

    results["IND_Decision_5pct"] = (
        results["p_IND"].map(decision)
    )

    results["CC_Decision_5pct"] = (
        results["p_CC"].map(decision)
    )

    available = results["ES_Bootstrap_p"].notna()
    excludes_zero = (
        results["ES_Moment_CI_Lower"].gt(0) | results["ES_Moment_CI_Upper"].lt(0)
    )
    if not excludes_zero[available].eq(results.loc[available, "ES_Bootstrap_p"].lt(0.05)).all():
        raise ValueError("Pivotal interval and equal-tailed ES p-value decisions disagree")
    results["ES_Diagnostic_Decision_5pct"] = "UNAVAILABLE"
    results.loc[available & excludes_zero, "ES_Diagnostic_Decision_5pct"] = "ZERO_OUTSIDE_CI"
    results.loc[available & ~excludes_zero, "ES_Diagnostic_Decision_5pct"] = "ZERO_IN_CI"

    return results


def main():

    root = Path(__file__).resolve().parents[1]

    # ---------------------------------------
    # 1. Read fixed project configuration
    # ---------------------------------------

    with (root / "config/project.yaml").open() as f:
        project_config = yaml.safe_load(f)

    with (root / "config/risk.yaml").open() as f:
        risk_config = yaml.safe_load(f)["risk"]

    levels = risk_config["confidence_levels"]
    if not levels or len(levels) != len(set(levels)) or not all(0 < level < 1 for level in levels):
        raise ValueError("Invalid risk confidence levels")
    if risk_config["forecast_horizon"] != "1D":
        raise ValueError("Only the 1D risk forecast horizon is supported")
    validate_risk_manifest(root)

    # ---------------------------------------
    # 2. Load existing model outputs
    # ---------------------------------------

    pnl, forecasts, alignment = (
        backtest.read_inputs()
    )

    diagnostics = pd.read_csv(
        root
        / "outputs/risk/risk_forecast_diagnostics.csv"
    )

    # ---------------------------------------
    # 3. Validate data alignment
    # ---------------------------------------

    aligned = backtest.prepare_data(
        pnl,
        forecasts,
        alignment,
        levels,
    )

    aligned = validate_and_scope(
        aligned,
        alignment,
        diagnostics,
        project_config
    )

    # All three models share one test sample.
    shared = common_dates(aligned, levels)

    counts = coverage(aligned, shared, levels)

    if counts["Common_Valid_Dates"] < 40:
        raise ValueError(
            "Insufficient common valid forecast dates"
        )

    results = summarize_sample(shared, "COMMON")

    # ---------------------------------------
    # 7. Save outputs
    # ---------------------------------------

    output = root / "outputs/backtesting"
    output.mkdir(parents=True, exist_ok=True)

    failed, failure_summary = classify_exclusions(
        aligned, shared, alignment, diagnostics
    )
    counts["Failed_Model_Diagnostics"] = len(
        failed.loc[failed["Status"].eq("FAILED"), ["Date", "Model"]].drop_duplicates()
    )

    aligned.to_csv(
        output / "backtest_detail.csv",
        index=False
    )

    shared[shared["Valid"]].to_csv(
        output / "common_sample_detail.csv",
        index=False
    )

    results.to_csv(
        output / "backtest_results.csv",
        index=False
    )

    # Export updated model comparison results
    comparison_columns = [
        "Model",
        "Confidence_Level",
        "Observations",
        "Exceptions",
        "Exception_Rate",
        "Expected_Rate",
        "LR_UC",
        "p_UC",
        "LR_IND",
        "p_IND",
        "LR_CC",
        "p_CC",
        "Mean_VaR",
        "Mean_ES",
        "ES_Moment_Mean",
        "ES_Moment_CI_Lower",
        "ES_Moment_CI_Upper",
        "ES_Bootstrap_p",
        "ES_Moment_Symmetric_CI_Lower",
        "ES_Moment_Symmetric_CI_Upper",
        "ES_Bootstrap_Symmetric_p",
        "VaR_Pinball_Score",
    ]

    comparison = results[comparison_columns].copy()

    comparison.to_csv(output / "model_comparison.csv", index=False)

    failed.to_csv(output / "excluded_forecasts.csv", index=False)
    failure_summary.to_csv(output / "excluded_date_summary.csv", index=False)

    # ---------------------------------------
    # 8. Generate report and figures
    # ---------------------------------------

    render_report(
        results,
        counts,
        failure_summary,
        output / "model_comparison.md"
    )

    plot_loss_vs_var(
        shared,
        output / "figures"
    )

    # ---------------------------------------
    # 9. Print summary
    # ---------------------------------------

    print("\nData coverage:")
    print(counts)

    print("\nFinal backtesting results:")

    display_columns = [
        "Model",
        "Confidence_Level",
        "Observations",
        "Exceptions",
        "p_UC",
        "p_IND",
        "p_CC",
        "ES_Moment_CI_Lower",
        "ES_Moment_CI_Upper"
    ]

    print(
        results[display_columns].to_string(
            index=False
        )
    )

    print("\nBacktesting completed.")
    print("Results saved in:", output)


if __name__ == "__main__":
    main()
