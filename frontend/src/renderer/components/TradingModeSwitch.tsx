import { useState } from "react";
import { useTradingModeStore } from "../stores/useTradingModeStore";
import type { TradingMode } from "../../shared/types";

const MODES: { value: TradingMode; label: string; title: string }[] = [
  { value: "paper", label: "Mock 交易", title: "Mock 交易 = 模拟盘（虚拟资金，真实后端）" },
  { value: "live", label: "真实交易", title: "真实交易 = 实盘（真实下单，需 LIVE_ENABLED）" },
];

export default function TradingModeSwitch() {
  const { mode, available, liveEnabled, setMode } = useTradingModeStore();
  const [confirmLive, setConfirmLive] = useState(false);

  const liveAvailable = available.includes("live") && liveEnabled;

  const select = (next: TradingMode) => {
    if (next === mode) return;
    if (next === "live" && !liveAvailable) return;
    if (next === "live") {
      setConfirmLive(true);
      return;
    }
    setMode("paper");
  };

  const badgeClass = `mode-badge ${mode}${liveAvailable ? "" : " disabled"}`;
  const badgeLabel = mode === "live" ? "实盘（真实）" : "模拟盘（Mock）";

  return (
    <div className="mode-area">
      <div className={badgeClass}>{badgeLabel}</div>
      <div className="mode-switch">
        {MODES.map((m) => {
          const disabled = m.value === "live" && !liveAvailable;
          return (
            <button
              key={m.value}
              type="button"
              className={`${mode === m.value ? "on" : ""}${disabled ? " disabled" : ""}`}
              disabled={disabled}
              onClick={() => select(m.value)}
              title={disabled ? "真实交易通道未启用（需后端 LIVE_ENABLED）" : m.title}
            >
              {m.label}
            </button>
          );
        })}
      </div>
      {!liveAvailable && <div className="mode-hint">实盘未启用（需后端 LIVE_ENABLED）</div>}

      {confirmLive && (
        <div className="modal-overlay" onClick={() => setConfirmLive(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>切换到真实交易？</h3>
            <p className="modal-warn">真实交易（实盘）将真实下单，当前实盘通道仅为占位。切换前请确认：</p>
            <ul>
              <li>后端已显式启用 LIVE_ENABLED</li>
              <li>已了解真实资金风险，操作不可撤销</li>
            </ul>
            <div className="modal-btns">
              <button onClick={() => setConfirmLive(false)}>取消</button>
              <button
                className="danger"
                onClick={() => {
                  setMode("live");
                  setConfirmLive(false);
                }}
              >
                确认切换
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
