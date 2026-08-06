import { useEffect, useMemo } from "react";
import EChart from "../components/EChart";
import { useSignalsStore } from "../stores/useSignalsStore";

export default function SignalsPage() {
  const { signals, positions, orders, equity, risk, notifications, loading, usingMock, fetchAll, confirm } = useSignalsStore();

  useEffect(() => {
    void fetchAll();
    const timer = setInterval(() => void fetchAll(), 30000);
    return () => clearInterval(timer);
  }, [fetchAll]);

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
    <div className="page">
      <div className="page-header">
        <h2>信号与模拟盘</h2>
        {usingMock && <span className="badge">Mock 数据</span>}
        {loading && <span className="loading">加载中…</span>}
      </div>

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
                <button className="primary" onClick={() => void confirm(s.id, "confirm")}>
                  确认
                </button>
                <button className="danger" onClick={() => void confirm(s.id, "reject")}>
                  拒绝
                </button>
              </div>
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
    </div>
  );
}

