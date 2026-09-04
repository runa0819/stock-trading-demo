"""株価取得ロジック。

2つのモードを透過的に切り替える。

- リアルタイムモード（既定）: yfinance から現在値を取得。price_cache に保存し、
  TTL 内はキャッシュを返す（API節約）。yfinance が通信エラー等で失敗した場合は、
  期限切れでもキャッシュ値を is_cached=True で返すフォールバックを行う。
- リプレイモード: アクティブな SimSession があるとき、その仮想時点の日足終値を
  「現在値」として返す。仮想時点より未来のデータは返さない。

呼び出し側（routers）はモードを意識しなくてよい。
"""
import logging
from datetime import datetime, time, timedelta, timezone

import yfinance as yf
from sqlalchemy.orm import Session

from ..config import PRICE_CACHE_TTL
from ..models import PriceCache
from . import sim_service

logger = logging.getLogger(__name__)

VALID_PERIODS = {"1mo": "1mo", "3mo": "3mo", "6mo": "6mo", "1y": "1y"}

# リプレイモードでチャートに出す遡り日数（暦日）
SIM_LOOKBACK_DAYS = {"1mo": 31, "3mo": 92, "6mo": 183, "1y": 366}


class StockNotFoundError(Exception):
    """銘柄が見つからない、かつキャッシュも無い場合"""

    def __init__(self, ticker: str, message: str | None = None):
        self.ticker = ticker
        self.message = message
        super().__init__(message or ticker)


class Quote:
    def __init__(self, ticker: str, name: str, price: float,
                 prev_close: float | None, currency: str,
                 fetched_at: datetime, is_cached: bool,
                 as_of: str | None = None):
        self.ticker = ticker
        self.name = name
        self.price = price
        self.prev_close = prev_close
        self.currency = currency
        self.fetched_at = fetched_at
        self.is_cached = is_cached
        self.as_of = as_of  # リプレイモードのときの仮想日 "YYYY-MM-DD"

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


def virtual_datetime(d) -> datetime:
    """仮想日を「その日の大引け」の datetime にする。

    06:00 UTC = 15:00 JST。画面は ja-JP のローカル時刻で表示するため、
    日本時間で見たときに日付がずれず、東証の大引け時刻になるよう合わせている。
    """
    return datetime.combine(d, time(6, 0), tzinfo=timezone.utc)


def _sim_quote(db: Session, session, ticker: str) -> Quote:
    """リプレイモードでの現在値（＝仮想時点の日足終値）。"""
    try:
        series, bar, prev, on = sim_service.quote_at(db, session, ticker)
    except sim_service.NoBarYetError as e:
        if e.first_bar_date:
            msg = (f"{ticker} はこの時点ではまだ株価データがありません"
                   f"（最初のデータ: {e.first_bar_date}）")
        else:
            msg = f"銘柄が見つかりません: {ticker}"
        raise StockNotFoundError(ticker, msg) from e
    except Exception as e:
        logger.warning("sim quote failed for %s: %s", ticker, e)
        raise StockNotFoundError(ticker, f"株価データを取得できません: {ticker}") from e

    return Quote(
        ticker=ticker,
        name=series.name or ticker,
        price=round(bar.close, 4),
        prev_close=round(prev.close, 4) if prev is not None else None,
        currency=series.currency or "JPY",
        fetched_at=virtual_datetime(on),
        is_cached=False,
        as_of=bar.date,
    )


def get_quote(db: Session, ticker: str, force_refresh: bool = False) -> Quote:
    ticker = normalize_ticker(ticker)

    session = sim_service.get_active_session(db)
    if session is not None:
        return _sim_quote(db, session, ticker)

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
    """日足終値の履歴を返す。[{date, close}, ...]

    リプレイモードでは仮想時点までで打ち切る（未来を見せない）。
    """
    ticker = normalize_ticker(ticker)
    if period not in VALID_PERIODS:
        raise ValueError(f"invalid period: {period}")

    session = sim_service.get_active_session(db)
    if session is not None:
        on = sim_service.current_date(db, session)
        try:
            sim_service.ensure_session_bars(db, ticker, session)
        except sim_service.NoBarYetError as e:
            raise StockNotFoundError(ticker, f"銘柄が見つかりません: {ticker}") from e
        since = on - timedelta(days=SIM_LOOKBACK_DAYS[period])
        bars = sim_service.bars_up_to(db, ticker, on, since=since)
        if not bars:
            raise StockNotFoundError(
                ticker, f"{ticker} はこの時点ではまだ株価データがありません")
        return [{"date": b.date, "close": round(b.close, 4)} for b in bars]

    hist = yf.Ticker(ticker).history(period=VALID_PERIODS[period], interval="1d")
    if hist.empty:
        raise StockNotFoundError(ticker)

    return [
        {"date": idx.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 4)}
        for idx, row in hist.iterrows()
    ]
