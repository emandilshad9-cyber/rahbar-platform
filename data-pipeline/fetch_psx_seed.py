import logging
import time

import psxdata

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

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
        logger.info(
            "OK %s: %d rows | %s to %s | anomalies: %d",
            sym,
            len(df),
            df["date"].min(),
            df["date"].max(),
            anomalies,
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("FAIL %s: %s", sym, e)
    time.sleep(1.5)
