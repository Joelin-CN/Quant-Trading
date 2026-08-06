"""Parameter read / validate / persist."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.defaults import DEFAULT_PARAMS
from app.repositories import ParamRepo

VALIDATORS: dict[str, dict[str, dict]] = {
    "strategy": {
        "momentum_fast": {"min": 5, "max": 120, "type": int},
        "momentum_slow": {"min": 10, "max": 250, "type": int},
        "trend_ma": {"min": 5, "max": 120, "type": int},
        "trend_ma_long": {"min": 10, "max": 250, "type": int},
        "market_trend_ma": {"min": 5, "max": 120, "type": int},
        "top_n": {"min": 1, "max": 4, "type": int},
        "max_holdings": {"min": 1, "max": 4, "type": int},
        "buffer_rank": {"min": 2, "max": 8, "type": int},
        "allow_short": {"type": bool},
        "fee_scenario": {"choices": ["conservative", "optimistic"]},
        "commission_rate": {"min": 0.0, "max": 0.01, "type": float},
        "min_commission": {"min": 0.0, "max": 20.0, "type": float},
        "slippage": {"min": 0.0, "max": 0.05, "type": float},
        "lot_size": {"min": 100, "max": 1000, "type": int},
        "risk_enabled": {"type": bool},
    },
    "risk": {
        "max_position_pct": {"min": 0.0, "max": 1.0, "type": float},
        "stop_loss_pct": {"min": 0.0, "max": 0.5, "type": float},
        "circuit_breaker_pct": {"min": 0.0, "max": 0.9, "type": float},
        "max_holdings": {"min": 1, "max": 4, "type": int},
    },
    "data": {
        "source": {"type": str},
        "retry": {"min": 1, "max": 10, "type": int},
        "timeout": {"min": 5, "max": 120, "type": int},
        "minute_build_enabled": {"type": bool},
        "daily_period": {"type": str},
        "minute_periods": {"type": list},
    },
    "sentiment": {
        "news_weight": {"min": 0.0, "max": 1.0, "type": float},
        "structure_weight": {"min": 0.0, "max": 1.0, "type": float},
        "heat_weight": {"min": 0.0, "max": 1.0, "type": float},
        "extreme_high": {"min": 50.0, "max": 100.0, "type": float},
        "extreme_low": {"min": 0.0, "max": 50.0, "type": float},
    },
}


def load_groups(session: Session) -> dict[str, dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    rows = ParamRepo.all(session)
    if not rows:
        return {g: dict(v) for g, v in DEFAULT_PARAMS.items()}
    for row in rows:
        groups.setdefault(row.group, {})[row.key] = row.value
    for g, items in DEFAULT_PARAMS.items():
        groups.setdefault(g, {k: v for k, v in items.items()})
    return groups


def current_version(session: Session) -> int:
    rows = ParamRepo.all(session)
    return max((r.version for r in rows), default=1)


def _validate(group: str, key: str, value: Any) -> Any:
    spec = (VALIDATORS.get(group) or {}).get(key)
    if spec is None:
        return value  # unknown keys pass through for forward compatibility
    expected = spec.get("type")
    if expected is bool:
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be boolean")
        return value
    if expected is int:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be an integer")
        value = int(value)
    elif expected is float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"{key} must be a number")
        value = float(value)
    elif expected is list:
        if not isinstance(value, list):
            raise ValueError(f"{key} must be a list")
        return value
    if "choices" in spec and value not in spec["choices"]:
        raise ValueError(f"{key} must be one of {spec['choices']}")
    if "min" in spec and value < spec["min"]:
        raise ValueError(f"{key} must be >= {spec['min']}")
    if "max" in spec and value > spec["max"]:
        raise ValueError(f"{key} must be <= {spec['max']}")
    return value


def update_groups(session: Session, groups: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    version = current_version(session) + 1
    validated: dict[str, dict[str, Any]] = {}
    if (
        "strategy" in groups
        and "risk" in groups
        and "max_holdings" in groups["strategy"]
        and "max_holdings" in groups["risk"]
        and groups["strategy"]["max_holdings"] != groups["risk"]["max_holdings"]
    ):
        raise ValueError("strategy.max_holdings must equal risk.max_holdings")
    for group, items in groups.items():
        validated[group] = {}
        for key, value in items.items():
            validated[group][key] = _validate(group, key, value)
            ParamRepo.upsert(session, group, key, validated[group][key], version)
    session.commit()
    return validated


def reset_groups(session: Session) -> dict[str, dict[str, Any]]:
    version = current_version(session) + 1
    for group, items in DEFAULT_PARAMS.items():
        for key, value in items.items():
            ParamRepo.upsert(session, group, key, value, version)
    session.commit()
    return load_groups(session)
