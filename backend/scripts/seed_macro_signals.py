from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PIPELINE = REPO_ROOT.parent / "data-pipeline"
SEED_JSON = DATA_PIPELINE / "macro_signals_seed.json"
SEED_CHECKSUM = DATA_PIPELINE / "macro_signals_seed.sha256"

VALID_RISK_LEVELS = {"STABLE", "ELEVATED_VOLATILITY", "GEOPOLITICAL_STRESS"}
VALID_STATUSES = {"STAGED", "ACTIVE", "EXPIRED", "ARCHIVED"}
UNIQUE_KEY_FIELDS = ("title", "effective_date", "source_name")


def verify_checksum(json_path: Path, checksum_path: Path) -> bool:
    if not checksum_path.exists():
        raise FileNotFoundError(f"Checksum file not found: {checksum_path}")

    json_bytes = json_path.read_bytes()
    actual_digest = hashlib.sha256(json_bytes).hexdigest()

    checksum_content = checksum_path.read_text(encoding="utf-8").strip()
    expected_digest = checksum_content.split()[0]

    return actual_digest == expected_digest


def validate_signal_schema(signal: dict[str, Any], index: int) -> None:
    required_fields = [
        "title",
        "summary",
        "source_name",
        "risk_level",
        "effective_date",
        "expiry_date",
        "status",
    ]
    for field in required_fields:
        if field not in signal:
            raise ValueError(f"Signal {index}: missing required field '{field}'")

    if not signal["title"] or len(signal["title"]) < 3:
        raise ValueError(f"Signal {index}: title is empty or too short")
    if len(signal["title"]) > 255:
        raise ValueError(f"Signal {index}: title exceeds 255 characters")

    if not signal["summary"] or len(signal["summary"]) < 10:
        raise ValueError(f"Signal {index}: summary is empty or too short")
    if len(signal["summary"]) > 2000:
        raise ValueError(f"Signal {index}: summary exceeds 2000 characters")

    if not signal["source_name"] or len(signal["source_name"]) < 2:
        raise ValueError(f"Signal {index}: source_name is empty or too short")
    if len(signal["source_name"]) > 160:
        raise ValueError(f"Signal {index}: source_name exceeds 160 characters")

    if signal["risk_level"] not in VALID_RISK_LEVELS:
        raise ValueError(f"Signal {index}: invalid risk_level '{signal['risk_level']}'")

    if signal["status"] not in VALID_STATUSES:
        raise ValueError(f"Signal {index}: invalid status '{signal['status']}'")

    try:
        eff = date.fromisoformat(signal["effective_date"])
    except (ValueError, TypeError) as e:
        raise ValueError(f"Signal {index}: invalid effective_date format") from e

    try:
        exp = date.fromisoformat(signal["expiry_date"])
    except (ValueError, TypeError) as e:
        raise ValueError(f"Signal {index}: invalid expiry_date format") from e

    if exp < eff:
        raise ValueError(f"Signal {index}: expiry_date {exp} < effective_date {eff}")

    source_url = signal.get("source_url")
    if source_url is not None:
        if not isinstance(source_url, str):
            raise ValueError(f"Signal {index}: source_url must be a string or null")
        if len(source_url) > 500:
            raise ValueError(f"Signal {index}: source_url exceeds 500 characters")


def load_and_validate(
    json_path: Path,
    checksum_path: Path,
) -> list[dict[str, Any]]:
    if not json_path.exists():
        raise FileNotFoundError(f"Seed JSON not found: {json_path}")

    if not verify_checksum(json_path, checksum_path):
        raise ValueError("SHA256 checksum mismatch - seed file may be corrupted or tampered")

    content = json_path.read_text(encoding="utf-8")
    signals = json.loads(content)

    if not isinstance(signals, list):
        raise ValueError("Seed JSON must be a list of signal objects")

    for i, signal in enumerate(signals):
        validate_signal_schema(signal, i)

    return signals


def dry_run(signals: list[dict[str, Any]]) -> None:
    sys.stdout.write(f"Validated {len(signals)} macro signal entries\n")
    sys.stdout.write("Dry-run complete - no database writes performed\n")

    staged_count = sum(1 for s in signals if s["status"] == "STAGED")
    sys.stdout.write(f"STAGED entries ready for insert: {staged_count}\n")


def apply_signals(
    signals: list[dict[str, Any]],
    created_by_uuid: uuid.UUID,
    session: Session,
) -> tuple[int, int]:
    from app.core.enums import MacroRiskLevel, MacroSignalStatus
    from app.models.macro_signal import MacroSignal

    inserted = 0
    skipped = 0

    for sig in signals:
        eff_date = date.fromisoformat(sig["effective_date"])

        existing = (
            session.query(MacroSignal)
            .filter(
                MacroSignal.title == sig["title"],
                MacroSignal.effective_date == eff_date,
                MacroSignal.source_name == sig["source_name"],
            )
            .first()
        )

        if existing is not None:
            skipped += 1
            continue

        exp_date = date.fromisoformat(sig["expiry_date"])
        new_signal = MacroSignal(
            title=sig["title"],
            summary=sig["summary"],
            source_name=sig["source_name"],
            source_url=sig.get("source_url"),
            risk_level=MacroRiskLevel(sig["risk_level"]),
            status=MacroSignalStatus.STAGED,
            effective_date=eff_date,
            expiry_date=exp_date,
            created_by=created_by_uuid,
        )
        session.add(new_signal)
        inserted += 1

    session.commit()
    return inserted, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed macro signals from validated JSON")
    parser.add_argument(
        "--seed-json",
        type=Path,
        default=SEED_JSON,
        help="Path to macro_signals_seed.json",
    )
    parser.add_argument(
        "--seed-checksum",
        type=Path,
        default=SEED_CHECKSUM,
        help="Path to macro_signals_seed.sha256",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually insert to database (default is dry-run)",
    )
    parser.add_argument(
        "--created-by-uuid",
        type=str,
        default=None,
        help="UUID of admin user creating these signals (required for --apply)",
    )
    args = parser.parse_args()

    signals = load_and_validate(args.seed_json, args.seed_checksum)

    if args.apply:
        if not args.created_by_uuid:
            sys.stderr.write("Error: --created-by-uuid is required when using --apply\n")
            sys.exit(1)

        try:
            created_by = uuid.UUID(args.created_by_uuid)
        except ValueError:
            sys.stderr.write(f"Error: Invalid UUID format: {args.created_by_uuid}\n")
            sys.exit(1)

        from app.core.config import get_settings
        from app.core.database import get_session_local, init_db

        settings = get_settings()
        init_db(settings)
        SessionLocal = get_session_local()
        session = SessionLocal()

        try:
            inserted, skipped = apply_signals(signals, created_by, session)
            sys.stdout.write(f"Inserted: {inserted}\n")
            sys.stdout.write(f"Skipped (already exist): {skipped}\n")
        except Exception as e:
            session.rollback()
            sys.stderr.write(f"Error during apply: {e}\n")
            sys.exit(1)
        finally:
            session.close()
    else:
        dry_run(signals)


if __name__ == "__main__":
    main()
