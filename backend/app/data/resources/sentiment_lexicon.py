"""Compact Chinese financial sentiment lexicon for P0 dictionary scoring.

P1 upgrade path: FinBERT-Chinese (yiyanghkust/finbert-tone-chinese) with
SnowNLP/dictionary fallback (see DATA_BACKEND_RESEARCH report).
"""

POSITIVE_WORDS = {
    "上涨", "大涨", "涨停", "新高", "突破", "增长", "盈利", "净利", "超预期",
    "利好", "看多", "买入", "增持", "加仓", "回购", "分红", "获批", "中标",
    "扩张", "提速", "复苏", "反弹", "回升", "放量", "强势", "活跃", "创纪录",
    "扭亏", "预增", "翻倍", "溢价", "低估值", "政策支持", "降准", "降息",
    "北向资金流入", "外资流入", "净流入", "改善", "增长强劲", "领先",
}

NEGATIVE_WORDS = {
    "下跌", "大跌", "跌停", "新低", "跌破", "亏损", "净亏", "低于预期",
    "利空", "看空", "卖出", "减持", "清仓", "违规", "处罚", "调查", "诉讼",
    "退市", "风险", "警示", "下调", "评级下调", "抛售", "恐慌", "萎缩",
    "恶化", "回落", "缩量", "疲软", "低迷", "爆雷", "违约", "冻结", "st",
    "高估值", "泡沫", "监管", "整改", "暂停", "撤回", "净流出", "北向资金流出",
    "外资流出", "避险", "衰退", "承压", "下行",
}


def score_text(text: str) -> tuple[int, int]:
    """Count positive / negative lexicon hits in text."""
    if not text:
        return 0, 0
    lowered = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in lowered)
    neg = sum(1 for w in NEGATIVE_WORDS if w in lowered)
    return pos, neg

