"""Load the committed gold price history seed into PostgreSQL.

The CSV holds one indicative benchmark row per calendar day: the USD gold spot
price per troy ounce, the USD/PKR rate and the derived PKR price per gram. It is
committed with a SHA-256 manifest so every machine, test run and demo uses
identical, auditable data without network access.

Two phases run in order. The pre-flight gate verifies the checksum and every
data-quality rule before any database connection is opened. The load phase then
upserts every row inside a single transaction, so the outcome is all-or-nothing.
Rows that came from a live provider are never overwritten.

All arithmetic uses Decimal. Dates are stored as DATE; the file is the source of
truth for values and the database only ever receives parsed Decimals.

Usage:
    python data-pipeline/seed_gold_history.py --dry-run
    python data-pipeline/seed_gold_history.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import sys
import time
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

logger = logging.getLogger("seed_gold_history")

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_CSV = REPO_ROOT / "data-pipeline" / "gold_history_seed.csv"
DEFAULT_CHECKSUM = REPO_ROOT / "data-pipeline" / "gold_history_seed.sha256"

EXPECTED_HEADER = ["price_date", "usd_per_oz", "usd_pkr", "pkr_per_gram"]

MIN_PKR_PER_GRAM = Decimal("1000")
MAX_PKR_PER_GRAM = Decimal("500000")
MIN_USD_PER_OZ = Decimal("100")
MAX_USD_PER_OZ = Decimal("50000")
MIN_USD_PKR = Decimal("50")
MAX_USD_PKR = Decimal("2000")
MAX_DAILY_CHANGE = Decimal("0.15")

EXIT_OK = 0
EXIT_CHECKSUM = 2
EXIT_VALIDATION = 3
EXIT_DATABASE = 4


class SeedError(Exception):
    """Base class for seed failures."""


class ChecksumError(SeedError):
    """The CSV does not match its recorded SHA-256 digest."""


class ValidationError(SeedError):
    """The CSV violates a data-quality rule."""


@dataclass(frozen=True)
class SeedRow:
    """One validated row of the seed file."""

    price_date: date
    usd_per_oz: Decimal
    usd_pkr: Decimal
    pkr_per_gram: Decimal


@dataclass(frozen=True)
class LoadSummary:
    """Deterministic outcome of a load attempt."""

    inserted: int
    updated: int
    skipped_live: int
    total_processed: int
    elapsed_ms: int
    dry_run: bool


def compute_digest(path: Path) -> str:
    """Return the SHA-256 hex digest of a file read in binary mode."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_expected_digest(path: Path) -> str:
    """Read the digest from a manifest, accepting bare hex or sha256sum format."""
    try:
        content = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ChecksumError(f"cannot read checksum file: {type(exc).__name__}") from exc

    if not content:
        raise ChecksumError("checksum file is empty")

    token = content.split()[0].lower()
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise ChecksumError("checksum file does not contain a SHA-256 digest")
    return token


def verify_checksum(csv_path: Path, checksum_path: Path) -> str:
    """Raise ChecksumError unless the CSV matches its manifest."""
    expected = read_expected_digest(checksum_path)
    actual = compute_digest(csv_path)
    if actual != expected:
        raise ChecksumError(
            f"checksum mismatch: manifest={expected[:12]}... actual={actual[:12]}..."
        )
    return actual


def _parse_decimal(raw: str, field: str, line_number: int) -> Decimal:
    """Parse a strictly positive, finite Decimal from CSV text."""
    text = raw.strip()
    if not text:
        raise ValidationError(f"line {line_number}: {field} is empty")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValidationError(f"line {line_number}: {field} is not a number") from None
    if not value.is_finite():
        raise ValidationError(f"line {line_number}: {field} is not finite")
    if value <= 0:
        raise ValidationError(f"line {line_number}: {field} must be greater than 0")
    return value


def _parse_date(raw: str, line_number: int) -> date:
    """Parse a strict ISO calendar date."""
    text = raw.strip()
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValidationError(
            f"line {line_number}: price_date is not an ISO date (YYYY-MM-DD)"
        ) from None


def _check_bounds(row: SeedRow, line_number: int) -> None:
    """Reject values outside plausible market ranges."""
    checks = (
        ("pkr_per_gram", row.pkr_per_gram, MIN_PKR_PER_GRAM, MAX_PKR_PER_GRAM),
        ("usd_per_oz", row.usd_per_oz, MIN_USD_PER_OZ, MAX_USD_PER_OZ),
        ("usd_pkr", row.usd_pkr, MIN_USD_PKR, MAX_USD_PKR),
    )
    for field, value, low, high in checks:
        if not low <= value <= high:
            raise ValidationError(f"line {line_number}: {field}={value} outside [{low}, {high}]")


