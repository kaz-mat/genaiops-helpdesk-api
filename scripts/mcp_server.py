"""（補足・任意）営業日の計算の道具を、MCP サーバーとして公開する例
使い方: MCP に対応した AI のアプリの設定に、次のコマンドを登録する（登録の方法はアプリごとに違う）
    uv run --with "mcp==2.2.0" python scripts/mcp_server.py
・MCP の Python SDK は変化が速い（2.x で FastMCP が MCPServer に名前が変わった）。最新の書き方は公式を確認する
・ここでは読むだけの道具（営業日の計算）だけを公開する。登録などの「何かを変える道具」は、認証と権限の仕組みを用意してから
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # helpdesk-api の app を読み込めるように

from mcp.server.mcpserver import MCPServer

from app.tools.calendar import add_business_days as calc

server = MCPServer(name="mirai-helpdesk-calendar",
                   instructions="みらい商事の営業日（土日と12月29日〜1月3日は休み）を計算する道具です。")


@server.tool()
def add_business_days(start: str, days: int) -> dict:
    """start の日（2026-10-07 の形）から、営業日を days 日進めた日付を返す（start の日は数えない）"""
    return calc(date.fromisoformat(start), days, ctx=None)


if __name__ == "__main__":
    server.run()          # 標準入出力（stdio）で、AI のアプリとやり取りする
