from __future__ import annotations

from datetime import UTC, date
from datetime import datetime as dt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from app.models.macro_signal import MacroSignal

from app.core.enums import MacroRiskLevel, MacroSignalStatus

RISK_PRECEDENCE = {
    MacroRiskLevel.GEOPOLITICAL_STRESS: 3,
    MacroRiskLevel.ELEVATED_VOLATILITY: 2,
    MacroRiskLevel.STABLE: 1,
}


def compute_overall_risk_level(
    signals: Sequence[MacroSignal] | Sequence[dict],
) -> MacroRiskLevel:
    if not signals:
        return MacroRiskLevel.STABLE

    max_precedence = 0
    max_level = MacroRiskLevel.STABLE

    for signal in signals:
        if isinstance(signal, dict):
            level_str = signal.get("risk_level", "STABLE")
            level = MacroRiskLevel(level_str) if isinstance(level_str, str) else level_str
        else:
            level = signal.risk_level

        precedence = RISK_PRECEDENCE.get(level, 1)
        if precedence > max_precedence:
            max_precedence = precedence
            max_level = level

    return max_level


def format_macro_risk_context(
    signals: Sequence[MacroSignal] | Sequence[dict],
    as_of_date: date | None = None,
) -> str:
    if as_of_date is None:
        as_of_date = dt.now(tz=UTC).date()

    if not signals:
        return ""

    active_signals = []
    for signal in signals:
        if isinstance(signal, dict):
            status_str = signal.get("status", "")
            status = MacroSignalStatus(status_str) if isinstance(status_str, str) else status_str
            eff_str = signal.get("effective_date", "")
            exp_str = signal.get("expiry_date", "")
            eff = date.fromisoformat(eff_str) if isinstance(eff_str, str) else eff_str
            exp = date.fromisoformat(exp_str) if isinstance(exp_str, str) else exp_str
            title = signal.get("title", "")
            summary = signal.get("summary", "")
            source_name = signal.get("source_name", "")
            risk_str = signal.get("risk_level", "STABLE")
            risk_level = MacroRiskLevel(risk_str) if isinstance(risk_str, str) else risk_str
        else:
            status = signal.status
            eff = signal.effective_date
            exp = signal.expiry_date
            title = signal.title
            summary = signal.summary
            source_name = signal.source_name
            risk_level = signal.risk_level

        if status != MacroSignalStatus.ACTIVE:
            continue
        if not (eff <= as_of_date <= exp):
            continue

        active_signals.append(
            {
                "title": title,
                "summary": summary,
                "source_name": source_name,
                "risk_level": risk_level,
                "effective_date": eff,
            }
        )

    if not active_signals:
        return ""

    active_signals.sort(
        key=lambda s: (
            -RISK_PRECEDENCE.get(s["risk_level"], 1),
            s["effective_date"],
            s["title"],
        )
    )

    overall_risk = compute_overall_risk_level(active_signals)

    lines = [f"[MACRO RISK CONTEXT - Overall: {overall_risk.value}]"]
    for sig in active_signals:
        risk_val = sig["risk_level"].value
        line = f"- {sig['title']} ({risk_val}): {sig['summary']} "
        line += f"[Source: {sig['source_name']}]"
        lines.append(line)
    lines.append("[END MACRO RISK CONTEXT]")

    return "\n".join(lines)
