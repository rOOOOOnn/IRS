# IRS Out-of-Sample Backtesting & Model Comparison

All results use the fixed common test sample.

Candidate dates: **877**, common valid dates: **830**, excluded dates: **47**.

## VaR Coverage and ES Calibration

### 95% Confidence Level

| Model | N | Exceptions | Rate | Kupiec p | IND p | CC p | Mean VaR | Mean ES | Pinball |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EWMA | 830 | 36 | 4.34% | 0.3706 | 0.6970 | 0.7259 | 28,769.4348 | 36,109.6708 | 1,963.5175 |
| HS | 830 | 22 | 2.65% | 0.0007 | 0.2894 | 0.0032 | 35,100.2760 | 51,708.3315 | 2,077.0577 |
| PCA_MC | 830 | 17 | 2.05% | 0.0000 | 0.4214 | 0.0001 | 35,836.9121 | 44,975.6596 | 2,093.0991 |

Expected exceedance rate: 5%.

### 99% Confidence Level

| Model | N | Exceptions | Rate | Kupiec p | IND p | CC p | Mean VaR | Mean ES | Pinball |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EWMA | 830 | 12 | 1.45% | 0.2262 | 0.5641 | 0.3617 | 40,740.4689 | 46,687.1493 | 631.6147 |
| HS | 830 | 5 | 0.60% | 0.2139 | 0.8231 | 0.4968 | 62,163.6114 | 78,239.7557 | 674.9808 |
| PCA_MC | 830 | 6 | 0.72% | 0.3986 | 0.7640 | 0.7159 | 50,726.1864 | 58,157.0602 | 614.7040 |

Expected exceedance rate: 1%.

## ES Calibration Moment 95% CI

The primary interval is asymmetric and pivotal. Its equal-tailed p-value tests whether the mean moment is zero. The symmetric interval and absolute-tail p-value use the same centered draws and show sensitivity to the inference method.

| Model | Level | Moment mean | Pivotal CI | Equal-tailed p | Zero in pivotal CI | Symmetric CI | Absolute-tail p | Zero in symmetric CI |
|---|---:|---:|---|---:|:---:|---|---:|:---:|
| EWMA | 95% | 2,628.7337 | [-2,927.3164, 7,098.2696] | 0.308209 | Yes | [-2,249.0391, 7,506.5066] | 0.294853 | Yes |
| EWMA | 99% | 15,942.3736 | [-1,593.4420, 29,103.5107] | 0.0721069 | Yes | [759.6163, 31,125.1309] | 0.0409795 | No |
| HS | 95% | -10,699.1238 | [-14,861.6567, -7,050.3390] | 0.0009995 | No | [-14,660.4296, -6,737.8181] | 0.00049975 | No |
| HS | 99% | -11,273.6245 | [-18,391.1396, -6,599.7778] | 0.0009995 | No | [-16,936.6283, -5,610.6206] | 0.003998 | No |
| PCA_MC | 95% | -3,645.6241 | [-7,500.0370, -319.0051] | 0.0239407 | No | [-7,276.6050, -14.6433] | 0.0489755 | No |
| PCA_MC | 99% | 2,781.3977 | [-7,203.2916, 10,504.1685] | 0.519724 | Yes | [-5,892.6727, 11,455.4681] | 0.541229 | Yes |

## Excluded-Date Diagnostics

A date is excluded from the common sample if any forecast fails. Each excluded date and all of its forecast rows share one category. Model diagnostic reasons are checked against P&L alignment flags.
Failed model diagnostics linked to exclusions: **141** (unique date/model pairs).

| Failure Category | Unique Excluded Dates | Excluded Forecast Rows |
|---|---:|---:|
| NON_BUSINESS_FORECAST_OR_CUTOFF_DATE | 30 | 180 |
| REALIZED_PNL_INTERVAL_MISMATCH | 16 | 96 |
| MISSING_EXACT_CUTOFF_SOFR_INDEX | 1 | 6 |
| OTHER_UNCLASSIFIED | 0 | 0 |
| TOTAL | 47 | 282 |

## Statistical Interpretation and Limitations

- A p-value >= 0.05 means failure to reject, not proof that the model is correct.
- Independence and joint coverage use consecutive transitions only. Standalone Kupiec uses all valid dates.
- Sparse exceedances can weaken chi-square approximations.
- The ES calibration moment is `max(Loss - VaR, 0) / (1 - alpha) - (ES - VaR)`. Its expected value is zero under correct joint VaR and ES calibration.
- Mean ES averages the ES forecasts in USD. The 95% bootstrap interval estimates the mean of the ES calibration moment. These describe different quantities.
- The gap-aware circular block bootstrap provides an exploratory unconditional ES calibration diagnostic. It cannot establish conditional ES calibration.
- Bootstrap inference assumes sufficiently stationary and weakly dependent residuals.
- Bootstrap results may depend on block length.
- The ES Ratio is descriptive, not a standalone formal statistical test.
- Pinball Score measures VaR quantile accuracy.
- All model comparisons use the same dates.
- No model parameters were recalibrated.

## Figures

Rolling Loss vs VaR figures are saved under `outputs/backtesting/figures/`.
