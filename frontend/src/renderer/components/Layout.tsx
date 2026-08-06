import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { checkHealth } from "../api/client";
import { useTradingModeStore } from "../stores/useTradingModeStore";
import TradingModeSwitch from "./TradingModeSwitch";

const NAV = [
  { to: "/market", label: "行情看板", icon: "📈" },
  { to: "/sentiment", label: "情绪监控", icon: "🧭" },
  { to: "/params", label: "参数面板", icon: "⚙️" },
  { to: "/signals", label: "信号与模拟盘", icon: "🛰️" },
];

export default function Layout() {
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    void useTradingModeStore.getState().refresh();
    let alive = true;
    const tick = async () => {
      const ok = await checkHealth();
      if (alive) setOnline(ok);
    };
    void tick();
    const timer = setInterval(tick, 15000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">量化 ETF</div>
          <div className="brand-sub">低频轮动 · 模拟盘</div>
        </div>
        <TradingModeSwitch />
        <nav>
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}>
              <span>{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className={`conn ${online === false ? "offline" : ""}`}>
          <span className="dot" />
          {online === null ? "连接中…" : online ? "后端已连接" : "后端离线（Mock）"}
        </div>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
