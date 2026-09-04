from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import WatchlistItem
from ..schemas import StatusResponse, WatchlistAddRequest, WatchlistItemResponse
from ..services import stock_service
from ..services.stock_service import StockNotFoundError

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[WatchlistItemResponse])
def get_watchlist(db: Session = Depends(get_db)):
    """ウォッチリスト一覧を現在値・前日比付きで取得する。"""
    items = db.scalars(
        select(WatchlistItem).order_by(WatchlistItem.created_at)
    ).all()
    result = []
    for item in items:
        res = WatchlistItemResponse(
            ticker=item.ticker, name=item.name, created_at=item.created_at,
        )
        try:
            q = stock_service.get_quote(db, item.ticker)
            res.name = q.name
            res.price = q.price
            res.change = q.change
            res.change_percent = q.change_percent
            res.currency = q.currency
            res.is_cached = q.is_cached
        except StockNotFoundError:
            res.is_cached = True
        result.append(res)
    return result


@router.post("", response_model=WatchlistItemResponse)
def add_to_watchlist(req: WatchlistAddRequest, db: Session = Depends(get_db)):
    """銘柄をウォッチリストに登録する。"""
    ticker = stock_service.normalize_ticker(req.ticker)

    existing = db.scalar(select(WatchlistItem).where(WatchlistItem.ticker == ticker))
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"{ticker} は登録済みです")

    try:
        q = stock_service.get_quote(db, ticker)
    except StockNotFoundError as e:
        raise HTTPException(status_code=404,
                            detail=e.message or f"銘柄が見つかりません: {ticker}")

    item = WatchlistItem(ticker=ticker, name=q.name)
    db.add(item)
    db.commit()
    db.refresh(item)

    return WatchlistItemResponse(
        ticker=ticker, name=q.name, price=q.price,
        change=q.change, change_percent=q.change_percent,
        currency=q.currency, is_cached=q.is_cached, created_at=item.created_at,
    )


@router.delete("/{ticker}", response_model=StatusResponse)
def remove_from_watchlist(ticker: str, db: Session = Depends(get_db)):
    """銘柄をウォッチリストから削除する。"""
    ticker = stock_service.normalize_ticker(ticker)
    item = db.scalar(select(WatchlistItem).where(WatchlistItem.ticker == ticker))
    if item is None:
        raise HTTPException(status_code=404, detail=f"{ticker} は登録されていません")
    db.delete(item)
    db.commit()
    return StatusResponse(status="success", detail=f"{ticker} を削除しました")
