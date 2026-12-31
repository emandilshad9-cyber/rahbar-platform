from __future__ import annotations

import csv
import hashlib
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PIPELINE = REPO_ROOT / "data-pipeline"
RAW_GOLD = DATA_PIPELINE / "raw" / "gold"
XAU_USD_PATH = RAW_GOLD / "XAU_USD_daily.csv"
USD_PKR_PATH = RAW_GOLD / "USD_PKR_daily.csv"
OUTPUT_CSV = DATA_PIPELINE / "gold_history_seed.csv"
OUTPUT_CHECKSUM = DATA_PIPELINE / "gold_history_seed.sha256"

TROY_OUNCE_GRAMS = Decimal("31.1034768")
QUANTIZE_4DP = Decimal("0.0001")


def parse_date(date_str: str) -> date:
    parts = date_str.strip().split("/")
    return date(int(parts[2]), int(parts[0]), int(parts[1]))


def parse_price(price_str: str) -> Decimal:
    cleaned = price_str.strip().replace(",", "")
    return Decimal(cleaned)


def load_raw_csv(path: Path) -> dict[date, Decimal]:
    data: dict[date, Decimal] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            d = parse_date(row["Date"])
            price = parse_price(row["Price"])
            if price <= 0:
                raise ValueError(f"Non-positive price {price} on {d} in {path.name}")
            if d in data:
                raise ValueError(f"Duplicate date {d} in {path.name}")
            data[d] = price
    return data


def build_seed() -> list[tuple[date, Decimal, Decimal, Decimal]]:
    xau_raw = load_raw_csv(XAU_USD_PATH)
    fx_raw = load_raw_csv(USD_PKR_PATH)

    xau_min, xau_max = min(xau_raw.keys()), max(xau_raw.keys())
    fx_min, fx_max = min(fx_raw.keys()), max(fx_raw.keys())

    start_date = max(xau_min, fx_min)
    end_date = min(xau_max, fx_max)

    xau_filled: dict[date, Decimal] = {}
    fx_filled: dict[date, Decimal] = {}

    current = start_date
    last_xau: Decimal | None = None
    last_fx: Decimal | None = None

    while current <= end_date:
        if current in xau_raw:
            last_xau = xau_raw[current]
        if current in fx_raw:
            last_fx = fx_raw[current]

        if last_xau is None or last_fx is None:
            raise ValueError(f"No data available for forward-fill on {current}")

        xau_filled[current] = last_xau
        fx_filled[current] = last_fx
        current += timedelta(days=1)

    rows: list[tuple[date, Decimal, Decimal, Decimal]] = []
    for d in sorted(xau_filled.keys()):
        usd_per_oz = xau_filled[d].quantize(QUANTIZE_4DP, rounding=ROUND_HALF_UP)
        usd_pkr = fx_filled[d].quantize(QUANTIZE_4DP, rounding=ROUND_HALF_UP)
        raw_pkr_per_gram = usd_per_oz * usd_pkr / TROY_OUNCE_GRAMS
        pkr_per_gram = raw_pkr_per_gram.quantize(QUANTIZE_4DP, rounding=ROUND_HALF_UP)
        rows.append((d, usd_per_oz, usd_pkr, pkr_per_gram))

    return rows


def write_csv_and_checksum(rows: list[tuple[date, Decimal, Decimal, Decimal]]) -> str:
    lines = ["price_date,usd_per_oz,usd_pkr,pkr_per_gram"]
    for d, usd_oz, usd_pkr, pkr_g in rows:
        lines.append(f"{d.isoformat()},{usd_oz},{usd_pkr},{pkr_g}")
    content = "\n".join(lines) + "\n"
    csv_bytes = content.encode("utf-8")

    OUTPUT_CSV.write_bytes(csv_bytes)

    digest = hashlib.sha256(csv_bytes).hexdigest()
    checksum_content = f"{digest}  {OUTPUT_CSV.name}\n"
    OUTPUT_CHECKSUM.write_bytes(checksum_content.encode("utf-8"))

    return digest


def main() -> None:
    rows = build_seed()
    digest = write_csv_and_checksum(rows)

    xau_raw = load_raw_csv(XAU_USD_PATH)
    fx_raw = load_raw_csv(USD_PKR_PATH)

    xau_dates = set(xau_raw.keys())
    fx_dates = set(fx_raw.keys())

    start_date = rows[0][0]
    end_date = rows[-1][0]

    xau_forward_filled = 0
    fx_forward_filled = 0
    current = start_date
    while current <= end_date:
        if current not in xau_dates:
            xau_forward_filled += 1
        if current not in fx_dates:
            fx_forward_filled += 1
        current += timedelta(days=1)

    sys.stdout.write(f"Rows: {len(rows)}\n")
    sys.stdout.write(f"Date range: {start_date} to {end_date}\n")
    sys.stdout.write(f"XAU forward-filled days: {xau_forward_filled}\n")
    sys.stdout.write(f"USD/PKR forward-filled days: {fx_forward_filled}\n")
    sys.stdout.write(f"SHA-256: {digest}\n")


if __name__ == "__main__":
    main()
