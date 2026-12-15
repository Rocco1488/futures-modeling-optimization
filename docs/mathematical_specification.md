# Mathematical specification

This document describes the recovered Batch D implementation. It distinguishes implemented formulas from proposed research extensions.

## 1. Observations and information set

Let \(X_t=(O_t,H_t,L_t,C_t,V_t)\) denote a five-minute OHLCV bar. The scanner sorts observations chronologically and retains timestamp labels between 09:35 and 16:00, inclusive. Let \(d(t)\) be the calendar date in the export's timestamp convention. The model is evaluated on a sequence of completed bars; it is not an order-book reconstruction.

Features based on completed bars are available at bar close. Executing at that same closing price is a backtest assumption, not guaranteed execution. Opening-range extrema are computed using all bars through 10:00; the signal eligibility rule starts at 10:00. Confirm that the export labels completed rather than opening bars.

## 2. Feature transformations

### Volatility scale

$$TR_t=\max(H_t-L_t,|H_t-C_{t-1}|,|L_t-C_{t-1}|)$$

$$ATR_t=\frac{1}{14}\sum_{j=0}^{13}TR_{t-j}$$

This is a simple rolling average, not Wilder smoothing. The rolling window is not reset at session boundaries. ATR is a range-based price scale, not a variance estimator.

### Relative volume

$$Q_t=\frac{V_t}{\frac{1}{20}\sum_{j=0}^{19} V_{t-j}}$$

The current bar contributes to the denominator. A value of 1.5 means current volume is 1.5 times its rolling mean; it does not establish buy/sell aggressor imbalance.

### Session VWAP proxy

$$P_t=(H_t+L_t+C_t)/3$$

$$W_t=\frac{\sum_{i\leq t,\ d(i)=d(t)}P_i V_i}{\sum_{i\leq t,\ d(i)=d(t)}V_i}$$

$$D_t=\frac{|C_t-W_t|}{ATR_t},\qquad Z_t=\frac{C_t-W_t}{s_{50}(C-W)_t}$$

Here \(s_{50}\) is the rolling sample standard deviation of the VWAP deviation. The numerator is not mean-centered, so \(Z_t\) is a scaled deviation, not a standard statistical z-score. It is recorded in trade output, but is not used as a direct filter by these ten rule families.

### Candle geometry

With \(G_t=H_t-L_t\):

$$b_t=\frac{|C_t-O_t|}{G_t},\quad u_t=\frac{H_t-\max(O_t,C_t)}{G_t},\quad l_t=\frac{\min(O_t,C_t)-L_t}{G_t}$$

$$p_t=\frac{C_t-L_t}{G_t},\qquad g_t=\frac{G_t}{ATR_t}$$

For valid nonzero-range bars, \(b_t+u_t+l_t=1\). The close-position statistic lies between zero and one. Zero-range denominators are replaced by NaN.

### Session-relative displacement and smoothing

$$e_t=\frac{C_t-O_{d(t)}}{ATR_t}$$

The model also computes distances to running session highs and lows, previous-session extremes, and lagged 20-bar extrema. The 9- and 20-period EMAs reset per date:

$$EMA_t^{(n)}=\alpha C_t+(1-\alpha)EMA_{t-1}^{(n)},\qquad\alpha=\frac{2}{n+1}$$

## 3. Predicate-based models

A model is a deterministic Boolean mapping from features and parameters to eligibility. For example, the long climax-fade predicate uses:

$$e_t\leq-\theta_e,\quad Q_t\geq\theta_v,\quad g_t\geq\theta_g,\quad l_t\geq\theta_w,\quad p_t\geq0.65$$

It combines downward extension, elevated relative volume, normalized range, lower-wick proportion and closing location. The short variant mirrors these inequalities. These predicates describe observable bar geometry; they do not establish a causal explanation or measure actual order flow.

The scanner retains the first valid signal per date for each independent symbol/family/parameter configuration. Different configurations can contain overlapping trades, so the full scan is not a portfolio simulation.

## 4. Barrier execution and risk units

For a long trade the entry is \(E=C_t\), stop \(S=L_t-bATR_t\), initial risk \(q=E-S>0\), and target \(T=E+\rho q\). For a short trade \(S=H_t+bATR_t\), \(q=S-E\), \(T=E-\rho q\).

For direction \(a=1\) (long) or \(a=-1\) (short):

$$R_i=\frac{a(P_{\mathrm{exit}}-E)}{q}$$

The simulation checks subsequent bars through the holding horizon. If both barriers are touched in the same bar, it assigns the stop. If neither barrier is touched, it exits at the last bar's close. No intrabar path, gap-fill logic or tick rounding is modeled.

## 5. Empirical objective

Let \(n\) be the number of trades, \(m\) the number of distinct calendar months, \(A=\sum R_i\), \(\bar R=A/n\), and \(PF=\sum\max(R_i,0)/\sum\max(-R_i,0)\).

The recovered objective is:

$$J=A+0.8\min(PF,10)+8\bar R-0.5|DD|+0.03\min(n,60)+0.2\min(m,12)$$

where \(DD=\min_k(E_k-\max_{j\leq k}E_j)\) and \(E_k=\sum_{i=1}^{k}R_i\).

The original code excludes initial zero equity from the running peak and uses 999 as a no-loss PF sentinel. The objective weights are heuristic, not fitted likelihood parameters. The winner must satisfy \(n\geq16,\ m\geq5,\ PF\geq1.8,\ \bar R\geq0.18,\ A\geq5,\ DD\geq-4\).

## 6. Friction and resampling

For tick size \(\delta\), contract multiplier \(M\), slippage \(s\) ticks per side and round-trip commission \(c\):

$$R_i^{net}=R_i-\frac{2s\delta+c/M}{q_i}$$

The recovered ES script uses \(\delta=0.25\), \(M=50\), \(c=5\), and compares \(s=1\) against \(s=3\). A separate stress transformation halves positive one-tick-cost returns, leaving negative returns unchanged.

For each of 20,000 repetitions, draw \(n\) observations with replacement from the empirical one-tick-cost return vector, then compute total R and path drawdown. Report the 1st, 5th and 50th percentiles of total R, fraction of negative totals, and the lower-tail and worst simulated drawdowns. Seed: 42.

This is an IID nonparametric bootstrap conditional on a selected candidate, not a stochastic process fitted to futures prices. It does not account for selection uncertainty, serial dependence or unseen regimes.

## 7. Proposed validation protocol (not implemented in the recovered scanner)

1. Establish a chronological development/validation/test partition before running the search.
2. Select parameters using development data only; use a purge around split boundaries of at least the maximum trade horizon.
3. Evaluate stability over adjacent parameter settings rather than relying on an isolated optimum.
4. Freeze the rule and evaluate once on untouched test data; report all candidate-selection decisions.
5. Compare same-close and next-open execution, gap-aware fills, tick-rounded barriers and contract-specific costs.
6. Estimate uncertainty with dependence-aware resampling or session-level blocks, and account for repeated testing across families and symbols.
7. Report trade counts, zero-trade cases, market regimes, time coverage and data-quality diagnostics.

These items are a research roadmap, not historical achievements.
