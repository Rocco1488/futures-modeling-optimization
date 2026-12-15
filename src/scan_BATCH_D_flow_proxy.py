import itertools
import os
import pandas as pd
import numpy as np

SYMBOL_FILES = [
    ("ES", "ES_NT8_5m_export_CURRENT.csv"),
    ("NQ", "NQ_NT8_5m_export_CURRENT.csv"),
    ("YM", "YM_NT8_5m_export_CURRENT.csv"),
    ("RTY", "RTY_NT8_5m_export_CURRENT.csv")
]

OUT_ALL = "BATCH_D_FLOW_PROXY_scan_all.csv"
OUT_TOP = "BATCH_D_FLOW_PROXY_top50.csv"
OUT_BEST = "BATCH_D_FLOW_PROXY_best_trades.csv"

RTH_START = 935
RTH_END = 1600
OR_START = 935
OR_END = 1000

def load_data(path, symbol):
    df = pd.read_csv(path)
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    df = df[["datetime", "open", "high", "low", "close", "volume"]].dropna()
    df = df.sort_values("datetime").reset_index(drop=True)
    df["symbol"] = symbol
    df["date"] = df["datetime"].dt.date
    df["hhmm"] = df["datetime"].dt.hour * 100 + df["datetime"].dt.minute
    df = df[(df["hhmm"] >= RTH_START) & (df["hhmm"] <= RTH_END)].reset_index(drop=True)
    return df

def add_features(df):
    df = df.copy()

    pc = df["close"].shift(1)
    tr1 = df["high"] - df["low"]
    tr2 = (df["high"] - pc).abs()
    tr3 = (df["low"] - pc).abs()
    df["tr"] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df["atr"] = df["tr"].rolling(14).mean()

    df["vol_ma"] = df["volume"].rolling(20).mean()
    df["volume_spike"] = df["volume"] / df["vol_ma"]

    typical = (df["high"] + df["low"] + df["close"]) / 3.0
    df["pv"] = typical * df["volume"]
    df["cum_pv"] = df.groupby("date")["pv"].cumsum()
    df["cum_vol"] = df.groupby("date")["volume"].cumsum()
    df["vwap"] = df["cum_pv"] / df["cum_vol"]

    df["vwap_dist"] = df["close"] - df["vwap"]
    df["vwap_std"] = df["vwap_dist"].rolling(50).std()
    df["vwap_zscore"] = df["vwap_dist"] / df["vwap_std"]
    df["dist_vwap_atr"] = (df["close"] - df["vwap"]).abs() / df["atr"]

    rng = (df["high"] - df["low"]).replace(0, np.nan)
    body = (df["close"] - df["open"]).abs()
    upper = df["high"] - df[["open", "close"]].max(axis=1)
    lower = df[["open", "close"]].min(axis=1) - df["low"]

    df["range_atr"] = rng / df["atr"]
    df["body_atr"] = body / df["atr"]
    df["body_ratio"] = body / rng
    df["upper_wick_ratio"] = upper / rng
    df["lower_wick_ratio"] = lower / rng
    df["close_position"] = (df["close"] - df["low"]) / rng

    df["green"] = df["close"] > df["open"]
    df["red"] = df["close"] < df["open"]

    df["ema9"] = df.groupby("date")["close"].transform(lambda x: x.ewm(span=9, adjust=False).mean())
    df["ema20"] = df.groupby("date")["close"].transform(lambda x: x.ewm(span=20, adjust=False).mean())

    or_df = df[(df["hhmm"] >= OR_START) & (df["hhmm"] <= OR_END)].groupby("date").agg(
        or_high=("high", "max"),
        or_low=("low", "min")
    ).reset_index()

    df = df.merge(or_df, on="date", how="left")

    daily = df.groupby("date").agg(
        day_high=("high", "max"),
        day_low=("low", "min")
    ).reset_index()

    daily["prev_day_high"] = daily["day_high"].shift(1)
    daily["prev_day_low"] = daily["day_low"].shift(1)

    df = df.merge(daily[["date", "prev_day_high", "prev_day_low"]], on="date", how="left")

    df["session_open"] = df.groupby("date")["open"].transform("first")
    df["session_high_so_far"] = df.groupby("date")["high"].cummax()
    df["session_low_so_far"] = df.groupby("date")["low"].cummin()

    df["from_open_atr"] = (df["close"] - df["session_open"]) / df["atr"]
    df["from_high_atr"] = (df["session_high_so_far"] - df["close"]) / df["atr"]
    df["from_low_atr"] = (df["close"] - df["session_low_so_far"]) / df["atr"]

    df["prev_high_20"] = df.groupby("date")["high"].transform(lambda x: x.shift(1).rolling(20).max())
    df["prev_low_20"] = df.groupby("date")["low"].transform(lambda x: x.shift(1).rolling(20).min())

    return df

