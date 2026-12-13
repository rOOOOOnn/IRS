# Student-t forecast validation

Current main pricing and loss conventions. Fixed exploratory degrees of freedom: 5.

All five variants share 830 successful and 47 failed dates. The comparison has 8,770 rows. The canonical forecasts and backtest statistics agree with the baseline within numerical tolerance.

| Model | Mean 99% VaR (USD) | Mean 99% ES (USD) |
|---|---:|---:|
| EWMA | 40,740.47 | 46,687.15 |
| EWMA_T | 45,643.51 | 60,495.61 |
| HS | 62,163.61 | 78,239.76 |
| PCA_MC | 50,726.19 | 58,157.06 |
| PCA_MC_T | 56,841.15 | 75,301.54 |

The Student-t variants are exploratory; the canonical backtest still covers HS, EWMA and PCA_MC.
