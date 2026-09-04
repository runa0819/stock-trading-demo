from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import INITIAL_CASH
from ..database import get_db
from ..models import Account, Holding, SimHolding, SimTrade, Trade
from ..schemas import AccountResponse, HoldingItem, PortfolioResponse, StatusResponse
from ..services import sim_service, stock_service
from ..services.stock_service import StockNotFoundError

router = APIRouter(prefix="/api", tags=["portfolio"])


def _build(db: Session, holdings, cash_balance: float) -> PortfolioResponse:
    """保有一覧を現在値（リプレイ中は仮想時点の終値）で評価する。"""
    items: list[HoldingItem] = []
    total_market_value = 0.0
    total_profit_loss = 0.0

    for h in holdings:
        item = HoldingItem(
            ticker=h.ticker, name=h.name,
            quantity=h.quantity, avg_price=round(h.avg_price, 4),
        )
        try:
            q = stock_service.get_quote(db, h.ticker)
            cost = h.avg_price * h.quantity
            item.current_price = q.price
            item.market_value = round(q.price * h.quantity, 2)
            item.profit_loss = round(item.market_value - cost, 2)
            item.profit_loss_percent = round(item.profit_loss / cost * 100, 2) if cost else None
            item.currency = q.currency
            item.is_cached = q.is_cached
            total_market_value += item.market_value
            total_profit_loss += item.profit_loss
        except StockNotFoundError:
            # 現在値が取れない場合は取得単価で概算
            item.market_value = round(h.avg_price * h.quantity, 2)
            item.is_cached = True
            total_market_value += item.market_value
        items.append(item)

    return PortfolioResponse(
        cash_balance=round(cash_balance, 2),
        total_market_value=round(total_market_value, 2),
        total_assets=round(cash_balance + total_market_value, 2),
        total_profit_loss=round(total_profit_loss, 2),
        holdings=items,
    )


@router.get("/portfolio", response_model=PortfolioResponse)
def get_portfolio(db: Session = Depends(get_db)):
    """保有銘柄一覧と総資産サマリーを取得する。"""
    session = sim_service.get_active_session(db)
    if session is not None:
        holdings = db.scalars(
            select(SimHolding)
            .where(SimHolding.session_id == session.id)
            .order_by(SimHolding.ticker)
        ).all()
        return _build(db, holdings, session.cash_balance)

    account = db.scalar(select(Account).limit(1))
    holdings = db.scalars(select(Holding).order_by(Holding.ticker)).all()
    return _build(db, holdings, account.cash_balance)


@router.get("/account", response_model=AccountResponse)
def get_account(db: Session = Depends(get_db)):
    """現金残高を取得する（リプレイ中はそのセッションの残高）。"""
    session = sim_service.get_active_session(db)
    if session is not None:
        return AccountResponse(cash_balance=round(session.cash_balance, 2),
                               initial_cash=session.initial_cash)
    account = db.scalar(select(Account).limit(1))
    return AccountResponse(cash_balance=round(account.cash_balance, 2),
                           initial_cash=INITIAL_CASH)


@router.post("/account/reset", response_model=StatusResponse)
def reset_account(db: Session = Depends(get_db)):
    """口座をリセットする（保有・取引履歴を全消去し、現金を初期資金に戻す）。"""
    session = sim_service.get_active_session(db)
    if session is not None:
        db.execute(delete(SimHolding).where(SimHolding.session_id == session.id))
        db.execute(delete(SimTrade).where(SimTrade.session_id == session.id))
        session.cash_balance = session.initial_cash
        db.commit()
        return StatusResponse(
            status="success",
            detail=f"リプレイ口座を初期資金 {session.initial_cash:,.0f} にリセットしました（日付はそのまま）",
        )

    db.execute(delete(Holding))
    db.execute(delete(Trade))
    account = db.scalar(select(Account).limit(1))
    account.cash_balance = INITIAL_CASH
    db.commit()
    return StatusResponse(status="success",
                          detail=f"口座を初期資金 {INITIAL_CASH:,.0f} にリセットしました")
