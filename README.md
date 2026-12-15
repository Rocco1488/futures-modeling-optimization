# Futures Modeling and Parameter Optimization

A quantitative research project investigating rule-based price and volume patterns in equity index futures using five-minute OHLCV data exported from NinjaTrader 8.

## Research methodology

- Feature engineering: rolling 14-bar average true range (ATR), 20-bar relative volume, session VWAP, VWAP deviation scaled by rolling standard deviation, exponential moving averages, opening ranges, previous-session extremes and normalized candle geometry.
- Parameter optimization: Cartesian grid search across ten parameters and ten long/short rule families, including opening-range sweeps, VWAP rejection/reclaim, climax fades and initiative pullbacks. The scanner supports ES, NQ, YM and RTY.
- Backtesting: entry at signal-bar close; ATR-buffered stops, fixed reward-to-risk targets and time-based exits. Stop is assumed to execute first when both stop and target fall within the same subsequent bar.
- Candidate assessment: realized R-multiples, profit factor, average R, maximum drawdown, trade count and monthly coverage. A composite score and eligibility thresholds determine the best candidate.
- Risk assessment: commission and slippage stress tests, winner haircut, monthly/yearly summaries and 20,000 seeded IID bootstrap resamples of cost-adjusted trade returns.

## Repository

```text
src/scan_BATCH_D_flow_proxy.py   Original multi-contract parameter scanner
src/stress_BATCH_D_best.py       Original ES cost and bootstrap stress script
results/research_summary.md      Historical report excerpts and limitations
data/README.md                  Input specification
ninjatrader/README.md            Export integration status
tests/test_recovered_source.py   Added synthetic checks of recovered functions
```

The two research scripts are preserved as recovered, without changing their computational behavior. The README, research summary, and tests were added for portfolio packaging.

## Reproduce

Use Python 3.10+ and an environment with NumPy and pandas:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Supply properly licensed five-minute NinjaTrader OHLCV exports in `data/` (see the data specification), then from the repository root:

```bash
cd data
python ../src/scan_BATCH_D_flow_proxy.py
python ../src/stress_BATCH_D_best.py
```

The scanner skips missing symbol files and writes three CSVs in the working directory. The stress script requires the generated best-trades CSV and **uses ES-specific tick size and point value**; do not use it for a non-ES winner without adapting and validating the contract assumptions. The full grid may take considerable compute time.

## Research results

See [historical results](results/research_summary.md). The August AMT V2 diagnostic and September Batch D scanner are separate experiments. Results are exploratory historical backtests, not live trading performance or independently validated predictive accuracy.

## Limitations and validation requirements

- Original historical data, the complete AMT V2 source, and NinjaScript implementation are not included in this recovered snapshot. Consequently the historical results cannot be reproduced from this repository alone.
- Batch D selects candidates on the scanned data; independent walk-forward validation is not implemented in the recovered scanner. Grid search introduces multiple-testing and selection bias.
- Close-price entry and OHLC bar execution are approximations; latency, gaps, tick rounding and intrabar path are not modeled fully. Audit executable next-bar entries, session boundaries, time zone and contract roll handling before interpreting results.
- The bootstrap assumes exchangeable trade returns and does not preserve serial dependence. Its results are not evidence of future profitability.
- The original drawdown function does not include a zero-equity starting point and the no-loss profit-factor convention is a sentinel value of 999. These are retained for historical reproducibility, not endorsed as production metrics.
- VWAP is an OHLCV typical-price approximation, not tick-level order flow; its scaled deviation is not a conventional mean-centered rolling z-score.

Research and educational use only. No live execution or performance guarantee.
