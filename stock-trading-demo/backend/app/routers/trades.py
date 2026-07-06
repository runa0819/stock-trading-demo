from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Account, Holding, Trade
from ..schemas import TradeHistoryItem, TradeRequest, TradeResponse
from ..services import stock_service
from ..services.stock_service import StockNotFoundError

router = APIRouter(prefix="/api/trades", tags=["trades"])


@router.post("", response_model=TradeResponse)
def execute_trade(req: TradeRequest, db: Session = Depends(get_db)):
    """売買注文を実行する（現在値で即時約定するシミュレーション）。

    - 買い: 現金残高が不足する場合は 400
    - 売り: 保有株数を超える場合は 400
    """
    try:
        quote = stock_service.get_quote(db, req.ticker)
    except StockNotFoundError:
        raise HTTPException(status_code=404, detail=f"銘柄が見つかりません: {req.ticker}")

    ticker = quote.ticker
    price = quote.price
    total = price * req.quantity

    account = db.scalar(select(Account).limit(1))
    holding = db.scalar(select(Holding).where(Holding.ticker == ticker))

    if req.side == "buy":
        if total > account.cash_balance:
            raise HTTPException(
                status_code=400,
                detail=f"残高不足のため注文できません（必要額 {total:,.0f} / 残高 {account.cash_balance:,.0f}）",
            )
        account.cash_balance -= total
        if holding is None:
            holding = Holding(ticker=ticker, name=quote.name,
                              quantity=req.quantity, avg_price=price)
            db.add(holding)
        else:
            # 平均取得単価を加重平均で更新
            new_qty = holding.quantity + req.quantity
            holding.avg_price = (
                holding.avg_price * holding.quantity + total
            ) / new_qty
            holding.quantity = new_qty
            holding.name = quote.name
    else:  # sell
        if holding is None or holding.quantity < req.quantity:
            held = holding.quantity if holding else 0
            raise HTTPException(
                status_code=400,
                detail=f"保有株数を超えています（保有 {held} 株 / 注文 {req.quantity} 株）",
            )
        account.cash_balance += total
        holding.quantity -= req.quantity
        if holding.quantity == 0:
            db.delete(holding)

    trade = Trade(ticker=ticker, name=quote.name, side=req.side,
                  quantity=req.quantity, price=price)
    db.add(trade)
    db.commit()
    db.refresh(trade)

    return TradeResponse(
        trade_id=trade.id, ticker=ticker, name=quote.name, side=req.side,
        quantity=req.quantity, price=price, total=total,
        cash_balance=account.cash_balance, executed_at=trade.executed_at,
    )


@router.get("/history", response_model=list[TradeHistoryItem])
def trade_history(db: Session = Depends(get_db)):
    """取引履歴を新しい順に取得する。"""
    trades = db.scalars(select(Trade).order_by(Trade.executed_at.desc(), Trade.id.desc())).all()
    return [
        TradeHistoryItem(
            id=t.id, ticker=t.ticker, name=t.name, side=t.side,
            quantity=t.quantity, price=t.price,
            total=t.price * t.quantity, executed_at=t.executed_at,
        )
        for t in trades
    ]