def max_dd(r):
    eq = r.cumsum()
    return float((eq - eq.cummax()).min())

def resolve_trade(df, i, side, rr, stop_buf, hold):
    entry = float(df.at[i, "close"])
    atr = float(df.at[i, "atr"])

    if not np.isfinite(atr) or atr <= 0:
        return None

    if side == "long":
        stop = float(df.at[i, "low"]) - stop_buf * atr
        risk = entry - stop
        target = entry + rr * risk
    else:
        stop = float(df.at[i, "high"]) + stop_buf * atr
        risk = stop - entry
        target = entry - rr * risk

    if risk <= 0:
        return None

    end_i = min(i + hold, len(df) - 1)
    exit_i = end_i
    exit_price = float(df.at[end_i, "close"])
    exit_reason = "timeout"

    if side == "long":
        result_r = (exit_price - entry) / risk
    else:
        result_r = (entry - exit_price) / risk

    for j in range(i + 1, end_i + 1):
        h = float(df.at[j, "high"])
        l = float(df.at[j, "low"])

        if side == "long":
            hit_sl = l <= stop
            hit_tp = h >= target
        else:
            hit_sl = h >= stop
            hit_tp = l <= target

        if hit_sl and hit_tp:
            result_r = -1.0
            exit_reason = "sl_same_bar"
            exit_i = j
            exit_price = stop
            break

        if hit_sl:
            result_r = -1.0
            exit_reason = "sl"
            exit_i = j
            exit_price = stop
            break

        if hit_tp:
            result_r = rr
            exit_reason = "tp"
            exit_i = j
            exit_price = target
            break

    return {
        "entry": entry,
        "stop": stop,
        "target": target,
        "risk_points": risk,
        "exit_i": exit_i,
        "exit_time": df.at[exit_i, "datetime"],
        "exit_price": exit_price,
        "R": result_r,
        "exit_reason": exit_reason
    }

