"""アプリ設定値。環境変数で上書き可能。"""
import os

# 初期資金（円換算ではなく数値としてそのまま扱う。デフォルト100万）
INITIAL_CASH = float(os.environ.get("INITIAL_CASH", 1_000_000))

# 株価キャッシュの有効期限（秒）。この間は yfinance に再問い合わせしない
PRICE_CACHE_TTL = int(os.environ.get("PRICE_CACHE_TTL", 60))

# SQLite ファイルの場所（backend/ 直下）
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "sqlite:///./trading_demo.db",
)

# CORS で許可するフロントエンドのオリジン
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

# ---------- ヒストリカル・リプレイ（過去株価の再生）設定 ----------

# 遡れる最も古い日付。yfinance の日足はこれ以前も取れるが、
# 銘柄によってはデータが無いため下限を設けている
SIM_MIN_DATE = os.environ.get("SIM_MIN_DATE", "1990-01-01")

# 1営業日あたりの実時間（秒）のデフォルト。1.0 なら「1日=1秒」
SIM_DEFAULT_SECONDS_PER_DAY = float(
    os.environ.get("SIM_DEFAULT_SECONDS_PER_DAY", 1.0)
)

# 指定できる速度の下限・上限（秒/営業日）
SIM_MIN_SECONDS_PER_DAY = 0.05   # 最速: 1日=0.05秒
SIM_MAX_SECONDS_PER_DAY = 600.0  # 最遅: 1日=10分
