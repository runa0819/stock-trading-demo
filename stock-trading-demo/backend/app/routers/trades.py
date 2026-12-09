from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Account, Holding, SimHolding, SimSession, SimTrade, Trade
from ..schemas import TradeHistoryItem, TradeRequest, TradeResponse
from ..services import sim_service, stock_service
from ..services.stock_service import StockNotFoundError

router = APIRouter(prefix="/api/trades", tags=["trades"])


def _apply(side: str, quantity: int, price: float, cash: float,
           held_qty: int, held_avg: float) -> tuple[float, int, float]:
    """売買後の (現金, 保有株数, 平均取得単価) を返す。共通の約定ロジック。"""
    total = price * quantity

    if side == "buy":
        if total > cash:
            raise HTTPException(
                status_code=400,
                detail=f"残高不足のため注文できません（必要額 {total:,.0f} / 残高 {cash:,.0f}）",
            )
        new_qty = held_qty + quantity
        new_avg = (held_avg * held_qty + total) / new_qty
        return cash - total, new_qty, new_avg

    if held_qty < quantity:
        raise HTTPException(
            status_code=400,
            detail=f"保有株数を超えています（保有 {held_qty} 株 / 注文 {quantity} 株）",
        )
    return cash + total, held_qty - quantity, held_avg


def _execute_sim(db: Session, session: SimSession, req: TradeRequest) -> TradeResponse:
    """リプレイモードの約定（仮想時点の終値で約定し、仮想時刻を記録する）。"""
    quote = stock_service.get_quote(db, req.ticker)
    ticker, price = quote.ticker, quote.price

    holding = db.scalar(
        select(SimHolding).where(SimHolding.session_id == session.id,
                                 SimHolding.ticker == ticker)
    )
    cash, new_qty, new_avg = _apply(
        req.side, req.quantity, price, session.cash_balance,
        holding.quantity if holding else 0,
        holding.avg_price if holding else 0.0,
    )

    session.cash_balance = cash
    if new_qty == 0:
        if holding is not None:
            db.delete(holding)
    elif holding is None:
        db.add(SimHolding(session_id=session.id, ticker=ticker, name=quote.name,
                          quantity=new_qty, avg_price=new_avg))
    else:
        holding.quantity = new_qty
        holding.avg_price = new_avg
        holding.name = quote.name

    executed_at = stock_service.virtual_datetime(
        sim_service.current_date(db, session))
    trade = SimTrade(session_id=session.id, ticker=ticker, name=quote.name,
                     side=req.side, quantity=req.quantity, price=price,
                     executed_at=executed_at)
    db.add(trade)
    db.commit()
    db.refresh(trade)

    return TradeResponse(
        trade_id=trade.id, ticker=ticker, name=quote.name, side=req.side,
        quantity=req.quantity, price=price, total=price * req.quantity,
        cash_balance=session.cash_balance, executed_at=trade.executed_at,
    )


def _execute_live(db: Session, req: TradeRequest) -> TradeResponse:
    """リアルタイムモードの約定（現在値で即時約定）。"""
    quote = stock_service.get_quote(db, req.ticker)
    ticker, price = quote.ticker, quote.price

    account = db.scalar(select(Account).limit(1))
    holding = db.scalar(select(Holding).where(Holding.ticker == ticker))

    cash, new_qty, new_avg = _apply(
        req.side, req.quantity, price, account.cash_balance,
        holding.quantity if holding else 0,
        holding.avg_price if holding else 0.0,
    )

    account.cash_balance = cash
    if new_qty == 0:
        if holding is not None:
            db.delete(holding)
    elif holding is None:
        db.add(Holding(ticker=ticker, name=quote.name,
                       quantity=new_qty, avg_price=new_avg))
    else:
        holding.quantity = new_qty
        holding.avg_price = new_avg
        holding.name = quote.name

    trade = Trade(ticker=ticker, name=quote.name, side=req.side,
                  quantity=req.quantity, price=price)
    db.add(trade)
    db.commit()
    db.refresh(trade)

    return TradeResponse(
        trade_id=trade.id, ticker=ticker, name=quote.name, side=req.side,
        quantity=req.quantity, price=price, total=price * req.quantity,
        cash_balance=account.cash_balance, executed_at=trade.executed_at,
    )


@router.post("", response_model=TradeResponse)
def execute_trade(req: TradeRequest, db: Session = Depends(get_db)):
    """売買注文を実行する（現在値で即時約定するシミュレーション）。

    リプレイセッション中は「仮想時点の終値」で約定し、履歴も仮想時刻で残る。

    - 買い: 現金残高が不足する場合は 400
    - 売り: 保有株数を超える場合は 400
    """
    session = sim_service.get_active_session(db)
    try:
        if session is not None:
            return _execute_sim(db, session, req)
        return _execute_live(db, req)
    except StockNotFoundError as e:
        raise HTTPException(status_code=404,
                            detail=e.message or f"銘柄が見つかりません: {req.ticker}")


@router.get("/history", response_model=list[TradeHistoryItem])
def trade_history(db: Session = Depends(get_db)):
    """取引履歴を新しい順に取得する（リプレイ中はそのセッションの履歴）。"""
    session = sim_service.get_active_session(db)
    if session is not None:
        trades = db.scalars(
            select(SimTrade)
            .where(SimTrade.session_id == session.id)
            .order_by(SimTrade.executed_at.desc(), SimTrade.id.desc())
        ).all()
    else:
        trades = db.scalars(
            select(Trade).order_by(Trade.executed_at.desc(), Trade.id.desc())
        ).all()

    return [
        TradeHistoryItem(
            id=t.id, ticker=t.ticker, name=t.name, side=t.side,
            quantity=t.quantity, price=t.price,
            total=t.price * t.quantity, executed_at=t.executed_at,
        )
        for t in trades
    ]
