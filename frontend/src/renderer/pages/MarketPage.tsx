import { useEffect } from "react";
import KLineChart from "../components/KLineChart";
import { ETF_POOL, PERIODS, RANGES, useMarketStore } from "../stores/useMarketStore";

export default function MarketPage() {
  const { symbol, period, range, bars, quote, loading, usingMock, setSymbol, setPeriod, setRange, fetchBars } = useMarketStore();

  useEffect(() => {
    void fetchBars();
    // Live refresh: poll every 60s so minute/day views track the latest data.
    const timer = setInterval(() => {
      if (!document.hidden) void fetchBars();
    }, 60000);
    return () => clearInterval(timer);
  }, [fetchBars]);

  return (
    <div className="page">
      <div className="page-header">
        <h2>行情看板</h2>
        {usingMock && <span className="badge">Mock 数据</span>}
      </div>
      <div className="toolbar">
        <select value={symbol} onChange={(e) => setSymbol(e.target.value)}>
          {ETF_POOL.map((e) => (
            <option key={e.symbol} value={e.symbol}>
              {e.symbol} {e.name}
            </option>
          ))}
        </select>
        <div className="seg">
          {PERIODS.map((p) => (
            <button key={p.key} className={period === p.key ? "on" : ""} onClick={() => setPeriod(p.key)}>
              {p.label}
            </button>
          ))}
        </div>
        <div className="seg">
          {RANGES.map((r) => (
            <button key={r.key} className={range === r.key ? "on" : ""} onClick={() => setRange(r.key)}>
              {r.label}
            </button>
          ))}
        </div>
      </div>
      <div className="quote-bar">
        {quote && (
          <>
            <span className="q-name">
              {quote.name} <small>{quote.symbol}</small>
            </span>
            <span className="q-price">{quote.price.toFixed(3)}</span>
            <span className={quote.change_pct >= 0 ? "up" : "down"}>
              {quote.change_pct >= 0 ? "+" : ""}
              {quote.change_pct.toFixed(2)}%
            </span>
            <span className="q-vol">更新 {quote.updated_at}</span>
          </>
        )}
        {loading && <span className="loading">加载中…</span>}
        {!loading && bars.length > 0 && (
          <span className="q-vol">最新K线 {bars[bars.length - 1].datetime.replace("T", " ").slice(0, 16)}（每 60 秒自动刷新）</span>
        )}
      </div>
      <div className="card">
        <KLineChart bars={bars} />
      </div>
      <p className="hint">K 线图表基于 lightweight-charts（Apache-2.0，署名已保留）。分钟线数据需东财接口可达后自动累积。</p>
    </div>
  );
}