def build_family(df, family, p):
    clean = (
        (df["hhmm"] >= 1000) &
        (df["hhmm"] <= p["trade_end"]) &
        df["atr"].notna() &
        df["vwap"].notna() &
        df["volume_spike"].notna()
    )

    side = "long"

    if family == "OR_LOW_SWEEP_ABSORB_LONG":
        side = "long"
        cond = (
            clean & df["or_low"].notna() &
            (df["low"] < df["or_low"]) &
            (df["close"] > df["or_low"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["lower_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] >= 0.65)
        )

    elif family == "OR_HIGH_SWEEP_ABSORB_SHORT":
        side = "short"
        cond = (
            clean & df["or_high"].notna() &
            (df["high"] > df["or_high"]) &
            (df["close"] < df["or_high"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["upper_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] <= 0.35)
        )

    elif family == "PREV_LOW_SWEEP_ABSORB_LONG":
        side = "long"
        cond = (
            clean & df["prev_day_low"].notna() &
            (df["low"] < df["prev_day_low"]) &
            (df["close"] > df["prev_day_low"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["lower_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] >= 0.65)
        )

    elif family == "PREV_HIGH_SWEEP_ABSORB_SHORT":
        side = "short"
        cond = (
            clean & df["prev_day_high"].notna() &
            (df["high"] > df["prev_day_high"]) &
            (df["close"] < df["prev_day_high"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["upper_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] <= 0.35)
        )

    elif family == "VWAP_ABSORB_RECLAIM_LONG":
        side = "long"
        cond = (
            clean &
            (df["low"] <= df["vwap"]) &
            (df["close"] > df["vwap"]) &
            (df["green"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["lower_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] >= 0.65) &
            (df["dist_vwap_atr"] <= p["max_dist_vwap"])
        )

    elif family == "VWAP_ABSORB_REJECT_SHORT":
        side = "short"
        cond = (
            clean &
            (df["high"] >= df["vwap"]) &
            (df["close"] < df["vwap"]) &
            (df["red"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["upper_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] <= 0.35) &
            (df["dist_vwap_atr"] <= p["max_dist_vwap"])
        )

    elif family == "CLIMAX_FADE_LONG":
        side = "long"
        cond = (
            clean &
            (df["from_open_atr"] <= -p["min_extension"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["range_atr"] >= p["min_range_atr"]) &
            (df["lower_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] >= 0.65)
        )

    elif family == "CLIMAX_FADE_SHORT":
        side = "short"
        cond = (
            clean &
            (df["from_open_atr"] >= p["min_extension"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["range_atr"] >= p["min_range_atr"]) &
            (df["upper_wick_ratio"] >= p["min_wick"]) &
            (df["close_position"] <= 0.35)
        )

    elif family == "INITIATIVE_PULLBACK_LONG":
        side = "long"
        cond = (
            clean &
            (df["from_open_atr"] >= p["min_extension"]) &
            (df["from_open_atr"] <= p["max_from_open"]) &
            (df["close"] > df["vwap"]) &
            (df["close"] > df["ema20"]) &
            (df["low"] <= df["ema9"]) &
            (df["close"] > df["ema9"]) &
            (df["green"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["close_position"] >= 0.65)
        )

    elif family == "INITIATIVE_PULLBACK_SHORT":
        side = "short"
        cond = (
            clean &
            (df["from_open_atr"] <= -p["min_extension"]) &
            (df["from_open_atr"] >= -p["max_from_open"]) &
            (df["close"] < df["vwap"]) &
            (df["close"] < df["ema20"]) &
            (df["high"] >= df["ema9"]) &
            (df["close"] < df["ema9"]) &
            (df["red"]) &
            (df["volume_spike"] >= p["min_vol"]) &
            (df["close_position"] <= 0.35)
        )

    else:
        return pd.DataFrame()

    rows = []
    used_dates = set()

    for i in list(df.index[cond]):
        d = df.at[i, "date"]

        if d in used_dates:
            continue

        res = resolve_trade(df, i, side, p["rr"], p["stop_buf"], p["hold"])

        if res is None:
            continue

        row = {
            "symbol": df.at[i, "symbol"],
            "family": family,
            "side": side,
            "datetime": df.at[i, "datetime"],
            "date": d,
            "entry_i": i,
            "atr": df.at[i, "atr"],
            "vwap": df.at[i, "vwap"],
            "volume_spike": df.at[i, "volume_spike"],
            "vwap_zscore": df.at[i, "vwap_zscore"],
            "dist_vwap_atr": df.at[i, "dist_vwap_atr"],
            "range_atr": df.at[i, "range_atr"],
            "upper_wick_ratio": df.at[i, "upper_wick_ratio"],
            "lower_wick_ratio": df.at[i, "lower_wick_ratio"],
            "body_ratio": df.at[i, "body_ratio"],
            "close_position": df.at[i, "close_position"],
            "from_open_atr": df.at[i, "from_open_atr"],
            "from_high_atr": df.at[i, "from_high_atr"],
            "from_low_atr": df.at[i, "from_low_atr"],
            "or_high": df.at[i, "or_high"],
            "or_low": df.at[i, "or_low"],
            "prev_day_high": df.at[i, "prev_day_high"],
            "prev_day_low": df.at[i, "prev_day_low"]
        }

        row.update(res)

        for k, v in p.items():
            row[k] = v

        rows.append(row)
        used_dates.add(d)

    return pd.DataFrame(rows)

def summarize(tr):
    if len(tr) == 0:
        return None

    r = tr["R"].astype(float)
    wins = int((r > 0).sum())
    losses = int((r < 0).sum())
    total = float(r.sum())
    avg = float(r.mean())
    pf = float(r[r > 0].sum() / abs(r[r < 0].sum())) if abs(r[r < 0].sum()) > 0 else 999.0
    dd = max_dd(r)
    months = int(pd.to_datetime(tr["datetime"]).dt.to_period("M").nunique())

    return {
        "trades": len(r),
        "wins": wins,
        "losses": losses,
        "winrate": wins / len(r),
        "total_R": total,
        "avg_R": avg,
        "PF": pf,
        "maxDD": dd,
        "months": months
    }

families = [
    "OR_LOW_SWEEP_ABSORB_LONG",
    "OR_HIGH_SWEEP_ABSORB_SHORT",
    "PREV_LOW_SWEEP_ABSORB_LONG",
    "PREV_HIGH_SWEEP_ABSORB_SHORT",
    "VWAP_ABSORB_RECLAIM_LONG",
    "VWAP_ABSORB_REJECT_SHORT",
    "CLIMAX_FADE_LONG",
    "CLIMAX_FADE_SHORT",
    "INITIATIVE_PULLBACK_LONG",
    "INITIATIVE_PULLBACK_SHORT"
]

grid = list(itertools.product(
    [1.2, 1.5],
    [0.35, 0.50],
    [0.6, 0.8, 1.0],
    [0.15, 0.25],
    [4, 6, 8],
    [1130, 1200],
    [1.5, 2.5],
    [1.0, 2.0],
    [1.0, 1.5],
    [0.4, 0.7]
))

all_rows = []
best_trades = None
best_score = -999999.0

for symbol, path in SYMBOL_FILES:
    if not os.path.exists(path):
        print("Missing file:", path)
        continue

    print("")
    print("Loading", symbol, path)
    df = load_data(path, symbol)
    df = add_features(df)
    print("Rows", len(df))

    for family in families:
        for combo in grid:
            p = {
                "min_vol": combo[0],
                "min_wick": combo[1],
                "rr": combo[2],
                "stop_buf": combo[3],
                "hold": combo[4],
                "trade_end": combo[5],
                "max_from_open": combo[6],
                "max_dist_vwap": combo[7],
                "min_extension": combo[8],
                "min_range_atr": combo[9]
            }

            tr = build_family(df, family, p)
            sm = summarize(tr)

            if sm is None:
                continue

            pf_score = min(sm["PF"], 10.0)

            score = (
                sm["total_R"]
                + pf_score * 0.80
                + sm["avg_R"] * 8.0
                - abs(sm["maxDD"]) * 0.50
                + min(sm["trades"], 60) * 0.03
                + min(sm["months"], 12) * 0.20
            )

            row = {
                "symbol": symbol,
                "family": family,
                "score": score
            }

            row.update(p)
            row.update(sm)
            all_rows.append(row)

            pass_gate = (
                sm["trades"] >= 16 and
                sm["months"] >= 5 and
                sm["PF"] >= 1.8 and
                sm["avg_R"] >= 0.18 and
                sm["total_R"] >= 5.0 and
                sm["maxDD"] >= -4.0
            )

            if pass_gate and score > best_score:
                best_score = score
                best_trades = tr.copy()

        print("Done", symbol, family)

res = pd.DataFrame(all_rows)

if len(res) == 0:
    print("No results")
else:
    res = res.sort_values(["score", "total_R", "PF"], ascending=[False, False, False])
    res.to_csv(OUT_ALL, index=False)

    top = res[
        (res["trades"] >= 10) &
        (res["months"] >= 3) &
        (res["PF"] >= 1.3) &
        (res["total_R"] > 0)
    ].copy()

    top.head(50).to_csv(OUT_TOP, index=False)

    show_cols = [
        "symbol", "family", "score", "trades", "wins", "losses",
        "winrate", "total_R", "avg_R", "PF", "maxDD", "months",
        "min_vol", "min_wick", "rr", "stop_buf", "hold",
        "trade_end", "max_from_open", "max_dist_vwap",
        "min_extension", "min_range_atr"
    ]

    print("")
    print("TOP 50")
    print(top[show_cols].head(50).round(4).to_string(index=False))

    print("")
    print("PASSED GATE")
    passed = res[
        (res["trades"] >= 16) &
        (res["months"] >= 5) &
        (res["PF"] >= 1.8) &
        (res["avg_R"] >= 0.18) &
        (res["total_R"] >= 5.0) &
        (res["maxDD"] >= -4.0)
    ].copy()

    if len(passed) == 0:
        print("No candidates passed gate")
    else:
        print(passed[show_cols].head(40).round(4).to_string(index=False))

    if best_trades is not None:
        best_trades.to_csv(OUT_BEST, index=False)

        print("")
        print("BEST SAVED")
        print(OUT_BEST)
        print("symbol", best_trades["symbol"].iloc[0])
        print("family", best_trades["family"].iloc[0])
        print("trades", len(best_trades))
        print("total_R", round(best_trades["R"].sum(), 2))
        print("losses", int((best_trades["R"] < 0).sum()))
        print("months", pd.to_datetime(best_trades["datetime"]).dt.to_period("M").nunique())

        print("")
        print("BEST LOSSES")
        print(best_trades[best_trades["R"] < 0][["datetime","symbol","family","side","entry","stop","target","R","exit_reason","volume_spike","range_atr","upper_wick_ratio","lower_wick_ratio","close_position","from_open_atr"]].round(4).to_string(index=False))
    else:
        print("")
        print("No best trades saved")

    print("")
    print("Saved", OUT_ALL)
    print("Saved", OUT_TOP)
