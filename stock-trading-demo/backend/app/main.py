"""株トレードデモアプリ バックエンド。

学習用の完全ローカルデモです。実際の証券会社との連携は行いません。
株価データは yfinance（Yahoo Finance）から取得します。
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .config import CORS_ORIGINS, INITIAL_CASH
from .database import Base, SessionLocal, engine
from .models import Account
from .routers import portfolio, simulation, stocks, trades, watchlist

app = FastAPI(
    title="株トレードデモAPI",
    description="学習用の株取引シミュレーションAPI（完全ローカル・実取引なし）",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(stocks.router)
app.include_router(trades.router)
app.include_router(portfolio.router)
app.include_router(watchlist.router)
app.include_router(simulation.router)


@app.on_event("startup")
def init_db():
    Base.metadata.create_all(bind=engine)
    # 口座レコードが無ければ初期資金で作成
    with SessionLocal() as db:
        if db.scalar(select(Account).limit(1)) is None:
            db.add(Account(cash_balance=INITIAL_CASH))
            db.commit()


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
