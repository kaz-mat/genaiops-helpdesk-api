from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.auth import check_secret
from app.jobs import qapp
from app.llm.factory import check_provider
from app.routers import (ask, assistant, auth, chat, conversations, documents, hello,
                         tickets)


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_provider()            # 設定の間違いは、起動の時点で知らせる
    check_secret()              # 署名の鍵が無ければ起動しない
    with qapp.open():           # ジョブキューにつなぐ（同期で開く。ジョブを入れるだけなら、これで足りる）
        yield


app = FastAPI(title="社内ヘルプデスク AI アシスタント API", lifespan=lifespan)

# 別の場所に置いたブラウザの画面から呼ぶときだけ、許す相手を指定する（"*" にしない）
if config.ALLOWED_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])


@app.get("/health", tags=["health"])
def health():
    """動いているかの確認用（公開先のサービスが、定期的に呼んで確かめる）"""
    return {"status": "ok"}

app.include_router(hello.router)
app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(ask.router)
app.include_router(tickets.router)    
app.include_router(assistant.router)  
