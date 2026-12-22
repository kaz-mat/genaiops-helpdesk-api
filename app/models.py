"""データの形（スキーマ）とテーブルの定義"""
from datetime import datetime, timezone
from typing import Literal

from pydantic import EmailStr
from pgvector.sqlalchemy import Vector
from sqlalchemy import Index
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    """いまの日時（タイムゾーンつき。SQLModel はタイムゾーンのない日時を保存できない）"""
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- ユーザー
class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=254)
    password_hash: str                     # パスワードそのものは保存しない
    created_at: datetime = Field(default_factory=utc_now)


class UserCreate(SQLModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserRead(SQLModel):
    """出力用（password_hash は返さない）"""
    id: int
    email: str
    created_at: datetime


class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# ---------------------------------------------------------------- 会話
class ConversationBase(SQLModel):
    title: str = Field(min_length=1, max_length=100)
    category: str = "その他"


class Conversation(ConversationBase, table=True):
    """会話のテーブル"""
    id: int | None = Field(default=None, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="user.id", index=True)  # 持ち主
    created_at: datetime = Field(default_factory=utc_now)


class ConversationCreate(ConversationBase):
    """作成用（利用者が送ってよいのは title と category だけ）"""


class ConversationRead(ConversationBase):
    """出力用（番号と作成日時を加えて返す）"""
    id: int
    created_at: datetime


class ConversationUpdate(SQLModel):
    """更新用（どちらも省略してよい。送られた項目だけ書き換える）"""
    title: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = None


# ---------------------------------------------------------------- メッセージ
class Message(SQLModel, table=True):
    """メッセージのテーブル（conversation_id で会話とつなぐ）"""
    id: int | None = Field(default=None, primary_key=True)
    conversation_id: int = Field(foreign_key="conversation.id", index=True)
    role: str = "user"
    content: str
    created_at: datetime = Field(default_factory=utc_now)


class MessageCreate(SQLModel):
    content: str = Field(min_length=1, max_length=2000)


class MessageRead(SQLModel):
    id: int
    conversation_id: int
    role: str
    content: str
    created_at: datetime


# ---------------------------------------------------------------- 利用量の記録
class UsageLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=utc_now, index=True)
    endpoint: str                          # どの窓口か（/chat など）
    model: str                             # どのモデルか
    input_tokens: int = 0                  # 送ったトークン
    output_tokens: int = 0                 # 返ってきたトークン
    thinking_tokens: int = 0               # 考えるトークン
    cached_tokens: int = 0                 # キャッシュから読んだトークン（input_tokens の内数）
    cost_usd: float = 0.0                  # 費用（ドル。料金表から計算）


class UsageSummary(SQLModel):
    requests_today: int
    tokens_today: int
    cost_today_usd: float
    daily_token_limit: int
    daily_cost_limit_usd: float
    rate_per_minute: int


class DailyCost(SQLModel):
    """利用者ごと・日ごとの集計の1行"""
    date: str                    # 日本時間の日付
    email: str
    requests: int
    tokens: int
    cost_usd: float


# ---------------------------------------------------------------- 資料とチャンク
class Document(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)     # 入れた人
    filename: str = Field(max_length=200)
    status: str = "processing"            # processing（処理中）/ ready（準備完了）/ failed（失敗）
    error_message: str | None = None      # 失敗したときの理由
    chunk_count: int = 0
    size_bytes: int | None = None         # 資料の大きさ（バイト）
    content: bytes | None = None          # アップロードされた中身（ワーカーがここから読む）
    created_at: datetime = Field(default_factory=utc_now)


class DocumentRead(SQLModel):
    id: int
    filename: str
    status: str
    error_message: str | None
    chunk_count: int
    size_bytes: int | None
    created_at: datetime


class Chunk(SQLModel, table=True):
    # 近い順の検索を速くする HNSW のインデックス（コサイン距離用）
    __table_args__ = (Index("ix_chunk_embedding_hnsw", "embedding", postgresql_using="hnsw",
                            postgresql_ops={"embedding": "vector_cosine_ops"}),)
    id: int | None = Field(default=None, primary_key=True)
    document_id: int = Field(foreign_key="document.id", index=True)
    idx: int                                                     # 資料の中で何番目か
    text: str
    embedding: list[float] = Field(sa_type=Vector(768))          # 埋め込み（768個の数値。pgvector の vector 型）


class AskRequest(SQLModel):
    question: str = Field(min_length=1, max_length=500)
    document_id: int | None = None       # 1つの資料の中だけで探すときに指定する（省略するとすべての資料）


class Source(SQLModel):
    document: str        # 資料の名前
    text: str            # チャンクの本文の先頭部分
    score: float         # 近さ（1に近いほど似ている）


class AskResponse(SQLModel):
    answer: str
    sources: list[Source]


# ---------------------------------------------------------------- 問い合わせ
Category = Literal["PC", "アカウント", "その他"]
Urgency = Literal["低", "中", "高"]


class Ticket(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)     # 登録した人（LLM には決めさせない）
    category: str
    urgency: str = "中"
    summary: str = Field(max_length=200)                         # 困りごとの要約
    detail: str = Field(default="", max_length=2000)            # 元の文章
    status: str = "受付"                                         # 受付 / 対応中 / 完了
    created_at: datetime = Field(default_factory=utc_now)


class TicketRead(SQLModel):
    id: int
    category: str
    urgency: str
    summary: str
    detail: str
    status: str
    created_at: datetime


class TicketCreate(SQLModel):
    text: str = Field(min_length=1, max_length=2000)            # 困りごとを自由に書いた文章


class TicketClassification(SQLModel):
    """構造化出力で受け取る形（選べる値を Literal で限る）"""
    category: Category = Field(description="PC: パソコン・周辺機器 / アカウント: ログイン・パスワード / その他")
    urgency: Urgency = Field(description="高: 仕事が止まっている / 中: 困っているが仕事はできる / 低: 急がない")
    summary: str = Field(description="困りごとを30文字くらいで要約した文")


class AssistantRequest(SQLModel):
    message: str = Field(min_length=1, max_length=2000)


class Step(SQLModel):
    """エージェントが道具を使った記録（どの道具を、どの引数で使い、何が返ったか）"""
    tool: str
    args: dict
    result: dict


class AssistantResponse(SQLModel):
    answer: str
    steps: list[Step]
