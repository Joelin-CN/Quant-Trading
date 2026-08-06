"""Backtest optimize API tests (uses the real daily parquet panel)."""

import time

import app.models  # noqa: F401  (register ORM models before Base.metadata.create_all)


def _wait_for_run(client, run_id, timeout: float = 60.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/backtest/optimize/{run_id}")
        assert resp.status_code == 200
        payload = resp.json()
        if payload["status"] != "running":
            return payload
        time.sleep(0.2)
    raise AssertionError("optimization run did not finish in time")


def test_optimize_run_and_result(client):
    body = {
        "param_space": {"momentum_fast": [20, 40]},
        "budget": 2,
        "train_start": "2022-01-01",
        "train_end": "2023-12-31",
        "valid_start": "2024-01-01",
        "valid_end": "2024-12-31",
        "holdout_start": "2025-01-01",
        "holdout_end": "2025-12-31",
        "seed": 42,
        "strategy": "s1_dual_momentum",
        "cost_scenario": "optimistic",
    }
    resp = client.post("/backtest/optimize", json=body)
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]
    assert isinstance(run_id, int)

    payload = _wait_for_run(client, run_id)
    assert payload["status"] == "done"
    result = payload["result"]
    assert result["status"] == "done"
    assert result["best_params"] in ({"momentum_fast": 20}, {"momentum_fast": 40})
    assert "valid_metrics" in result and "dsr" in result
    assert "dsr_argmax" in result and "valid_sharpe_percentile" in result
    assert "elapsed_seconds" in result
    assert result["holdout_metrics"] is not None
    assert len(result["trials"]) == 2


def test_optimize_unknown_strategy_rejected(client):
    body = {
        "param_space": {"momentum_fast": [20]},
        "budget": 1,
        "train_start": "2022-01-01",
        "train_end": "2023-12-31",
        "valid_start": "2024-01-01",
        "valid_end": "2024-12-31",
        "strategy": "not_a_strategy",
    }
    resp = client.post("/backtest/optimize", json=body)
    assert resp.status_code == 422
