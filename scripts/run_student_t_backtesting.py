"""Compare Student-t and Gaussian forecasts on the canonical backtest dates."""

import pandas as pd
from run_backtesting import summarize_sample, validate_risk_manifest

from irs_project.backtesting import backtest
from irs_project.backtesting.reporting import common_dates, validate_and_scope
from irs_project.data.load_market_data import load_yaml

PAIRS = {"EWMA": "EWMA_T", "PCA_MC": "PCA_MC_T"}


def main():
    root = backtest.ROOT
    validate_risk_manifest(root)
    config = load_yaml(root / "config/project.yaml")
    levels = load_yaml(root / "config/risk.yaml")["risk"]["confidence_levels"]
    risk = root / "outputs/risk"
    pnl, forecasts, alignment = backtest.read_inputs()
    canonical = backtest.prepare_data(pnl, forecasts, alignment, levels)
    diagnostics = pd.read_csv(risk / "risk_forecast_diagnostics.csv")
    shared = common_dates(validate_and_scope(canonical, alignment, diagnostics, config), levels)

    student = pd.read_csv(risk / "risk_model_outputs_distribution_comparison.csv",
                          parse_dates=["Date", "Forecast_As_Of"])
    student = student.loc[student.Model.isin(PAIRS.values())]
    diagnostics = pd.read_csv(risk / "risk_distribution_diagnostics.csv")
    data = backtest.prepare_data(pnl, student, alignment, levels, models=PAIRS.values())
    data = validate_and_scope(data, alignment, diagnostics, config)

    gaussian = shared.loc[shared.Model.isin(PAIRS)]
    keys = ["Date", "Model", "Confidence_Level"]
    expected = gaussian.assign(Model=gaussian.Model.map(PAIRS)).set_index(keys).sort_index()
    paired = data.loc[data.Date.isin(shared.Date)].set_index(keys).sort_index()
    if expected.empty or not paired.index.equals(expected.index) or not paired.Valid.all():
        raise ValueError("Student-t forecasts must cover every valid canonical date and level")
    pd.testing.assert_frame_equal(
        paired[["Loss", "Forecast_As_Of"]], expected[["Loss", "Forecast_As_Of"]]
    )

    results = summarize_sample(pd.concat([gaussian, paired.reset_index()]), "COMMON")
    output = root / "outputs/backtesting"
    results.to_csv(output / "student_t_backtest_results.csv", index=False)
    lines = [
        "# Student-t vs Gaussian backtest",
        "",
        f"Both pairs use the same {shared.Date.nunique()} canonical test dates.",
        "Coverage and ES use the same diagnostics as the canonical backtest.",
        "",
        "| Model | Level | Exceptions | Rate | Kupiec p | Independence p | Coverage p | "
        "VaR pinball | ES moment mean | ES pivotal 95% CI | ES p |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for r in results.itertuples():
        lines.append(
            f"| {r.Model} | {r.Confidence_Level:.0%} | {r.Exceptions} | {r.Exception_Rate:.2%} "
            f"| {r.p_UC:.5g} | {r.p_IND:.5g} | {r.p_CC:.5g} | {r.VaR_Pinball_Score:,.2f} "
            f"| {r.ES_Moment_Mean:,.2f} | [{r.ES_Moment_CI_Lower:,.2f}, "
            f"{r.ES_Moment_CI_Upper:,.2f}] | {r.ES_Bootstrap_p:.5g} |"
        )
    lines += [
        "",
        "Lower VaR pinball scores indicate better quantile accuracy on this sample. "
        "The ES moment is an exploratory unconditional diagnostic of joint VaR and ES calibration. "
        "The reported tests assess each model individually. Differences in scores and test "
        "decisions are descriptive comparisons on this sample.",
        "",
    ]
    (output / "student_t_backtest.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
