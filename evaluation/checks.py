"""コードで判定できること（答えが決まっている判定。AI を使わないので、速く・ただで・毎回同じ結果）"""
import re

from app.rag.answer import NOT_FOUND

DONT_KNOW = ("分かりません", "わかりません", "書かれていない", NOT_FOUND)


def found_document(item: dict, sources: list[str], k: int) -> bool | None:
    """検索: 根拠の資料が、上位 k 件の中に入ったか（資料に無い質問は対象外 → None）"""
    if item["document"] is None:
        return None
    return item["document"] in sources[:k]


def says_dont_know(answer: str) -> bool:
    return any(word in answer for word in DONT_KNOW)


def has_citation(answer: str) -> bool:
    """出典の番号（[1] や [1, 2] など）が付いているか（誤り分析で [1, 2] の形を見つけて直した）"""
    return re.search(r"\[\d+(?:,\s*\d+)*\]", answer) is not None


def check_answer(item: dict, answer: str) -> dict:
    """答えのコードの判定。項目ごとに True / False を返す"""
    if item["document"] is None:                      # 資料に無い質問 → 分からないと答えれば合格
        return {"dont_know": says_dont_know(answer)}
    return {"not_dont_know": not says_dont_know(answer),       # 資料にあるのに「分からない」と言っていない
            "citation": has_citation(answer),                   # 出典の番号がある
            "keywords": all(w in answer for w in item["keywords"])}   # 大事な言葉が入っている


def recall_at_k(results: list[dict], k: int) -> float:
    """Recall@k: 根拠の資料が上位 k 件に入った質問の割合（資料に無い質問は数えない）"""
    found = [r["found_document"] for r in results if r["found_document"] is not None]
    return sum(found) / len(found) if found else 0.0
