"""Default parameters, ETF pool, and sentiment weights shared by seed scripts and services."""

DEFAULT_POOL = [
    {"symbol": "510300", "name": "沪深300ETF", "category": "宽基"},
    {"symbol": "510500", "name": "中证500ETF", "category": "宽基"},
    {"symbol": "159915", "name": "创业板ETF", "category": "成长"},
    {"symbol": "588000", "name": "科创50ETF", "category": "成长"},
    {"symbol": "512890", "name": "红利低波ETF", "category": "防守"},
    {"symbol": "518880", "name": "黄金ETF", "category": "另类"},
    {"symbol": "511010", "name": "国债ETF", "category": "债券"},
    {"symbol": "513100", "name": "纳指ETF", "category": "跨境"},
]

# Keywords used to tag global news articles to a specific pool ETF.
ETF_KEYWORDS: dict[str, list[str]] = {
    "510300": ["沪深300", "510300", "300etf"],
    "510500": ["中证500", "510500", "500etf"],
    "159915": ["创业板", "创业板指", "159915"],
    "588000": ["科创50", "科创板", "588000"],
    "512890": ["红利低波", "红利", "高股息", "512890"],
    "518880": ["黄金", "金价", "现货黄金", "黄金etf", "上海金", "518880"],
    "511010": ["国债", "国债etf", "利率债", "511010"],
    "513100": ["纳指", "纳斯达克", "纳指etf", "513100"],
}

DEFAULT_PARAMS: dict[str, dict[str, object]] = {
    "strategy": {
        "momentum_fast": 20,
        "momentum_slow": 60,
        "trend_ma": 20,
        "trend_ma_long": 60,
        "market_trend_ma": 20,
        "top_n": 2,
        "max_holdings": 2,
        "buffer_rank": 3,
        "allow_short": False,
        # Main cost scenario: common ETF commission schedule (0.5 bps, no
        # minimum). Conservative (5 yuan minimum) remains a stress scenario.
        "fee_scenario": "optimistic",
        "commission_rate": 0.00005,
        "min_commission": 5.0,
        "slippage": 0.001,
        "lot_size": 100,
        "risk_enabled": True,
    },
    "risk": {
        "max_position_pct": 0.60,
        "stop_loss_pct": 0.08,
        "circuit_breaker_pct": 0.15,
        "max_holdings": 2,
    },
    "data": {
        "source": "akshare",
        "daily_period": "1d",
        "minute_periods": [1, 5, 15, 30, 60],
        "retry": 3,
        "timeout": 20,
        "minute_build_enabled": True,
    },
    "sentiment": {
        "news_weight": 0.40,
        "structure_weight": 0.40,
        "heat_weight": 0.20,
        "extreme_high": 75.0,
        "extreme_low": 25.0,
    },
}
