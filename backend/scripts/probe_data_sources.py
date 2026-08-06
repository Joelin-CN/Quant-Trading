"""Probe free data sources and record real depths / availability.

Each call is time-bounded so a hung endpoint cannot stall the probe.
Usage (from backend/):
    python scripts/probe_data_sources.py
"""

from __future__ import annotations

import json
import queue
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.data import fetchers  # noqa: E402

POOL = ["510300", "510500", "159915", "588000", "512890", "518880", "511010", "513100"]
MINUTE_PERIODS = ["1", "5", "15", "30", "60"]


def _call(fn, timeout: float = 25.0):
    """Run fn in a daemon thread with a hard wall-clock timeout."""
    q: queue.Queue = queue.Queue(maxsize=1)

    def worker():
        try:
            q.put(("ok", fn()))
        except Exception as exc:  # noqa: BLE001
            q.put(("err", exc))

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    try:
        status, value = q.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError(f"call exceeded {timeout}s")
    if status == "err":
        raise value
    return value


def _timed(name: str, fn, timeout: float = 25.0) -> dict:
    start = time.time()
    try:
        result = _call(fn, timeout)
        elapsed = round(time.time() - start, 2)
        return {"name": name, "ok": True, "elapsed_s": elapsed, "result": result}
    except Exception as exc:  # noqa: BLE001
        elapsed = round(time.time() - start, 2)
        return {"name": name, "ok": False, "elapsed_s": elapsed, "error": str(exc)[:300]}


def _frame_summary(df, name: str) -> dict:
    return {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "start": str(df.iloc[0, 0]) if not df.empty else None,
        "end": str(df.iloc[-1, 0]) if not df.empty else None,
    }


def probe() -> dict:
    out: dict = {"probe_time": datetime.now().isoformat(), "pool": POOL}

    daily = {}
    for symbol in POOL:
        rec = _timed(f"daily_{symbol}", lambda s=symbol: fetchers.fetch_daily(s), timeout=25)
        if rec["ok"]:
            rec.update(_frame_summary(rec.pop("result"), "daily"))
            gaps = 0
            daily[symbol] = rec
        else:
            daily[symbol] = rec
    out["daily"] = daily

    div = {}
    for symbol in POOL:
        rec = _timed(f"dividend_{symbol}", lambda s=symbol: fetchers.fetch_dividends(s), timeout=15)
        if rec["ok"]:
            rec.update(_frame_summary(rec.pop("result"), "dividend"))
        div[symbol] = rec
    out["dividends"] = div

    minute = {}
    for period in MINUTE_PERIODS:
        rec = _timed(
            f"minute_510300_{period}",
            lambda p=period: fetchers.fetch_minute(
                "510300", p, "2026-07-01 09:00:00", "2026-08-06 15:30:00"
            ),
            timeout=15,
        )
        if rec["ok"]:
            rec.update(_frame_summary(rec.pop("result"), "minute"))
        minute[f"510300_{period}"] = rec
    out["minute"] = minute

    checks = [
        ("spot_em", fetchers.fetch_spot_em, 15),
        ("news_em", lambda: fetchers.fetch_news_em("510300"), 15),
        ("global_cls", fetchers.fetch_global_cls, 15),
        ("global_em", fetchers.fetch_global_em, 15),
        ("hot_rank", fetchers.fetch_hot_rank_em, 15),
        ("hsgt_summary", fetchers.fetch_hsgt_summary, 15),
        ("zt_pool", lambda: fetchers.fetch_zt_pool(fetchers.last_trading_day()), 15),
        ("dt_pool", lambda: fetchers.fetch_dt_pool(fetchers.last_trading_day()), 15),
        ("activity", fetchers.fetch_market_activity, 15),
    ]
    for name, fn, timeout in checks:
        rec = _timed(name, fn, timeout)
        if rec["ok"]:
            result = rec.pop("result")
            if hasattr(result, "columns"):
                rec.update(_frame_summary(result, name))
            elif isinstance(result, dict):
                rec["result"] = result
            else:
                rec["rows"] = len(result) if hasattr(result, "__len__") else 0
        out[name] = rec
    return out


def main() -> None:
    result = probe()
    tmp = Path(__file__).resolve().parents[1] / ".." / "data" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    out_path = tmp / "probe_results.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    compact = {
        "probe_time": result["probe_time"],
        "daily": {k: {kk: vv for kk, vv in v.items() if kk in ("ok", "rows", "start", "end", "elapsed_s", "error")} for k, v in result["daily"].items()},
        "dividends": {k: {kk: vv for kk, vv in v.items() if kk in ("ok", "rows", "elapsed_s", "error")} for k, v in result["dividends"].items()},
        "minute": {k: {kk: vv for kk, vv in v.items() if kk in ("ok", "rows", "start", "end", "elapsed_s", "error")} for k, v in result["minute"].items()},
    }
    for name in ("spot_em", "news_em", "global_cls", "global_em", "hot_rank", "hsgt_summary", "zt_pool", "dt_pool", "activity"):
        compact[name] = {kk: vv for kk, vv in result[name].items() if kk in ("ok", "rows", "elapsed_s", "error", "columns")}
    print(json.dumps(compact, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
