"""設定（環境変数から読む。開発中は .env に書いておく）"""
import os

from dotenv import load_dotenv

load_dotenv()   # .env を読み、環境変数に入れる（すでにある環境変数は上書きしない）

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///helpdesk.db")  # データベースの場所
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "gemini")          # gemini / openai / anthropic
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-3.5-flash-lite")  # 最新のモデル名は Gemini API のドキュメントで確認

# ---------------------------------------------------------------- ログイン・利用制限
JWT_SECRET = os.environ.get("JWT_SECRET", "")                           # トークンの署名の鍵（必須）
TOKEN_EXPIRE_MINUTES = int(os.environ.get("TOKEN_EXPIRE_MINUTES", "60"))  # トークンの有効期限（分）
HISTORY_TURNS = int(os.environ.get("HISTORY_TURNS", "10"))              # AI に送る履歴（直近の往復の数）
RATE_PER_MINUTE = int(os.environ.get("RATE_PER_MINUTE", "10"))          # 1人1分あたりの回数
DAILY_TOKEN_LIMIT = int(os.environ.get("DAILY_TOKEN_LIMIT", "20000"))   # 1人1日あたりのトークン
DAILY_COST_LIMIT_USD = float(os.environ.get("DAILY_COST_LIMIT_USD", "0.05"))  # 1人1日あたりの費用（ドル）

# ---------------------------------------------------------------- RAG
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "400"))        # チャンクの最大の文字数
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "50"))   # 長い節を区切るとき、前後に重ねる文字数
TOP_K = int(os.environ.get("TOP_K", "4"))                    # 質問に近いチャンクを何件渡すか
MIN_SCORE = float(os.environ.get("MIN_SCORE", "0.66"))       # これより遠ければ「見つからない」と返す
MAX_UPLOAD_BYTES = 1_000_000                                 # アップロードできる大きさ（1MB）

# ---------------------------------------------------------------- エージェント
MAX_STEPS = int(os.environ.get("MAX_STEPS", "5"))            # 道具を使う回数の上限（終わらないループを防ぐ）

# ---------------------------------------------------------------- 公開
# ブラウザの画面から API を呼ぶときに許す、画面の置き場所（カンマ区切り。空なら許さない）
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
