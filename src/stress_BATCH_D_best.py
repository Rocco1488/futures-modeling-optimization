import pandas as pd
import numpy as np

FILE = "BATCH_D_FLOW_PROXY_best_trades.csv"
POINT_VALUE = 50.0
TICK_SIZE = 0.25
COMMISSION_RT = 5.0

df = pd.read_csv(FILE)
df["datetime"] = pd.to_datetime(df["datetime"])
df["year"] = df["datetime"].dt.year
df["month"] = df["datetime"].dt.to_period("M").astype(str)

def max_dd(r):
    eq = r.cumsum()
    return float((eq - eq.cummax()).min())

def stats(name, r):
    r = pd.Series(r).astype(float)
    wins = int((r > 0).sum())
    losses = int((r < 0).sum())
    total = float(r.sum())
    avg = float(r.mean())
    pf = float(r[r > 0].sum() / abs(r[r < 0].sum())) if abs(r[r < 0].sum()) > 0 else 999.0
    dd = max_dd(r)

    print("")
    print(name)
    print("trades", len(r))
    print("wins", wins)
    print("losses", losses)
    print("total_R", round(total, 2))
    print("avg_R", round(avg, 3))
    print("PF", round(pf, 2))
    print("maxDD", round(dd, 2))

def apply_costs(df, slip_ticks_side, commission_rt):
    r = df["R"].astype(float).copy()
    risk_points = (df["entry"] - df["stop"]).abs()
    slip_points = slip_ticks_side * TICK_SIZE * 2.0
    comm_points = commission_rt / POINT_VALUE
    cost_R = (slip_points + comm_points) / risk_points
    return r - cost_R

raw = df["R"].astype(float)
cost1 = apply_costs(df, 1, COMMISSION_RT)
cost3 = apply_costs(df, 3, COMMISSION_RT)

haircut = cost1.copy()
haircut[haircut > 0] = haircut[haircut > 0] * 0.5

print("BATCH D BEST VALIDATION")
print("Symbol:", df["symbol"].iloc[0])
print("Setup:", df["family"].iloc[0])

stats("RAW", raw)
stats("COST_1_TICK_SIDE_PLUS_5USD", cost1)
stats("HARSH_3_TICKS_SIDE_PLUS_5USD", cost3)
stats("HAIRCUT_50_PERCENT_WINNERS_AFTER_COST", haircut)

print("")
print("YEARLY")
for y, g in df.groupby("year"):
    stats("YEAR_" + str(y), g["R"])

print("")
print("MONTHLY")
m = df.groupby("month")["R"].agg(["count","sum","mean"]).reset_index()
m.columns = ["month","trades","total_R","avg_R"]
print(m.round(3).to_string(index=False))

print("")
print("LOSSES")
print(df[df["R"] < 0][["datetime","symbol","family","side","entry","stop","target","R","exit_reason","volume_spike","range_atr","lower_wick_ratio","close_position","from_open_atr"]].to_string(index=False))

np.random.seed(42)
sims = []
dds = []
vals = cost1.values

for _ in range(20000):
    sample = pd.Series(np.random.choice(vals, size=len(vals), replace=True))
    sims.append(sample.sum())
    dds.append(max_dd(sample))

sims = np.array(sims)
dds = np.array(dds)

print("")
print("MONTE_CARLO_COST_1_TICK")
print("p01_total_R", round(np.percentile(sims, 1), 2))
print("p05_total_R", round(np.percentile(sims, 5), 2))
print("median_total_R", round(np.percentile(sims, 50), 2))
print("prob_total_below_0", round(float((sims < 0).mean()), 4))
print("p05_maxDD", round(np.percentile(dds, 5), 2))
print("worst_maxDD", round(dds.min(), 2))
