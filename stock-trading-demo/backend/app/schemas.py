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
    as_of: str | None = None             # リプレイモード時の仮想日 "YYYY-MM-DD"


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


# ---------- ヒストリカル・リプレイ ----------

class SimCreateRequest(BaseModel):
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    seconds_per_day: float = Field(gt=0, le=3600)
    initial_cash: float | None = Field(default=None, gt=0)
    tickers: list[str] = Field(default_factory=list, max_length=20)
    name: str = ""


class SimSpeedRequest(BaseModel):
    seconds_per_day: float = Field(gt=0, le=3600)


class SimStepRequest(BaseModel):
    days: int = Field(default=1, ge=-5000, le=5000)


class SimSeekRequest(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class SimState(BaseModel):
    active: bool
    id: int | None = None
    name: str = ""
    status: str | None = None            # paused / running / finished
    start_date: str | None = None
    end_date: str | None = None
    virtual_date: str | None = None      # 仮想時点の日付
    day_index: int | None = None         # 0 始まりの営業日インデックス
    total_days: int | None = None
    progress: float | None = None        # 0.0 - 1.0
    seconds_per_day: float | None = None
    initial_cash: float | None = None
    cash_balance: float | None = None


class SimSessionSummary(BaseModel):
    id: int
    name: str
    status: str
    is_active: bool
    start_date: str
    end_date: str
    virtual_date: str
    day_index: int
    total_days: int
    seconds_per_day: float
    initial_cash: float
    cash_balance: float
    created_at: datetime
