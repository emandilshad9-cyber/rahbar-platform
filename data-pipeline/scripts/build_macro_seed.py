from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PIPELINE = REPO_ROOT
RAW_MACRO_DEFAULT = DATA_PIPELINE / "raw" / "macro"
OUTPUT_JSON = DATA_PIPELINE / "macro_signals_seed.json"
OUTPUT_CHECKSUM = DATA_PIPELINE / "macro_signals_seed.sha256"

SIGNAL_TTL_DAYS = 90

RISK_LEVEL_MAP = {
    "sbp_policy_rate": "ELEVATED_VOLATILITY",
    "cpi_national_yoy": "STABLE",
    "cpi_national_mom": "STABLE",
    "cpi_fy27_avg_jul_nov": "STABLE",
}

VALID_RISK_LEVELS = {"STABLE", "ELEVATED_VOLATILITY", "GEOPOLITICAL_STRESS"}


def format_indicator_title(indicator: str) -> str:
    parts = indicator.split("_")
    formatted = []
    acronyms = ("SBP", "CPI", "FY27", "YOY", "MOM", "AVG", "JUL", "NOV")
    for part in parts:
        if part.upper() in acronyms:
            formatted.append(part.upper())
        else:
            formatted.append(part.capitalize())
    return " ".join(formatted)


def parse_period_to_dates(period: str) -> tuple[date, date]:
    if "_to_" in period:
        start_str, end_str = period.split("_to_")
        start_parts = start_str.split("-")
        end_parts = end_str.split("-")
        if len(start_parts) == 2:
            effective = date(int(start_parts[0]), int(start_parts[1]), 1)
        else:
            effective = date(
                int(start_parts[0]), int(start_parts[1]), int(start_parts[2])
            )
        if len(end_parts) == 2:
            year = int(end_parts[0])
            month = int(end_parts[1])
            if month == 12:
                expiry = date(year + 1, 1, 1) - timedelta(days=1)
            else:
                expiry = date(year, month + 1, 1) - timedelta(days=1)
        else:
            expiry = date(int(end_parts[0]), int(end_parts[1]), int(end_parts[2]))
    else:
        parts = period.split("-")
        if len(parts) == 2:
            year = int(parts[0])
            month = int(parts[1])
            effective = date(year, month, 1)
            if month == 12:
                expiry = date(year + 1, 1, 1) - timedelta(days=1)
            else:
                expiry = date(year, month + 1, 1) - timedelta(days=1)
        elif len(parts) == 3:
            effective = date(int(parts[0]), int(parts[1]), int(parts[2]))
            expiry = effective
        else:
            raise ValueError(f"Cannot parse period: {period}")

    final_expiry = effective + timedelta(days=SIGNAL_TTL_DAYS)
    if final_expiry < expiry:
        final_expiry = expiry + timedelta(days=SIGNAL_TTL_DAYS)

    return effective, final_expiry


def build_summary(title: str, value: str, unit: str, period: str) -> str:
    return f"{title} at {value} {unit} for period {period}"


def load_and_transform(input_dir: Path) -> list[dict]:
    csv_files = sorted(input_dir.glob("macro_indicators_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No macro_indicators_*.csv files found in {input_dir}")

    signals = []
    for csv_path in csv_files:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                indicator = row["indicator"].strip()
                value = row["value"].strip()
                unit = row["unit"].strip()
                period = row["period"].strip()
                source_name = row["source_name"].strip()
                source_url = row.get("source_url", "").strip() or None

                title = format_indicator_title(indicator)
                summary = build_summary(title, value, unit, period)
                risk_level = RISK_LEVEL_MAP.get(indicator, "STABLE")
                effective_date, expiry_date = parse_period_to_dates(period)

                signals.append(
                    {
                        "title": title,
                        "summary": summary,
                        "source_name": source_name,
                        "source_url": source_url,
                        "risk_level": risk_level,
                        "effective_date": effective_date.isoformat(),
                        "expiry_date": expiry_date.isoformat(),
                        "status": "STAGED",
                    }
                )

    return signals


def validate_signals(signals: list[dict]) -> None:
    for i, sig in enumerate(signals):
        if not sig["title"] or len(sig["title"]) < 3:
            raise ValueError(f"Signal {i}: title is empty or too short")
        if not sig["summary"] or len(sig["summary"]) < 10:
            raise ValueError(f"Signal {i}: summary is empty or too short")
        if not sig["source_name"] or len(sig["source_name"]) < 2:
            raise ValueError(f"Signal {i}: source_name is empty or too short")
        if sig["risk_level"] not in VALID_RISK_LEVELS:
            raise ValueError(f"Signal {i}: invalid risk_level {sig['risk_level']}")
        eff = date.fromisoformat(sig["effective_date"])
        exp = date.fromisoformat(sig["expiry_date"])
        if exp < eff:
            raise ValueError(f"Signal {i}: expiry_date {exp} < effective_date {eff}")
        if sig["status"] != "STAGED":
            raise ValueError(f"Signal {i}: status must be STAGED, got {sig['status']}")


def write_json_and_checksum(signals: list[dict]) -> str:
    content = json.dumps(signals, indent=2, ensure_ascii=False) + "\n"
    json_bytes = content.encode("utf-8")

    OUTPUT_JSON.write_bytes(json_bytes)

    digest = hashlib.sha256(json_bytes).hexdigest()
    checksum_content = f"{digest}  {OUTPUT_JSON.name}\n"
    OUTPUT_CHECKSUM.write_bytes(checksum_content.encode("utf-8"))

    return digest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build macro signals seed from CSV indicators"
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=RAW_MACRO_DEFAULT,
        help="Directory containing macro_indicators_*.csv files",
    )
    args = parser.parse_args()

    signals = load_and_transform(args.input_dir)
    validate_signals(signals)
    digest = write_json_and_checksum(signals)

    sys.stdout.write(f"Signals generated: {len(signals)}\n")
    sys.stdout.write(f"Output: {OUTPUT_JSON}\n")
    sys.stdout.write(f"SHA-256: {digest}\n")
    sys.stdout.write("\nMapping rule used:\n")
    sys.stdout.write("  - title: indicator name to Title Case (acronyms uppercase)\n")
    sys.stdout.write("  - summary: '{title} at {value} {unit} for period {period}'\n")
    sys.stdout.write(
        "  - risk_level: sbp_policy_rate->ELEVATED_VOLATILITY, cpi_*->STABLE\n"
    )
    sys.stdout.write(
        "  - effective_date: parsed from period (first date or month start)\n"
    )
    sys.stdout.write("  - expiry_date: effective_date + 90 days (minimum)\n")
    sys.stdout.write("  - status: always STAGED\n")


if __name__ == "__main__":
    main()
