"""yfinance 連携ロジック。

- 現在値は price_cache テーブルに保存し、TTL 内はキャッシュを返す（API節約）
- yfinance が通信エラー等で失敗した場合は、期限切れでもキャッシュ値を
  is_cached=True で返すフォールバックを行う
"""
import logging
from datetime import datetime, timezone

import yfinance as yf
from sqlalchemy.orm import Session

from ..config import PRICE_CACHE_TTL
from ..models import PriceCache

logger = logging.getLogger(__name__)

VALID_PERIODS = {"1mo": "1mo", "3mo": "3mo", "6mo": "6mo", "1y": "1y"}


class StockNotFoundError(Exception):
    """銘柄が見つからない、かつキャッシュも無い場合"""


class Quote:
    def __init__(self, ticker: str, name: str, price: float,
                 prev_close: float | None, currency: str,
                 fetched_at: datetime, is_cached: bool):
        self.ticker = ticker
        self.name = name
        self.price = price
        self.prev_close = prev_close
        self.currency = currency
        self.fetched_at = fetched_at
        self.is_cached = is_cached

    @property
    def change(self) -> float | None:
        if self.prev_close is None or self.prev_close == 0:
            return None
        return round(self.price - self.prev_close, 4)

    @property
    def change_percent(self) -> float | None:
        if self.prev_close is None or self.prev_close == 0:
            return None
        return round((self.price - self.prev_close) / self.prev_close * 100, 2)


def normalize_ticker(ticker: str) -> str:
    t = ticker.strip().upper()
    # 4桁数字のみなら東証銘柄として .T を補完（例: 7203 -> 7203.T）
    if t.isdigit() and len(t) == 4:
        t = f"{t}.T"
    return t


def _fetch_from_yfinance(ticker: str) -> tuple[str, float, float | None, str]:
    """(name, price, prev_close, currency) を返す。失敗時は例外。"""
    yft = yf.Ticker(ticker)

    price = None
    prev_close = None
    name = ticker
    currency = "USD"

    # fast_info が軽くて確実性が高いのでまず使う
    try:
        fi = yft.fast_info
        price = fi.last_price
        prev_close = fi.previous_close
        currency = (fi.currency or "USD").upper()
    except Exception:
        pass

    if price is None:
        # フォールバック: 直近2日分の履歴から取得
        hist = yft.history(period="5d", interval="1d")
        if hist.empty:
            raise StockNotFoundError(ticker)
        price = float(hist["Close"].iloc[-1])
        if len(hist) >= 2:
            prev_close = float(hist["Close"].iloc[-2])

    # 銘柄名の取得（失敗しても致命的ではない）
    try:
        info = yft.info
        name = info.get("shortName") or info.get("longName") or ticker
        currency = (info.get("currency") or currency).upper()
    except Exception:
        pass

    return name, float(price), (float(prev_close) if prev_close else None), currency


def get_quote(db: Session, ticker: str, force_refresh: bool = False) -> Quote:
    ticker = normalize_ticker(ticker)
    now = datetime.now(timezone.utc)
    cache: PriceCache | None = db.get(PriceCache, ticker)

    # TTL 内のキャッシュはそのまま返す（is_cached=False 扱い＝十分新鮮）
    if cache is not None and not force_refresh:
        fetched = cache.fetched_at
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        if (now - fetched).total_seconds() < PRICE_CACHE_TTL:
            return Quote(ticker, cache.name, cache.price, cache.prev_close,
                         cache.currency, fetched, is_cached=False)

    try:
        name, price, prev_close, currency = _fetch_from_yfinance(ticker)
    except StockNotFoundError:
        raise
    except Exception as e:
        # 通信エラー等: キャッシュがあれば古くても返す
        logger.warning("yfinance fetch failed for %s: %s", ticker, e)
        if cache is not None:
            fetched = cache.fetched_at
            if fetched.tzinfo is None:
                fetched = fetched.replace(tzinfo=timezone.utc)
            return Quote(ticker, cache.name, cache.price, cache.prev_close,
                         cache.currency, fetched, is_cached=True)
        raise StockNotFoundError(ticker) from e

    # キャッシュ更新
    if cache is None:
        cache = PriceCache(ticker=ticker)
        db.add(cache)
    cache.name = name
    cache.price = price
    cache.prev_close = prev_close
    cache.currency = currency
    cache.fetched_at = now
    db.commit()

    return Quote(ticker, name, price, prev_close, currency, now, is_cached=False)


def get_history(db: Session, ticker: str, period: str) -> list[dict]:
    """日足終値の履歴を返す。[{date, close}, ...]"""
    ticker = normalize_ticker(ticker)
    if period not in VALID_PERIODS:
        raise ValueError(f"invalid period: {period}")

    hist = yf.Ticker(ticker).history(period=VALID_PERIODS[period], interval="1d")
    if hist.empty:
        raise StockNotFoundError(ticker)

    return [
        {"date": idx.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 4)}
        for idx, row in hist.iterrows()
    ]
