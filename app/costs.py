"""料金表と、1回の呼び出しの費用の計算
料金は「100万トークンあたりのドル」。変わることがあるので、使う前に公式の料金表で確かめる
（Gemini: https://ai.google.dev/gemini-api/docs/pricing 。下の値は 2026-10-20 時点の有料枠）
"""
from app.llm.base import Usage

PRICES = {
    #  モデル名                  送る   答え（考えるトークンも）  キャッシュから読んだ分
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50, "cached": 0.03},
}


def cost_usd(model: str, usage: Usage) -> float:
    """費用（ドル）＝ 区分ごとのトークン数 × 単価 ÷ 100万。表に無いモデルは 0 を返す"""
    price = PRICES.get(model)
    if price is None:
        return 0.0
    not_cached = usage.input_tokens - usage.cached_tokens        # キャッシュ分は input の内数なので、引いてから掛ける
    return (not_cached * price["input"]
            + usage.cached_tokens * price["cached"]
            + (usage.output_tokens + usage.thinking_tokens) * price["output"]) / 1_000_000
