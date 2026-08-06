import { useEffect, useState } from "react";
import { useParamsStore } from "../stores/useParamsStore";

const GROUP_LABELS: Record<string, string> = {
  strategy: "策略参数",
  risk: "风控参数",
  data: "数据参数",
  sentiment: "情绪权重",
};

const KEY_LABELS: Record<string, string> = {
  momentum_fast: "快动量窗口(日)",
  momentum_slow: "慢动量窗口(日)",
  trend_ma: "趋势均线(日)",
  trend_ma_long: "长期均线(日)",
  market_trend_ma: "大盘均线(日)",
  top_n: "持仓数量",
  max_holdings: "最大持仓数",
  buffer_rank: "调仓缓冲排名",
  fee_scenario: "成本场景",
  commission_rate: "佣金率",
  min_commission: "最低佣金(元)",
  slippage: "滑点",
  lot_size: "每手份数",
  max_position_pct: "单只仓位上限",
  stop_loss_pct: "单只止损",
  circuit_breaker_pct: "账户熔断",
  source: "数据源",
  retry: "重试次数",
  timeout: "超时(秒)",
  minute_build_enabled: "分钟线累积",
  news_weight: "新闻权重",
  structure_weight: "结构权重",
  heat_weight: "热度权重",
  extreme_high: "极端乐观阈值",
  extreme_low: "极端悲观阈值",
};

export default function ParamsPage() {
  const { groups, version, saving, usingMock, lastMessage, load, updateGroup, save, reset, applyPreset } = useParamsStore();
  const [toast, setToast] = useState("");

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (lastMessage) {
      setToast(lastMessage);
      const t = setTimeout(() => setToast(""), 4000);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [lastMessage]);

  const handleSave = async () => {
    const ok = await save();
    if (ok) setToast("已保存，参数将在下次信号计算时生效");
  };

  return (
    <div className="page">
      <div className="page-header">
        <h2>参数面板</h2>
        {usingMock && <span className="badge">Mock 数据</span>}
        <span className="ver">版本 v{version}</span>
      </div>
      <div className="toolbar">
        <span>预设：</span>
        {(["保守", "均衡", "激进"] as const).map((p) => (
          <button key={p} onClick={() => applyPreset(p)}>
            {p}
          </button>
        ))}
        <button onClick={() => void reset()}>恢复默认</button>
        <button className="primary" onClick={() => void handleSave()} disabled={saving}>
          {saving ? "保存中…" : "保存到后端"}
        </button>
      </div>
      {toast && <div className="toast">{toast}</div>}
      <div className="grid-2">
        {Object.entries(groups).map(([group, items]) => (
          <div className="card" key={group}>
            <h3>{GROUP_LABELS[group] ?? group}</h3>
            <div className="form">
              {Object.entries(items).map(([key, value]) => (
                <label className="field" key={key}>
                  <span>{KEY_LABELS[key] ?? key}</span>
                  <ParamInput group={group} itemKey={key} value={value as number | string | boolean} onChange={(v) => updateGroup(group, key, v)} />
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>
      <p className="hint">参数修改后点击"保存到后端"；风控参数实时校验（0 &lt; 单只仓位 ≤ 100%）。</p>
    </div>
  );
}

function ParamInput({
  group,
  itemKey,
  value,
  onChange,
}: {
  group: string;
  itemKey: string;
  value: number | string | boolean;
  onChange: (v: number | string | boolean) => void;
}) {
  if (typeof value === "boolean") {
    return <input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} />;
  }
  if (itemKey === "fee_scenario") {
    return (
      <select value={String(value)} onChange={(e) => onChange(e.target.value)}>
        <option value="conservative">保守（万0.5+最低5元）</option>
        <option value="optimistic">乐观（万0.5无最低）</option>
      </select>
    );
  }
  if (itemKey === "source") {
    return (
      <select value={String(value)} onChange={(e) => onChange(e.target.value)}>
        <option value="akshare">akshare</option>
        <option value="eastmoney">东方财富直连</option>
      </select>
    );
  }
  const numeric = typeof value === "number";
  const step = numeric && itemKey.includes("pct") ? 0.01 : itemKey === "commission_rate" ? 0.00001 : itemKey === "slippage" ? 0.001 : 1;
  return (
    <input
      type="number"
      step={step}
      value={value as number}
      onChange={(e) => onChange(parseFloat(e.target.value) || 0)}
    />
  );
}

