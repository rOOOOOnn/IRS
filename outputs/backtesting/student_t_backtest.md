# Student-t vs Gaussian backtest

Both pairs use the same 830 canonical test dates.
Coverage and ES use the same diagnostics as the canonical backtest.

| Model | Level | Exceptions | Rate | Kupiec p | Independence p | Coverage p | VaR pinball | ES moment mean | ES pivotal 95% CI | ES p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| EWMA | 95% | 36 | 4.34% | 0.37058 | 0.69705 | 0.72594 | 1,963.52 | 2,628.73 | [-2,927.32, 7,098.27] | 0.30821 |
| EWMA | 99% | 12 | 1.45% | 0.22625 | 0.56406 | 0.36169 | 631.61 | 15,942.37 | [-1,593.44, 29,103.51] | 0.072107 |
| EWMA_T | 95% | 43 | 5.18% | 0.81223 | 0.89078 | 0.8992 | 1,959.60 | -552.65 | [-6,347.20, 4,247.77] | 0.83094 |
| EWMA_T | 99% | 11 | 1.33% | 0.36962 | 0.59873 | 0.53346 | 620.08 | 980.16 | [-13,694.05, 11,864.19] | 0.83796 |
| PCA_MC | 95% | 17 | 2.05% | 1.055e-05 | 0.42139 | 9.4127e-05 | 2,093.10 | -3,645.62 | [-7,500.04, -319.01] | 0.023941 |
| PCA_MC | 99% | 6 | 0.72% | 0.39862 | 0.76403 | 0.7159 | 614.70 | 2,781.40 | [-7,203.29, 10,504.17] | 0.51972 |
| PCA_MC_T | 95% | 22 | 2.65% | 0.00067615 | 0.28936 | 0.0032217 | 2,043.40 | -8,484.15 | [-12,661.68, -4,794.36] | 0.0009995 |
| PCA_MC_T | 99% | 6 | 0.72% | 0.39862 | 0.76403 | 0.7159 | 630.32 | -12,801.57 | [-19,747.45, -7,657.56] | 0.0009995 |

Lower VaR pinball scores indicate better quantile accuracy on this sample. The ES moment is an exploratory unconditional diagnostic of joint VaR and ES calibration. The reported tests assess each model individually. Differences in scores and test decisions are descriptive comparisons on this sample.
