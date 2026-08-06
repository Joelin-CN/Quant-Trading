import { useEffect, useRef } from "react";
import { createChart, type IChartApi, type ISeriesApi, type CandlestickData, type UTCTimestamp, type BusinessDay } from "lightweight-charts";
import type { Bar } from "../../shared/types";

const BEIJING_TZ = "Asia/Shanghai";
const timeFmt = new Intl.DateTimeFormat("zh-CN", {
  timeZone: BEIJING_TZ,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});
function toEpoch(value: UTCTimestamp | BusinessDay): number {
  if (typeof value === "object") {
    return Date.UTC(value.year, value.month - 1, value.day) / 1000;
  }
  return value;
}

interface Props {
  bars: Bar[];
}

/** TradingView lightweight-charts candlestick chart (Apache-2.0, attribution shown). */
export default function KLineChart({ bars }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: 460,
      layout: { background: { color: "#0f1115" }, textColor: "#9aa4b2" },
      grid: { vertLines: { color: "#1b1f27" }, horzLines: { color: "#1b1f27" } },
      rightPriceScale: { borderColor: "#2a2f3a" },
      timeScale: { borderColor: "#2a2f3a", timeVisible: true },
      crosshair: { mode: 0 },
      localization: {
        timeFormatter: (time: UTCTimestamp | BusinessDay) =>
          timeFmt.format(new Date(toEpoch(time) * 1000)),
      },
    });
    const series = chart.addCandlestickSeries({
      upColor: "#e3525b",
      downColor: "#2ebd85",
      borderVisible: false,
      wickUpColor: "#e3525b",
      wickDownColor: "#2ebd85",
    });
    chartRef.current = chart;
    seriesRef.current = series;
    const onResize = () => {
      if (containerRef.current) chart.applyOptions({ width: containerRef.current.clientWidth });
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!seriesRef.current) return;
    const data: CandlestickData[] = bars.map((b) => ({
      time: Math.floor(new Date(b.datetime).getTime() / 1000) as UTCTimestamp,
      open: b.open,
      high: b.high,
      low: b.low,
      close: b.close,
    }));
    seriesRef.current.setData(data);
    chartRef.current?.timeScale().fitContent();
  }, [bars]);

  return <div ref={containerRef} style={{ width: "100%", height: 460 }} />;
}
