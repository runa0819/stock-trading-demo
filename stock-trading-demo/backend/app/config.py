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
