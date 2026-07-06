from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------- 株価 ----------

class StockPrice(BaseModel):
    ticker: str
    name: str
    price: float
    prev_close: float | None = None
    change: float | None = None          # 前日比（金額）
    change_percent: float | None = None  # 前日比（%）
    currency: str = "JPY"
    is_cached: bool = False              # yfinance障害等でキャッシュ値を返した場合 True
    fetched_at: datetime


class HistoryPoint(BaseModel):
    date: str
    close: float


class StockHistory(BaseModel):
    ticker: str
    name: str
    period: str
    currency: str = "JPY"
    points: list[HistoryPoint]


# ---------- 売買 ----------

class TradeRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=20)
    side: Literal["buy", "sell"]
    quantity: int = Field(gt=0)


class TradeResponse(BaseModel):
    trade_id: int
    ticker: str
    name: str
    side: str
    quantity: int
    price: float
    total: float
    cash_balance: float
    executed_at: datetime


class TradeHistoryItem(BaseModel):
    id: int
    ticker: str
    name: str
    side: str
    quantity: int
    price: float
    total: float
    executed_at: datetime


# ---------- ポートフォリオ ----------

class HoldingItem(BaseModel):
    ticker: str
    name: str
    quantity: int
    avg_price: float
    current_price: float | None = None
    market_value: float | None = None
    profit_loss: float | None = None
    profit_loss_percent: float | None = None
    currency: str = "JPY"
    is_cached: bool = False


class PortfolioResponse(BaseModel):
    cash_balance: float
    total_market_value: float
    total_assets: float
    total_profit_loss: float
    holdings: list[HoldingItem]


class AccountResponse(BaseModel):
    cash_balance: float
    initial_cash: float


# ---------- ウォッチリスト ----------

class WatchlistAddRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=20)


class WatchlistItemResponse(BaseModel):
    ticker: str
    name: str
    price: float | None = None
    change: float | None = None
    change_percent: float | None = None
    currency: str = "JPY"
    is_cached: bool = False
    created_at: datetime


class StatusResponse(BaseModel):
    status: str
    detail: str | None = None
