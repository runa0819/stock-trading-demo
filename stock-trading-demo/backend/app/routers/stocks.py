from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import HistoryPoint, StockHistory, StockPrice
from ..services import stock_service
from ..services.stock_service import StockNotFoundError

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/{ticker}/price", response_model=StockPrice)
def get_price(ticker: str, db: Session = Depends(get_db)):
    """指定銘柄の現在値と前日比を取得する。

    yfinance 通信エラー時は保存済みキャッシュを is_cached=True で返す。
    """
    try:
        q = stock_service.get_quote(db, ticker)
    except StockNotFoundError as e:
        raise HTTPException(status_code=404,
                            detail=e.message or f"銘柄が見つかりません: {ticker}")
    return StockPrice(
        ticker=q.ticker, name=q.name, price=q.price,
        prev_close=q.prev_close, change=q.change,
        change_percent=q.change_percent, currency=q.currency,
        is_cached=q.is_cached, fetched_at=q.fetched_at, as_of=q.as_of,
    )


@router.get("/{ticker}/history", response_model=StockHistory)
def get_history(
    ticker: str,
    period: str = Query("3mo", pattern="^(1mo|3mo|6mo|1y)$"),
    db: Session = Depends(get_db),
):
    """過去株価（日足終値）を取得する。period: 1mo / 3mo / 6mo / 1y"""
    try:
        points = stock_service.get_history(db, ticker, period)
        quote = stock_service.get_quote(db, ticker)
    except StockNotFoundError as e:
        raise HTTPException(status_code=404,
                            detail=e.message or f"銘柄が見つかりません: {ticker}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return StockHistory(
        ticker=stock_service.normalize_ticker(ticker),
        name=quote.name,
        period=period,
        currency=quote.currency,
        points=[HistoryPoint(**p) for p in points],
    )
