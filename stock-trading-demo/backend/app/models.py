from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Account(Base):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cash_balance: Mapped[float] = mapped_column(Float, nullable=False)


class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, default="")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_price: Mapped[float] = mapped_column(Float, nullable=False)


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker: Mapped[str] = mapped_column(String, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, default="")
    side: Mapped[str] = mapped_column(String, nullable=False)  # "buy" / "sell"
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WatchlistItem(Base):
    __tablename__ = "watchlist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PriceCache(Base):
    """yfinance の取得結果キャッシュ。通信エラー時のフォールバックにも使う。"""

    __tablename__ = "price_cache"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    price: Mapped[float] = mapped_column(Float, nullable=False)
    prev_close: Mapped[float] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String, default="JPY")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------- ヒストリカル・リプレイ用 ----------

class SimSession(Base):
    """過去株価リプレイのセッション。

    仮想時計はバックグラウンドで進めず「基準点＋速度」から都度計算する。
      cursor = anchor_cursor + (実時刻 - anchor_real_at) / seconds_per_day
    cursor は開始日〜終了日の「営業日（月〜金）」を 0 始まりで数えたインデックス。
    一時停止・速度変更のたびに基準点を打ち直すだけなので、
    サーバーを再起動しても状態が壊れない。
    """

    __tablename__ = "sim_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    # "paused" / "running" / "finished"
    status: Mapped[str] = mapped_column(String, default="paused", nullable=False)
    # アクティブなセッションは同時に1つだけ（0件ならリアルタイムモード）
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    start_date: Mapped[str] = mapped_column(String, nullable=False)  # "YYYY-MM-DD"
    end_date: Mapped[str] = mapped_column(String, nullable=False)

    seconds_per_day: Mapped[float] = mapped_column(Float, nullable=False)
    anchor_real_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    anchor_cursor: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    initial_cash: Mapped[float] = mapped_column(Float, nullable=False)
    cash_balance: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PriceBar(Base):
    """日足バー。セッション作成時／銘柄の初回参照時に一括ダウンロードして保存する。

    以降はここを引くだけなので、何倍速で再生しても yfinance へのアクセスは発生しない。
    """

    __tablename__ = "price_bars"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[str] = mapped_column(String, primary_key=True)  # "YYYY-MM-DD"
    open: Mapped[float] = mapped_column(Float, nullable=True)
    high: Mapped[float] = mapped_column(Float, nullable=True)
    low: Mapped[float] = mapped_column(Float, nullable=True)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=True)


class BarSeries(Base):
    """price_bars にどの銘柄をどの期間ぶん保存済みか（＋銘柄名・通貨）。"""

    __tablename__ = "bar_series"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    currency: Mapped[str] = mapped_column(String, default="JPY")
    covered_from: Mapped[str] = mapped_column(String, nullable=False)
    covered_to: Mapped[str] = mapped_column(String, nullable=False)
    first_bar_date: Mapped[str] = mapped_column(String, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimHolding(Base):
    """リプレイセッション内の保有銘柄（リアルタイムモードの holdings とは分離）。"""

    __tablename__ = "sim_holdings"
    __table_args__ = (UniqueConstraint("session_id", "ticker", name="uq_sim_holding"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, default="")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_price: Mapped[float] = mapped_column(Float, nullable=False)


class SimTrade(Base):
    """リプレイセッション内の取引履歴。executed_at は仮想時刻。"""

    __tablename__ = "sim_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    ticker: Mapped[str] = mapped_column(String, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String, default="")
    side: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    real_executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
