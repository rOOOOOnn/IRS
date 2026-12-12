# Student t extension validation

Base commit: 3451a4f. Fixed exploratory degrees of freedom: 5.
Ruff passed; 38 tests passed.
Full sample: 877 candidate target dates; 830 successful and 47 failed per variant.
Original seven-column forecast table has exact numerical equality with the base commit.
Comparison output: 8770 rows, five variants and two confidence levels.
Each t scenario uses a shared chi-square multiplier with unit covariance normalization.
No existing pricing engine or holding-period loss definition was changed.
The fixed df is exploratory, not optimized on the Test sample; backtesting remains separate.

Mean 99% forecasts (USD):
EWMA: VaR 41067.66, ES 47065.16.
EWMA_T: VaR 46013.92, ES 60992.98.
PCA_MC: VaR 51133.72, ES 58626.79.
PCA_MC_T: VaR 57300.72, ES 75915.53.
