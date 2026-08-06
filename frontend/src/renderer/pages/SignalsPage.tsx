import { useEffect, useMemo, useState } from "react";
import EChart from "../components/EChart";
import { useTradingModeStore } from "../stores/useTradingModeStore";
import { useSignalsStore } from "../stores/useSignalsStore";

export default function SignalsPage() {
  const { signals, positions, orders, equity, account, performance, risk, notifications, loading, usingMock, fetchAll, confirm, resetPaper } = useSignalsStore();
  const mode = useTradingModeStore((s) => s.mode);
  const [confirmReset, setConfirmReset] = useState(false);
  const [liveAction, setLiveAction] = useState<{ id: number; decision: "confirm" | "reject" } | null>(null);

  useEffect(() => {
    void fetchAll();
    const timer = setInterval(() => void fetchAll(), 30000);
    return () => clearInterval(timer);
  }, [fetchAll, mode]);

  const pending = signals.filter((s) => s.status === "pending");

  const equityOption = useMemo(
    () => ({
      tooltip: { trigger: "axis" },
      grid: { left: 50, right: 20, top: 20, bottom: 30 },
      xAxis: { type: "category", data: equity.map((e) => e.date), axisLabel: { color: "#9aa4b2" } },
      yAxis: { type: "value", scale: true, splitLine: { lineStyle: { color: "#1b1f27" } }, axisLabel: { color: "#9aa4b2" } },
      series: [{ name: "净值", type: "line", data: equity.map((e) => e.equity), smooth: true, lineStyle: { color: "#6fb3e0" }, areaStyle: { color: "rgba(111,179,224,0.15)" }, symbol: "none" }],
    }),
    [equity]
  );

  return (
    <div className={`page${mode === "live" ? " mode-live" : ""}`}>
      <div className="page-header">
        <h2>信号与模拟盘</h2>
        {mode === "live" && <span className="badge badge-live">实盘（真实交易）</span>}
        {usingMock && <span className="badge">Mock 数据</span>}
        {loading && <span className="loading">加载中…</span>}
      </div>

      {mode === "live" && (
        <div className="alert-critical">⚠ 实盘（真实交易）模式：当前为占位通道，下单需二次确认，请谨慎操作</div>
      )}

      <section className="account-summary">
        <div className="as-item as-title">
          <span className="as-label">账户</span>
          <span className="as-value">{mode === "live" ? "实盘（演示）" : "模拟盘"}</span>
        </div>
        <div className="as-item">
          <span className="as-label">初始资金</span>
          <span className="as-value">¥{(account?.initial_capital ?? 0).toFixed(2)}</span>
        </div>
        <div className="as-item">
          <span className="as-label">可用现金</span>
          <span className="as-value">¥{(account?.cash ?? 0).toFixed(2)}</span>
        </div>
        <div className="as-item">
          <span className="as-label">总资产</span>
          <span className="as-value">¥{(account?.equity ?? 0).toFixed(2)}</span>
        </div>
        <div className="as-item">
          <span className="as-label">净值</span>
          <span className="as-value">{(account?.nav ?? 0).toFixed(4)}</span>
        </div>
      </section>

      <section className="perf-card">
        <div className="perf-header">
          <h3>模拟盘绩效（净成本）</h3>
          {mode === "paper" && (
            <button className="danger" disabled={usingMock} onClick={() => setConfirmReset(true)}>
              重置账户
            </button>
          )}
        </div>
        {performance && performance.trade_count ? (
          <div className="perf-grid">
            <div className="as-item">
              <span className="as-label">总收益</span>
              <span className={`as-value ${(performance.total_return ?? 0) >= 0 ? "up" : "down"}`}>
                {((performance.total_return ?? 0) * 100).toFixed(2)}%
              </span>
            </div>
            <div className="as-item">
              <span className="as-label">年化收益</span>
              <span className={`as-value ${(performance.annual_return ?? 0) >= 0 ? "up" : "down"}`}>
                {((performance.annual_return ?? 0) * 100).toFixed(2)}%
              </span>
            </div>
            <div className="as-item">
              <span className="as-label">最大回撤</span>
              <span className="as-value down">{((performance.max_drawdown ?? 0) * 100).toFixed(2)}%</span>
            </div>
            <div className="as-item">
              <span className="as-label">胜率</span>
              <span className="as-value">{((performance.win_rate ?? 0) * 100).toFixed(1)}%</span>
            </div>
            <div className="as-item">
              <span className="as-label">夏普</span>
              <span className="as-value">{(performance.sharpe ?? 0).toFixed(2)}</span>
            </div>
            <div className="as-item">
              <span className="as-label">年换手</span>
              <span className="as-value">{(performance.annual_turnover ?? 0).toFixed(2)}</span>
            </div>
            <div className="as-item">
              <span className="as-label">交易次数</span>
              <span className="as-value">{performance.trade_count}</span>
            </div>
            <div className="as-item">
              <span className="as-label">期末资产</span>
              <span className="as-value">¥{(performance.final_equity ?? 0).toFixed(2)}</span>
            </div>
          </div>
        ) : (
          <div className="empty">暂无绩效数据（重置账户后，模拟盘交易会产生净值与成交记录）</div>
        )}
        {usingMock && mode === "paper" && (
          <div className="sc-disabled-hint">离线兜底模式下重置操作已禁用</div>
        )}
      </section>

      {risk?.circuit_breaker_triggered && (
        <div className="alert-critical">⚠ 熔断已触发：账户回撤超过 {((risk.circuit_breaker_pct ?? 0.15) * 100).toFixed(0)}%，暂停开仓</div>
      )}

      <section>
        <h3>待确认信号（{pending.length}）</h3>
        {pending.length === 0 && <div className="empty">暂无待确认信号</div>}
        <div className="signal-grid">
          {pending.map((s) => (
            <div className={`signal-card ${s.action}`} key={s.id}>
              <div className="sc-top">
                <span className="sc-symbol">
                  {s.symbol} {s.symbol_name}
                </span>
                <span className={`sc-action ${s.action}`}>{s.action === "buy" ? "买入" : "卖出"}</span>
              </div>
              <div className="sc-reason">{s.reason}</div>
              <div className="sc-meta">
                <span>交易日 {s.trade_date}</span>
                <span>评分 {s.score}</span>
                <span>预估成本 ¥{s.est_cost || "—"}</span>
              </div>
              <div className="sc-btns">
                <button
                  className={mode === "live" ? "primary danger-strong" : "primary"}
                  title={mode === "live" ? "实盘操作，点击后二次确认" : undefined}
                  disabled={usingMock}
                  onClick={() => {
                    if (mode === "live") {
                      setLiveAction({ id: s.id, decision: "confirm" });
                    } else {
                      void confirm(s.id, "confirm", mode);
                    }
                  }}
                >
                  {mode === "live" ? "确认（实盘）" : "确认"}
                </button>
                <button
                  className="danger"
                  disabled={usingMock}
                  onClick={() => {
                    if (mode === "live") {
                      setLiveAction({ id: s.id, decision: "reject" });
                    } else {
                      void confirm(s.id, "reject", mode);
                    }
                  }}
                >
                  {mode === "live" ? "拒绝（实盘）" : "拒绝"}
                </button>
              </div>
              {usingMock && <div className="sc-disabled-hint">离线兜底模式下交易操作已禁用</div>}
            </div>
          ))}
        </div>
      </section>

      <div className="grid-2">
        <div className="card">
          <h3>模拟盘持仓</h3>
          <table>
            <thead>
              <tr>
                <th>标的</th>
                <th>数量</th>
                <th>成本</th>
                <th>现价</th>
                <th>市值</th>
                <th>盈亏</th>
                <th>止损价</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((p) => (
                <tr key={p.symbol}>
                  <td>
                    {p.symbol} {p.symbol_name}
                  </td>
                  <td>{p.qty}</td>
                  <td>{p.avg_cost.toFixed(3)}</td>
                  <td>{p.market_price.toFixed(3)}</td>
                  <td>{p.market_value.toFixed(2)}</td>
                  <td className={p.pnl >= 0 ? "up" : "down"}>
                    {p.pnl.toFixed(2)} ({p.pnl_pct >= 0 ? "+" : ""}
                    {(p.pnl_pct * 100).toFixed(2)}%)
                  </td>
                  <td>{p.stop_loss_price.toFixed(3)}</td>
                </tr>
              ))}
              {positions.length === 0 && (
                <tr>
                  <td colSpan={7} className="empty">
                    暂无持仓
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="card">
          <h3>净值曲线</h3>
          <EChart option={equityOption} height={260} />
        </div>
      </div>

      <div className="card">
        <h3>成交记录</h3>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>信号</th>
              <th>标的</th>
              <th>方向</th>
              <th>价格</th>
              <th>数量</th>
              <th>费用</th>
              <th>状态</th>
              <th>时间</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <td>{o.id}</td>
                <td>{o.signal_id ?? "—"}</td>
                <td>{o.symbol}</td>
                <td className={o.side === "buy" ? "up" : "down"}>{o.side === "buy" ? "买入" : "卖出"}</td>
                <td>{o.price.toFixed(4)}</td>
                <td>{o.qty}</td>
                <td>{o.fee.toFixed(2)}</td>
                <td>{o.status}</td>
                <td>{o.created_at.slice(0, 19).replace("T", " ")}</td>
              </tr>
            ))}
            {orders.length === 0 && (
              <tr>
                <td colSpan={9} className="empty">
                  暂无成交
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>最近通知</h3>
        <ul className="notify-list">
          {notifications.slice(0, 10).map((n) => (
            <li key={n.id}>
              <span className={`level ${n.level}`}>{n.level}</span>
              <b>{n.title}</b>
              <span className="n-body">{n.body}</span>
              <small>{n.created_at.slice(0, 19).replace("T", " ")}</small>
            </li>
          ))}
          {notifications.length === 0 && <li className="empty">暂无通知</li>}
        </ul>
      </div>

      {confirmReset && (
        <div className="modal-overlay" onClick={() => setConfirmReset(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>重置模拟盘账户？</h3>
            <p className="modal-warn">将清空持仓、成交记录与净值历史，账户恢复到初始资金（默认 ¥1000）。</p>
            <div className="modal-btns">
              <button onClick={() => setConfirmReset(false)}>取消</button>
              <button
                className="danger"
                onClick={() => {
                  void resetPaper(mode);
                  setConfirmReset(false);
                }}
              >
                确认重置
              </button>
            </div>
          </div>
        </div>
      )}

      {liveAction && (
        <div className="modal-overlay" onClick={() => setLiveAction(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>确认在真实交易（实盘）中{liveAction.decision === "confirm" ? "确认" : "拒绝"}此信号？</h3>
            <p className="modal-warn">这是真实交易通道（当前为占位演示），操作将记录到实盘订单并不可撤销。请再次确认。</p>
            <div className="modal-btns">
              <button onClick={() => setLiveAction(null)}>取消</button>
              <button
                className="danger"
                onClick={() => {
                  void confirm(liveAction.id, liveAction.decision, "live");
                  setLiveAction(null);
                }}
              >
                确认执行
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
