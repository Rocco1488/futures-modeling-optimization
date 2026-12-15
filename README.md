# Futures Modeling and Parameter Optimization

**Quantitative research · Computational statistics · Numerical optimization · Equity index futures**

An empirical research project that models conditional price behavior in equity index futures through volatility-scaled feature engineering, deterministic mathematical predicates, exhaustive parameter search, event-based historical simulation and nonparametric risk analysis.

The project investigates whether observable combinations of price displacement, relative volume, candle geometry and session reference levels produce measurable differences in subsequent risk-normalized returns. It treats each trading rule as a parameterized statistical hypothesis rather than assuming that a technical indicator has predictive value.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![NumPy](https://img.shields.io/badge/NumPy-numerical%20computing-blue) ![pandas](https://img.shields.io/badge/pandas-time%20series-150458) ![Research](https://img.shields.io/badge/status-exploratory%20research-orange)

## Project at a glance

| Dimension | Implementation |
|---|---|
| Research universe | ES, NQ, YM, RTY equity index futures |
| Input | Five-minute OHLCV observations from NinjaTrader 8 |
| Feature space | ATR, relative volume, session VWAP, EMA, normalized candle geometry, session-relative displacement |
| Model class | Deterministic threshold-based long/short predicates |
| Search method | Exhaustive Cartesian parameter grid |
| Configurations | 2,304 per rule family; 92,160 nominal evaluations across four instruments and ten families |
| Execution model | Forward barrier evaluation with ATR-scaled stops and timeouts |
| Objective | Composite score combining total R, average R, capped profit factor, drawdown and sample coverage |
| Robustness diagnostics | Transaction-cost scenarios, winner haircut, yearly/monthly diagnostics, empirical bootstrap |
| Bootstrap | 20,000 resamples, fixed random seed |
| Status | Recovered research snapshot; historical outcomes are documented, not independently reproduced |

The nominal search size is derived from the recovered code. It is not a claim of 92,160 distinct strategies or successful historical evaluations: some parameters are inactive for particular families, some instrument files may be absent, and some configurations produce no trades.

## 1. Research problem

Financial time series exhibit changing volatility, heterogeneous liquidity, nonstationary return distributions and substantial measurement noise. Absolute price differences are not directly comparable across instruments or volatility regimes.

This research addresses three computational questions:

1. How can five-minute OHLCV observations be transformed into dimensionless or volatility-normalized variables suitable for rule evaluation?
2. How does an empirical return distribution change when the entry conditions, barrier distances and holding horizon are varied systematically?
3. How sensitive are selected configurations to execution costs and uncertainty in the observed trade-return distribution?

The research design deliberately uses transparent rules with explicit parameters. It does not use neural networks, calibrated stochastic differential equations, reinforcement learning or actual order-book data.

## 2. Computational architecture

The original research scripts implement two stages: a multi-instrument model scanner and an ES-specific stress-testing procedure.

~~~mermaid
flowchart TD
    A["NinjaTrader 8 / five-minute OHLCV exports"] --> B["Parse, sort and filter regular-session bars"]
    B --> C["Feature engineering: ATR, VWAP, EMA, candle geometry"]
    C --> D["Ten parameterized long/short rule families"]
    G["Cartesian parameter grid"] --> D
    D --> E["Forward stop / target / timeout simulation"]
    E --> F["R-multiple aggregation and candidate ranking"]
    F --> H["Eligibility thresholds and best candidate"]
    F --> I["Full scan and top-50 CSV"]
    H --> J["Best-trades CSV"]
    J --> K["ES cost stress and 20,000 bootstrap samples"]
    K --> L["Return and drawdown diagnostics"]
~~~

Feature computation is performed once per loaded instrument before the model search. Each rule family combines feature predicates, then simulates its qualifying observations. Candidate evaluation and risk stress are separate steps so that the original selection objective is distinguishable from subsequent diagnostics.

## 3. Market data and preprocessing

| Code | Underlying market |
|---|---|
| ES | E-mini S&P 500 |
| NQ | E-mini Nasdaq-100 |
| YM | E-mini Dow |
| RTY | E-mini Russell 2000 |

Required data schema:

| Field | Meaning |
|---|---|
| datetime | Bar timestamp in a consistent export convention |
| open | Opening price |
| high | Maximum price |
| low | Minimum price |
| close | Closing price |
| volume | Bar volume |

The loader standardizes column names, parses timestamps, drops missing required values, sorts observations and retains bars labeled 09:35–16:00. It derives the calendar date and integer time-of-day. Opening-range levels use the 09:35–10:00 window.

The recovered implementation does not enforce exchange-calendar completeness, timezone conversion, price consistency or continuous-contract roll adjustment. These require independent input audits. See [data specification](data/README.md).

## 4. Mathematical feature engineering

The feature layer converts raw price and volume observations into variables describing relative price movement, volume intensity and session structure.

### Volatility normalization

$$TR_t=\max(H_t-L_t,|H_t-C_{t-1}|,|L_t-C_{t-1}|)$$

$$ATR_t=\frac{1}{14}\sum_{j=0}^{13}TR_{t-j}$$

ATR provides a local price-range scale. The model uses a simple moving average rather than Wilder smoothing.

### Volume and VWAP

$$Q_t=\frac{V_t}{\frac{1}{20}\sum_{j=0}^{19}V_{t-j}}$$

Session VWAP is approximated from typical bar price \((H_t+L_t+C_t)/3\), weighted by volume. The model also records a VWAP deviation divided by its rolling 50-bar standard deviation. This is not a mean-centered z-score, and the ten recovered rule families do not directly threshold it.

### Price geometry and displacement

| Feature | Mathematical interpretation |
|---|---|
| Relative volume | Current volume divided by rolling volume mean |
| Range / ATR | Bar range relative to local volatility scale |
| Body ratio | Absolute open-to-close movement divided by bar range |
| Upper / lower wick ratio | Relative length of the bar's upper / lower excursion |
| Close position | Position of closing price within the high-low interval |
| From open / ATR | Signed distance from the session open normalized by ATR |
| Distance to VWAP / ATR | Absolute VWAP displacement normalized by ATR |
| EMA9 / EMA20 | Exponentially weighted session price averages |
| Previous session high / low | Lagged session reference levels |
| Opening range | Extremes of the predefined opening window |

The mathematical details, including the exact predicate, risk equations and scoring function, are developed in the [mathematical specification](docs/mathematical_specification.md).

## 5. Model families

The scanner evaluates five paired hypotheses. Each pair is implemented as separate long and short predicates.

| Family | Observable condition |
|---|---|
| Opening-range sweep | Price exceeds an opening-range boundary and closes back inside it, with volume and wick constraints |
| Previous-session sweep | Price exceeds a previous-session extreme and closes back across the reference level |
| VWAP reclaim / rejection | Bar touches session VWAP and closes on the qualifying side with directional body and volume filters |
| Climax fade | Large session-relative price extension, relative volume, range expansion and reversal-like bar geometry |
| Initiative pullback | Session displacement, EMA/VWAP alignment and a pullback through the fast EMA followed by recovery |

These are names of deterministic OHLCV proxy rules. Terms such as absorption and climax do not demonstrate actual aggressive order flow, liquidity absorption or trader intent.

For each independent configuration, the first valid observation per date is retained. This limits repeated daily signals within a candidate, but does not model interactions between multiple strategies or portfolio-level exposure.

## 6. Numerical parameter optimization

The search space is explicitly defined as a Cartesian product:

| Parameter | Candidate values | Function |
|---|---|---|
| min_vol | 1.2, 1.5 | Relative-volume threshold |
| min_wick | 0.35, 0.50 | Minimum wick proportion |
| rr | 0.6, 0.8, 1.0 | Target-to-initial-risk ratio |
| stop_buf | 0.15, 0.25 | ATR-scaled stop buffer |
| hold | 4, 6, 8 | Maximum number of subsequent bars |
| trade_end | 11:30, 12:00 | Latest eligible signal time |
| max_from_open | 1.5, 2.5 | Maximum opening displacement for pullback rules |
| max_dist_vwap | 1.0, 2.0 | Maximum normalized VWAP distance |
| min_extension | 1.0, 1.5 | Minimum session-relative extension |
| min_range_atr | 0.4, 0.7 | Minimum normalized range |

Eight binary dimensions and two ternary dimensions yield:

$$|\Theta|=2^8\times3^2=2,304$$

Across ten families and four instruments, the full loop can perform 92,160 nominal evaluations. Inactive dimensions create redundant configurations, so this is computational scope rather than effective hypothesis count.

The objective is a weighted combination of realized R-multiples and sample characteristics. Candidates must also satisfy explicit eligibility conditions:

| Criterion | Required value |
|---|---:|
| Trades | ≥16 |
| Distinct months | ≥5 |
| Profit factor | ≥1.8 |
| Mean R | ≥0.18 |
| Total R | ≥5.0 |
| Maximum drawdown (signed) | ≥−4.0 |

The ranking objective is heuristic and in-sample. A high score is not evidence of generalization. Correlated configurations, search multiplicity and small sample sizes must be considered when interpreting the result.

## 7. Historical execution model

The simulator uses the signal bar's close as entry. Initial risk is defined from the signal bar's extreme plus an ATR-scaled buffer. The profit target is a fixed multiple of that risk.

For a long trade:

$$S=L_t-b\,ATR_t,\qquad q=C_t-S,\qquad T=C_t+\rho q$$

For a short trade, the stop is above the signal bar's high and the target is below the entry.

The simulator evaluates subsequent bars until a barrier is reached or the holding period expires:

| Event | Modeled outcome |
|---|---|
| Stop touched | −1R |
| Target touched | +rr R |
| Stop and target touched in same bar | Stop prioritized |
| Neither barrier touched | Exit at final holding-period close |

All performance is measured in multiples of initial risk rather than a fixed dollar amount. The recovered simulation does not establish executable close-price fills and does not fully account for gaps, tick rounding or intrabar price ordering.

## 8. Statistical risk assessment

The second script evaluates how the selected ES candidate behaves under transaction-cost assumptions and empirical resampling.

### Cost model

$$R_i^{net}=R_i-\frac{2s\delta+c/M}{q_i}$$

where \(s\) is slippage in ticks per side, \(\delta\) is tick size, \(c\) is round-trip commission, \(M\) is the contract multiplier and \(q_i\) is initial risk in points.

The recovered script uses ES-specific assumptions and compares:

- Raw historical R-multiples.
- One tick of slippage per side plus $5 round-trip commission.
- Three ticks per side plus the same commission.
- A 50% reduction of positive returns after the one-tick cost adjustment.

These values are scenario assumptions, not verified brokerage rates or realized execution costs.

### Monte Carlo / empirical bootstrap

The script draws 20,000 samples with replacement from the one-tick-cost return vector. Each sample has the same length as the original trade sequence. It computes cumulative R and drawdown for each resample.

Reported diagnostics include the 1st, 5th and 50th percentiles of total R, the simulated fraction of negative total outcomes, and lower-tail and worst simulated drawdowns.

This is an IID bootstrap of historical trade returns, not a price-path simulation or a calibrated model of future market behavior. It does not eliminate selection bias.

## 9. Historical research results

Two different historical experiments are available from the original research logs. They are reported separately to avoid attributing one experiment's outcome to another implementation.

| Metric | AMT V2 diagnostic | Batch D scanner |
|---|---:|---:|
| Instrument of reported candidate | ES | ES |
| Rule | fade_value_area SHORT | CLIMAX_FADE_LONG |
| Observations in source report | 21,969 | Not stated for this run |
| Candidates reported | 34,344 | Not transcribed |
| Trades | 25 | 18 |
| Total R | 7.95 | 7.22 |
| Mean R | 0.318 | ≈0.401 |
| Negative trades | Not transcribed | 2 |
| Profit factor | 2.2619 | Not transcribed |
| Maximum drawdown | −3.35R | Not transcribed |

The Batch D mean is calculated from the rounded total R and trade count. The AMT V2 diagnostic reports a 60% win rate. The original logs support the historical reported values but not a full replication.

The small selected samples and extensive parameter search mean these figures should be interpreted as exploratory diagnostics rather than validated market alpha. See [research results and provenance](results/research_summary.md).

## 10. Repository structure

~~~text
futures-modeling-optimization/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   └── README.md
├── docs/
│   └── mathematical_specification.md
├── ninjatrader/
│   └── README.md
├── results/
│   └── research_summary.md
├── src/
│   ├── scan_BATCH_D_flow_proxy.py
│   └── stress_BATCH_D_best.py
└── tests/
    └── test_recovered_source.py
~~~

The two original Python scripts are preserved as recovered. Documentation and synthetic unit tests were added to make the research easier to inspect and review. The historical dataset, full AMT V2 source and original NinjaScript files are not part of this snapshot.

## 11. Reproducibility

### Environment

~~~bash
git clone https://github.com/Rocco1488/futures-modeling-optimization.git
cd futures-modeling-optimization
python -m venv .venv
~~~

Activate the environment (Linux/macOS: source .venv/bin/activate; Windows PowerShell: .venv\Scripts\Activate.ps1), then:

~~~bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
~~~

The synthetic tests cover conservative same-bar execution, R-unit cost conversion and summary statistics. They do not validate historical profitability.

### Execute the scanner

Provide licensed source files using the names specified in [data/README.md](data/README.md), then:

~~~bash
cd data
python ../src/scan_BATCH_D_flow_proxy.py
~~~

Expected outputs:

| Artifact | Contents |
|---|---|
| BATCH_D_FLOW_PROXY_scan_all.csv | Parameters, rule identifiers, scores and summary metrics for nonempty candidates |
| BATCH_D_FLOW_PROXY_top50.csv | Top-ranked candidates meeting the preliminary reporting filters |
| BATCH_D_FLOW_PROXY_best_trades.csv | Individual trade records for the highest-scoring candidate passing the stricter gate |

The last file is produced only if a candidate passes the eligibility gate. The full grid can take substantial compute time. Use a clean working directory to avoid accidentally consuming stale outputs.

### Run the cost and bootstrap diagnostics

Only run the recovered stress script on an ES best-trades file. It hardcodes ES contract economics.

~~~bash
python ../src/stress_BATCH_D_best.py
~~~

The script prints raw and adjusted statistics, yearly/monthly results and bootstrap diagnostics. The historical stress output is not included as verified evidence.

## 12. Limitations and next research steps

| Limitation | Proposed improvement (not yet implemented) |
|---|---|
| In-sample selection and repeated testing | Chronological nested validation, purged boundaries, untouched test set |
| Redundant parameter dimensions | Family-specific grids and parameter-neighborhood stability analysis |
| Same-close execution assumption | Next-open execution and gap-aware fills |
| OHLC barrier ambiguity | Tick-rounded barriers and finer execution data |
| Hardcoded ES costs | Instrument-specific economics and configurable slippage |
| IID bootstrap assumption | Session-block resampling and regime-conditioned stress tests |
| Drawdown baseline excludes initial zero | Correct initial-equity peak convention |
| No-loss PF represented by 999 | Explicit infinity/undefined handling in reports |
| Missing raw historical data and earlier source | Recover licensed exports and archive execution configurations |

The purpose of the repository is to present a transparent computational research workflow, not to claim production-ready trading infrastructure or independently verified profitability.

---

**Research stack:** Python · NumPy · pandas · NinjaTrader OHLCV exports · computational statistics · numerical grid search · empirical resampling.

**Scope:** Educational and quantitative research. No live execution, investment recommendation or guaranteed return.