def load_rows(csv_path: Path) -> list[SeedRow]:
    """Parse and validate the whole CSV before any database work.

    Enforces the exact header, strictly ascending unique dates, positive finite
    Decimals and plausible bounds. Large day-over-day moves are logged as a
    warning rather than rejected, so genuine market shocks stay loadable.
    """
    if not csv_path.is_file():
        raise ValidationError(f"CSV not found at {csv_path}")

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            raise ValidationError("CSV is empty") from None

        if [column.strip() for column in header] != EXPECTED_HEADER:
            raise ValidationError(f"unexpected header: expected {EXPECTED_HEADER}, got {header}")

        rows: list[SeedRow] = []
        previous: SeedRow | None = None

        for line_number, record in enumerate(reader, start=2):
            if not record or all(not cell.strip() for cell in record):
                raise ValidationError(f"line {line_number}: blank row")
            if len(record) != len(EXPECTED_HEADER):
                raise ValidationError(
                    f"line {line_number}: expected {len(EXPECTED_HEADER)} columns,"
                    f" got {len(record)}"
                )

            row = SeedRow(
                price_date=_parse_date(record[0], line_number),
                usd_per_oz=_parse_decimal(record[1], "usd_per_oz", line_number),
                usd_pkr=_parse_decimal(record[2], "usd_pkr", line_number),
                pkr_per_gram=_parse_decimal(record[3], "pkr_per_gram", line_number),
            )
            _check_bounds(row, line_number)

            if previous is not None:
                if row.price_date == previous.price_date:
                    raise ValidationError(f"line {line_number}: duplicate date {row.price_date}")
                if row.price_date < previous.price_date:
                    raise ValidationError(
                        f"line {line_number}: date {row.price_date} is not ascending"
                    )
                change = abs(row.pkr_per_gram - previous.pkr_per_gram) / previous.pkr_per_gram
                if change > MAX_DAILY_CHANGE:
                    logger.warning(
                        "large day-over-day move",
                        extra={"price_date": row.price_date.isoformat()},
                    )

            rows.append(row)
            previous = row

    if not rows:
        raise ValidationError("CSV contains no data rows")

    logger.info(
        "validated seed file",
        extra={
            "rows": len(rows),
            "first_date": rows[0].price_date.isoformat(),
            "last_date": rows[-1].price_date.isoformat(),
        },
    )
    return rows


def _import_backend() -> tuple[object, object, object]:
    """Import backend modules lazily so validation never needs the app package."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.core import database
    from app.core.config import get_settings
    from app.core.enums import PriceSource
    from app.repositories import gold_price_history_repository

    database.init_db(get_settings())
    return database, gold_price_history_repository, PriceSource


def apply_rows(
    session: object, repository: object, price_source: object, rows: list[SeedRow]
) -> tuple[int, int, int]:
    """Upsert rows inside the caller's transaction, preserving live rows.

    Returns (inserted, updated, skipped_live).
    """
    inserted = 0
    updated = 0
    skipped_live = 0

    for row in rows:
        existing = repository.get_by_date(session, row.price_date)
        if existing is not None and existing.source != price_source.SEED:
            skipped_live += 1
            continue

        repository.upsert_by_date(
            session,
            price_date=row.price_date,
            pkr_per_gram=row.pkr_per_gram,
            source=price_source.SEED,
            usd_per_oz=row.usd_per_oz,
            usd_pkr=row.usd_pkr,
        )
        if existing is None:
            inserted += 1
        else:
            updated += 1

    return inserted, updated, skipped_live


def run(
    csv_path: Path,
    checksum_path: Path,
    skip_checksum: bool,
    dry_run: bool,
) -> LoadSummary:
    """Validate the seed file and, unless dry running, load it atomically."""
    started = time.monotonic()

    if skip_checksum:
        logger.warning("checksum verification skipped by operator request")
    else:
        digest = verify_checksum(csv_path, checksum_path)
        logger.info("checksum verified", extra={"sha256": digest})

    rows = load_rows(csv_path)

    if dry_run:
        elapsed_ms = int((time.monotonic() - started) * 1000)
        summary = LoadSummary(
            inserted=0,
            updated=0,
            skipped_live=0,
            total_processed=len(rows),
            elapsed_ms=elapsed_ms,
            dry_run=True,
        )
        logger.info("dry run complete, database untouched", extra=_summary_fields(summary))
        return summary

    database, repository, price_source = _import_backend()
    session = database.get_session_local()()
    try:
        inserted, updated, skipped_live = apply_rows(session, repository, price_source, rows)
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("seed load failed, transaction rolled back")
        raise
    finally:
        session.close()
        database.dispose_engine()

    summary = LoadSummary(
        inserted=inserted,
        updated=updated,
        skipped_live=skipped_live,
        total_processed=len(rows),
        elapsed_ms=int((time.monotonic() - started) * 1000),
        dry_run=False,
    )
    logger.info("seed load complete", extra=_summary_fields(summary))
    return summary


def _summary_fields(summary: LoadSummary) -> dict[str, object]:
    """Flatten a summary for structured log output."""
    return {
        "inserted": summary.inserted,
        "updated": summary.updated,
        "skipped_live": summary.skipped_live,
        "total_processed": summary.total_processed,
        "elapsed_ms": summary.elapsed_ms,
        "dry_run": summary.dry_run,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command line interface."""
    parser = argparse.ArgumentParser(
        prog="seed_gold_history",
        description="Load the committed gold price history seed into PostgreSQL.",
    )
    parser.add_argument("--csv-path", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--checksum-path", type=Path, default=DEFAULT_CHECKSUM)
    parser.add_argument(
        "--skip-checksum",
        action="store_true",
        help="load without verifying the SHA-256 manifest",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the file and exit without touching the database",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point returning a process exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    try:
        run(
            csv_path=args.csv_path,
            checksum_path=args.checksum_path,
            skip_checksum=args.skip_checksum,
            dry_run=args.dry_run,
        )
    except ChecksumError:
        logger.exception("checksum verification failed")
        return EXIT_CHECKSUM
    except ValidationError:
        logger.exception("seed file validation failed")
        return EXIT_VALIDATION
    except Exception:
        logger.exception("seed load failed")
        return EXIT_DATABASE

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
