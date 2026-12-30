import time

import psxdata

tickers = [
    "AIRLINK",
    "ATRL",
    "CNERGY",
    "DGKC",
    "EFERT",
    "HUBC",
    "LUCK",
    "MEBL",
    "MLCF",
    "OGDC",
    "PAEL",
    "PSO",
    "SAZEW",
    "SEARL",
    "SNGP",
    "SYS",
]

for sym in tickers:
    try:
        df = psxdata.stocks(sym, start="2023-01-01", end="2026-12-30")
        df = df.sort_values("date").reset_index(drop=True)
        df.to_csv(f"data-pipeline/raw/psx/stocks/{sym}_daily.csv", index=False)
        anomalies = int(df["is_anomaly"].sum()) if "is_anomaly" in df else 0
        print(
            f"OK {sym}: {len(df)} rows | {df['date'].min()} to {df['date'].max()} | anomalies: {anomalies}"
        )
    except Exception as e:  # noqa: BLE001
        print(f"FAIL {sym}: {e}")
    time.sleep(1.5)
