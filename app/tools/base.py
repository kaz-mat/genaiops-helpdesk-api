"""道具（ツール）の共通の部品: 道具の定義・実行するときに渡すもの・実行する関数"""
import inspect
import logging
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from app.llm.base import ToolCall
from app.models import User
from app.telemetry import tracer

logger = logging.getLogger("app.tools")


@dataclass
class ToolSpec:
    name: str                  # LLM に見せる名前
    description: str           # 何をする道具か（LLM はこれを読んで、使うかどうかを決める）
    args: type[BaseModel]      # 引数の形（名前・型・説明）。LLM に見せ、実行の前のチェックにも使う
    func: Callable             # 実際に動く関数
    progress: str = "処理しています…"   # 途中経過として利用者に見せる文
    writes: bool = False       # 何かを変える道具か（登録など）。読むだけの道具は False


@dataclass
class ToolContext:
    """道具を実行するときに、アプリの側から渡すもの（LLM には見せない・決めさせない）"""
    user: User
    session: Session
    llm: object = None
    writes_done: int = 0


def args_error(e: ValidationError) -> dict:
    """引数の誤りを、LLM が読んで言い直せる言葉にする"""
    problems = []
    for err in e.errors():
        name = ".".join(str(x) for x in err["loc"])
        if err["type"].startswith("date"):
            problems.append(f"{name}: 日付の形式が正しくありません（例：2026-10-07）")
        else:
            msg = err["msg"].removeprefix("Value error, ")     # 自分で書いたチェックの文は、そのまま見せる
            problems.append(f"{name}: {msg}" if name else msg)
    return {"error": "引数が正しくありません", "problems": problems}


async def run_tool(call: ToolCall, tools: dict[str, ToolSpec], ctx: ToolContext) -> dict:
    """道具の実行を、1つの span として記録する（自分で回すツール呼び出しは、自動では記録されない）"""
    with tracer.start_as_current_span(f"execute_tool {call.name}") as span:
        span.set_attribute("gen_ai.operation.name", "execute_tool")
        span.set_attribute("gen_ai.tool.name", call.name)
        result = await _run_tool(call, tools, ctx)
        if "error" in result:
            span.set_attribute("tool.error", result["error"])
        return result


async def _run_tool(call: ToolCall, tools: dict[str, ToolSpec], ctx: ToolContext) -> dict:
    """提案された道具を、チェックしてから実行する。失敗しても例外にせず、結果として返す"""
    spec = tools.get(call.name)
    if spec is None:                                   # 表に無い名前は実行しない
        return {"error": f"{call.name} という道具はありません"}
    try:
        args = spec.args.model_validate(call.args)     # ① 引数をチェック（LLM の提案はうのみにしない）
    except ValidationError as e:
        return args_error(e)
    if spec.writes and ctx.writes_done >= 1:           # ② 何かを変える道具は、1回の相談で1回まで
        return {"error": "登録などの操作は、1回の相談につき1回までです"}
    try:
        result = spec.func(**args.model_dump(), ctx=ctx)   # ③ 実行（本人の情報は ctx で渡す）
        if inspect.isawaitable(result):
            result = await result
    except Exception:
        logger.exception("道具の実行に失敗しました: %s", call.name)
        # 内部の詳しい中身（データベースのエラーなど）は、LLM にも利用者にも見せない
        return {"error": "道具の実行に失敗しました。時間をおいて試すか、担当者にお問い合わせください"}
    if spec.writes:
        ctx.writes_done += 1
    return result
