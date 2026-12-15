# Historical research record

These values are transcribed from original diagnostic logs. The underlying data and the full original execution environment are unavailable in this recovered snapshot; the figures were not rerun for publication.

## AMT V2 diagnostic (August 2026)

- Instrument: ES; five-minute export, 21,969 observations.
- Reported interval: 2025-05-27 10:55 to 2026-07-30 16:55 (source time zone not confirmed).
- Total candidates reported: 34,344; bootstrap analysis reported for the top 300.
- Top reported candidate: `fade_value_area`, SHORT, hour 12, reward/risk 1.0, holding period 8 bars, tolerance 0.1 ATR.
- 25 trades, 60% win rate, 7.95R total, 0.318R average, -3.35R maximum drawdown, profit factor 2.2619.
- Reported train/test average R: 0.1941 / 0.5812. The split and independence cannot be audited from the recovered material.

The AMT diagnostic is not the same code as the recovered Batch D scanner. Several top rows share identical performance despite different parameter values; results should not be treated as independent discoveries.

## Batch D flow proxy (September 2026)

The original scanner log reported the best eligible candidate as ES `CLIMAX_FADE_LONG`: 18 trades, +7.22R total, 2 negative trades, spanning 12 distinct months. This is an exploratory in-sample result before cost adjustments, not the AMT result above.

The recovered Batch D stress script evaluates one- and three-tick-per-side slippage with $5 round-trip commission, a 50% haircut to positive cost-adjusted returns, and 20,000 bootstrap resamples (seed 42). No verified historical stress-output CSV is included in this snapshot.
