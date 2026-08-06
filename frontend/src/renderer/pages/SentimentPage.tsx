import { useEffect, useMemo } from "react";
import EChart from "../components/EChart";
import { SENTIMENT_SYMBOLS, useSentimentStore } from "../stores/useSentimentStore";

export default function SentimentPage() {
  const { symbol, points, words, prices, loading, usingMock, setSymbol, fetch } = useSentimentStore();

  useEffect(() => {
    void fetch();
    const timer = setInterval(() => void fetch(), 60000);
    return () => clearInterval(timer);
  }, [fetch]);

  const latest = points.length ? points[points.length - 1] : null;
  const symbolName = SENTIMENT_SYMBOLS.find((s) => s.symbol === symbol)?.name ?? symbol;

  const gaugeOption = useMemo(
    () => ({
      series: [
        {
          type: "gauge",
          min: 0,
          max: 100,
          startAngle: 210,
          endAngle: -30,
          progress: { show: true, width: 14, itemStyle: { color: latest && latest.score >= 75 ? "#e3525b" : latest && latest.score <= 25 ? "#2ebd85" : "#d8a94f" } },
          axisLine: { lineStyle: { width: 14, color: [[1, "#232833"]] } },
          axisLabel: { color: "#9aa4b2", distance: 16 },
          detail: { valueAnimation: true, formatter: "{value}", color: "#e8ecf2", fontSize: 30, offsetCenter: [0, "60%"] },
          data: [{ value: latest?.score ?? 50 }],
          title: { color: "#9aa4b2", offsetCenter: [0, "85%"] },
        },
      ],
    }),
    [latest]
  );

  const areaOption = useMemo(
    () => ({
      tooltip: { trigger: "axis" },
      grid: { left: 40, right: 20, top: 20, bottom: 30 },
      xAxis: { type: "category", data: points.map((p) => p.date), axisLine: { lineStyle: { color: "#2a2f3a" } }, axisLabel: { color: "#9aa4b2" } },
      yAxis: { type: "value", min: 0, max: 100, splitLine: { lineStyle: { color: "#1b1f27" } }, axisLabel: { color: "#9aa4b2" } },
      series: [
        {
          type: "line",
          smooth: true,
          data: points.map((p) => p.score),
          areaStyle: { color: "rgba(216,169,79,0.25)" },
          lineStyle: { color: "#d8a94f", width: 2 },
          symbol: "none",
        },
        { type: "line", data: points.map(() => 75), lineStyle: { color: "#e3525b", type: "dashed" }, symbol: "none" },
        { type: "line", data: points.map(() => 25), lineStyle: { color: "#2ebd85", type: "dashed" }, symbol: "none" },
      ],
    }),
    [points]
  );

  const barOption = useMemo(
    () => ({
      tooltip: { trigger: "axis" },
      legend: { textStyle: { color: "#9aa4b2" } },
      grid: { left: 40, right: 20, top: 30, bottom: 30 },
      xAxis: { type: "category", data: points.map((p) => p.date), axisLabel: { color: "#9aa4b2", rotate: 30 } },
      yAxis: [
        { type: "value", name: "条数", splitLine: { lineStyle: { color: "#1b1f27" } }, axisLabel: { color: "#9aa4b2" } },
        { type: "value", name: "占比", min: 0, max: 1, splitLine: { show: false }, axisLabel: { color: "#9aa4b2" } },
      ],
      series: [
        { name: "新闻条数", type: "bar", data: points.map((p) => p.news_count), itemStyle: { color: "#4f6f8f" }, barWidth: "60%" },
        { name: "正面占比", type: "line", yAxisIndex: 1, data: points.map((p) => p.pos), lineStyle: { color: "#e3525b" } },
        { name: "负面占比", type: "line", yAxisIndex: 1, data: points.map((p) => p.neg), lineStyle: { color: "#2ebd85" } },
      ],
    }),
    [points]
  );

  const wordCloudOption = useMemo(
    () => {
      const colorFor = (s?: string) =>
        s === "positive" ? "#e3525b" : s === "negative" ? "#2ebd85" : "#8a94a3";
      return {
        tooltip: {},
        series: [
          {
            type: "wordCloud",
            shape: "circle",
            width: "90%",
            height: "90%",
            sizeRange: [14, 44],
            rotationRange: [0, 0],
            textStyle: { fontWeight: 600 },
            data: words.map((w) => ({
              name: w.word,
              value: w.value,
              textStyle: { color: colorFor(w.sentiment) },
            })),
          },
        ],
      };
    },
    [words]
  );

  const overlayOption = useMemo(() => {
    const score = points.map((p) => p.score);
    const priceMap = new Map(prices.map((p) => [p.date, p.price]));
    let lastPrice: number | null = null;
    const priceSeries = points.map((p) => {
      const known = priceMap.get(p.date);
      if (known !== undefined) lastPrice = known;
      return lastPrice;
    });
    return {
      tooltip: { trigger: "axis" },
      grid: { left: 40, right: 40, top: 20, bottom: 30 },
      xAxis: { type: "category", data: points.map((p) => p.date), axisLabel: { color: "#9aa4b2" } },
      yAxis: [
        { type: "value", min: 0, max: 100, splitLine: { lineStyle: { color: "#1b1f27" } }, axisLabel: { color: "#9aa4b2" } },
        { type: "value", splitLine: { show: false }, axisLabel: { color: "#9aa4b2" } },
      ],
      series: [
        { name: "综合情绪", type: "line", data: score, smooth: true, lineStyle: { color: "#d8a94f" }, symbol: "none" },
        ...(priceSeries.some((v) => v !== null)
          ? [{ name: `${symbolName} 收盘价`, type: "line", yAxisIndex: 1, data: priceSeries, smooth: true, lineStyle: { color: "#6fb3e0" }, symbol: "none" }]
          : []),
      ],
    };
  }, [points, prices, symbolName]);

  return (
    <div className="page">
      <div className="page-header">
        <h2>情绪监控</h2>
        <select value={symbol} onChange={(e) => setSymbol(e.target.value)}>
          {SENTIMENT_SYMBOLS.map((s) => (
            <option key={s.symbol} value={s.symbol}>
              {s.name}（{s.symbol}）
            </option>
          ))}
        </select>
        {usingMock && <span className="badge">Mock 数据</span>}
        {loading && <span className="loading">加载中…</span>}
      </div>
      {!loading && points.length > 0 && points.length < 2 && (
        <div className="hint">情绪数据自 2026-08-06 起逐日累积，当前仅 {points.length} 天；切换具体标的可查看该 ETF 的情绪快照。</div>
      )}
      <div className="grid-2">
        <div className="card">
          <h3>综合情绪仪表（0-100）· {symbolName}</h3>
          <EChart option={gaugeOption} height={300} />
          {latest && (
            <p className={`extreme ${latest.score >= 75 ? "hot" : latest.score <= 25 ? "cold" : ""}`}>
              {latest.score >= 75 ? "⚠ 极端乐观（>75）" : latest.score <= 25 ? "⚠ 极端悲观（<25）" : "情绪中性区间"}
            </p>
          )}
        </div>
        <div className="card">
          <h3>情绪时间线</h3>
          <EChart option={areaOption} height={300} />
        </div>
        <div className="card">
          <h3>每日新闻条数 / 正负占比</h3>
          <EChart option={barOption} height={300} />
        </div>
        <div className="card">
          <h3>情绪-价格叠加</h3>
          <EChart option={overlayOption} height={300} />
        </div>
      </div>
      <div className="card">
        <h3>热词云（近 7 日新闻词典）</h3>
        {words.length === 0 ? (
          <div className="empty">该标的暂无专属新闻关键词</div>
        ) : (
          <EChart option={wordCloudOption} height={280} />
        )}
        <div className="wordcloud-legend">
          <span><i className="dot up" />正面</span>
          <span><i className="dot down" />负面</span>
          <span><i className="dot neu" />中性</span>
          <em>关键词由 DeepSeek LLM 提取，失败时自动降级为词典法</em>
        </div>
      </div>
    </div>
  );
}
