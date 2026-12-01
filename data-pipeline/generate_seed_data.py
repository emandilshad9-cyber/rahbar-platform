"""Deterministic gold-history seed generator for reproducible pipelines.

Addresses Audit Defect #7: the committed `gold_history_seed.csv` is the only
artefact shipped with the repository. Teams that need a fresh synthetic
dataset for load tests, smoke tests, or demos had no reproducible way to
produce one. This script emits a CSV that is byte-identical for the same
``(--days, --seed)`` pair on every machine.

The schema matches `data-pipeline/seed_gold_history.py` exactly:

    price_date,usd_per_oz,usd_pkr,pkr_per_gram

All arithmetic is pure Decimal (ADR-010). A mean-reverting random walk keeps
every row inside the loader's plausibility bounds while the seeded
`random.Random` instance makes the output deterministic across platforms. The
script never overwrites the committed CSV or its manifest: the caller must
pass an explicit ``--output`` path.

Usage:
    python data-pipeline/generate_seed_data.py \
        --output data-pipeline/generated.csv --days 400 --seed 20261201
"""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HEADER: list[str] = ["price_date", "usd_per_oz", "usd_pkr", "pkr_per_gram"]

TROY_OUNCE_GRAMS: Decimal = Decimal("31.1034768")

ANCHOR_DATE: date = date(2020, 1, 1)

USD_PER_OZ_BASE: Decimal = Decimal("2700")
USD_PKR_BASE: Decimal = Decimal("284")

MEAN_REVERSION_RATE: Decimal = Decimal("0.05")
DAILY_SHOCK_OZ: Decimal = Decimal("20")
DAILY_SHOCK_FX: Decimal = Decimal("2")

PRICE_QUANTUM: Decimal = Decimal("0.0001")

DEFAULT_DAYS: int = 400
DEFAULT_SEED: int = 20261201

EXIT_OK: int = 0


@dataclass(frozen=True)
class GeneratedRow:
    """One synthetic row of the gold-history seed, carrying only Decimals."""

    price_date: date
    usd_per_oz: Decimal
    usd_pkr: Decimal
    pkr_per_gram: Decimal


def _draw(rng: random.Random, amplitude: Decimal) -> Decimal:
    """Return a Decimal in ``[-amplitude, +amplitude]`` from the seeded RNG.

    ``random.random()`` is used for determinism only: converting the float to
    Decimal through ``str`` preserves its exact 17-digit representation, and
    every downstream computation stays Decimal.
    """
    raw = Decimal(str(rng.random()))
    return (raw * Decimal("2") - Decimal("1")) * amplitude


def _compute_pkr_per_gram(usd_per_oz: Decimal, usd_pkr: Decimal) -> Decimal:
    """Benchmark PKR price per gram of 999 fine gold at the given inputs."""
    return (usd_per_oz * usd_pkr) / TROY_OUNCE_GRAMS


def _quantize(value: Decimal) -> Decimal:
    """Round a monetary quantity to four decimals with ``ROUND_HALF_UP``."""
    return value.quantize(PRICE_QUANTUM, rounding=ROUND_HALF_UP)


def generate_rows(
    days: int,
    seed: int,
    anchor: date = ANCHOR_DATE,
) -> list[GeneratedRow]:
    """Return ``days`` synthetic rows starting on ``anchor``.

    The result is a pure function of ``(days, seed, anchor)``: calling this
    with identical arguments always produces identical rows on any platform.
    A mean-reverting random walk keeps ``usd_per_oz`` and ``usd_pkr`` close to
    their base values, so every row lands inside the plausibility bounds
    enforced by ``seed_gold_history.load_rows``.
    """
    if not isinstance(days, int):
        raise TypeError("days must be an integer")
    if days <= 0:
        raise ValueError("days must be a positive integer")
    if not isinstance(seed, int):
        raise TypeError("seed must be an integer")

    rng = random.Random(seed)  # noqa: S311
    rows: list[GeneratedRow] = []
    usd_per_oz = USD_PER_OZ_BASE
    usd_pkr = USD_PKR_BASE

    for offset in range(days):
        if offset > 0:
            reversion_oz = (USD_PER_OZ_BASE - usd_per_oz) * MEAN_REVERSION_RATE
            shock_oz = _draw(rng, DAILY_SHOCK_OZ)
            usd_per_oz = usd_per_oz + reversion_oz + shock_oz

            reversion_fx = (USD_PKR_BASE - usd_pkr) * MEAN_REVERSION_RATE
            shock_fx = _draw(rng, DAILY_SHOCK_FX)
            usd_pkr = usd_pkr + reversion_fx + shock_fx

        price = _compute_pkr_per_gram(usd_per_oz, usd_pkr)
        rows.append(
            GeneratedRow(
                price_date=anchor + timedelta(days=offset),
                usd_per_oz=_quantize(usd_per_oz),
                usd_pkr=_quantize(usd_pkr),
                pkr_per_gram=_quantize(price),
            )
        )
    return rows


def write_csv(rows: list[GeneratedRow], output: Path) -> None:
    """Write ``rows`` to ``output`` in the committed seed-CSV schema.

    The file is written with LF line endings and no byte-order mark so the
    SHA-256 digest of two identical ``(days, seed)`` runs matches on Windows,
    macOS and Linux.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for row in rows:
            writer.writerow(
                [
                    row.price_date.isoformat(),
                    f"{row.usd_per_oz:f}",
                    f"{row.usd_pkr:f}",
                    f"{row.pkr_per_gram:f}",
                ]
            )


def build_parser() -> argparse.ArgumentParser:
    """Return the command-line interface for the generator."""
    parser = argparse.ArgumentParser(
        prog="generate_seed_data",
        description=(
            "Produce a deterministic synthetic gold-history CSV that matches "
            "the schema loaded by data-pipeline/seed_gold_history.py."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="destination path for the generated CSV (must not be the committed seed file)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"number of rows to generate (default: {DEFAULT_DAYS})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"integer seed for the pseudo-random generator (default: {DEFAULT_SEED})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point returning a process exit code."""
    args = build_parser().parse_args(argv)
    rows = generate_rows(days=args.days, seed=args.seed)
    write_csv(rows, args.output)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
