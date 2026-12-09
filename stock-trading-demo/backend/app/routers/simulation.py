"""ヒストリカル・リプレイ（過去株価の再生）の操作API。

セッションがアクティブな間は、株価・売買・ポートフォリオがすべて
仮想時点の値で動く（リアルタイムモードのデータとは分離される）。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import INITIAL_CASH
from ..database import get_db
from ..models import SimHolding, SimSession, SimTrade
from ..schemas import (
    SimCreateRequest,
    SimSeekRequest,
    SimSessionSummary,
    SimSpeedRequest,
    SimState,
    SimStepRequest,
    StatusResponse,
)
from ..services import sim_service, stock_service
from ..services.sim_service import SimError

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


def _state(db: Session, session: SimSession | None) -> SimState:
    if session is None:
        return SimState(active=False)
    idx, vdate, total = sim_service.sync(db, session)
    return SimState(
        active=True,
        id=session.id,
        name=session.name,
        status=session.status,
        start_date=session.start_date,
        end_date=session.end_date,
        virtual_date=vdate.isoformat(),
        day_index=idx,
        total_days=total,
        progress=round(idx / (total - 1), 6) if total > 1 else 1.0,
        seconds_per_day=session.seconds_per_day,
        initial_cash=session.initial_cash,
        cash_balance=round(session.cash_balance, 2),
    )


def _require_active(db: Session) -> SimSession:
    session = sim_service.get_active_session(db)
    if session is None:
        raise HTTPException(status_code=409, detail="リプレイセッションが開始されていません")
    return session


@router.get("/state", response_model=SimState)
def get_state(db: Session = Depends(get_db)):
    """現在のモードと仮想時点を返す。active=false ならリアルタイムモード。"""
    return _state(db, sim_service.get_active_session(db))


@router.get("/sessions", response_model=list[SimSessionSummary])
def list_sessions(db: Session = Depends(get_db)):
    """保存済みセッションの一覧（新しい順）。"""
    sessions = db.scalars(
        select(SimSession).order_by(SimSession.created_at.desc(), SimSession.id.desc())
    ).all()
    out = []
    for s in sessions:
        try:
            idx, vdate, total = sim_service.sync(db, s)
        except SimError:
            continue
        out.append(SimSessionSummary(
            id=s.id, name=s.name, status=s.status, is_active=s.is_active,
            start_date=s.start_date, end_date=s.end_date,
            virtual_date=vdate.isoformat(), day_index=idx, total_days=total,
            seconds_per_day=s.seconds_per_day,
            initial_cash=s.initial_cash, cash_balance=round(s.cash_balance, 2),
            created_at=s.created_at,
        ))
    return out


@router.post("/sessions", response_model=SimState)
def create_session(req: SimCreateRequest, db: Session = Depends(get_db)):
    """リプレイセッションを作成して開始する（一時停止状態）。

    tickers を指定すると、その銘柄の日足をあらかじめダウンロードしておく。
    指定しなくても、取引画面で検索した時点で自動ダウンロードされる。
    """
    try:
        start, end = sim_service.validate_range(req.start_date, req.end_date)
        if not (sim_service.SIM_MIN_SECONDS_PER_DAY
                <= req.seconds_per_day
                <= sim_service.SIM_MAX_SECONDS_PER_DAY):
            raise SimError(
                f"速度は {sim_service.SIM_MIN_SECONDS_PER_DAY}〜"
                f"{sim_service.SIM_MAX_SECONDS_PER_DAY} 秒/営業日 の範囲で指定してください"
            )
    except SimError as e:
        raise HTTPException(status_code=400, detail=str(e))

    cash = req.initial_cash if req.initial_cash is not None else INITIAL_CASH
    session = SimSession(
        name=req.name or f"{start.isoformat()} 〜 {end.isoformat()}",
        status="paused",
        is_active=False,
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        seconds_per_day=req.seconds_per_day,
        anchor_cursor=0.0,
        initial_cash=cash,
        cash_balance=cash,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # 事前ダウンロード（失敗した銘柄はスキップし、セッション自体は作成する）
    failed: list[str] = []
    for raw in req.tickers:
        t = stock_service.normalize_ticker(raw)
        if not t:
            continue
        try:
            sim_service.ensure_session_bars(db, t, session)
        except Exception:
            failed.append(t)

    sim_service.activate(db, session)
    state = _state(db, session)
    if failed:
        state.name = f"{state.name}（取得できなかった銘柄: {', '.join(failed)}）"
    return state


@router.post("/sessions/{session_id}/activate", response_model=SimState)
def activate_session(session_id: int, db: Session = Depends(get_db)):
    """保存済みセッションを再開する。"""
    session = db.get(SimSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    sim_service.activate(db, session)
    return _state(db, session)


@router.delete("/sessions/{session_id}", response_model=StatusResponse)
def delete_session(session_id: int, db: Session = Depends(get_db)):
    """セッションと、その中の保有・取引履歴を削除する。"""
    session = db.get(SimSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="セッションが見つかりません")
    db.execute(delete(SimHolding).where(SimHolding.session_id == session_id))
    db.execute(delete(SimTrade).where(SimTrade.session_id == session_id))
    db.delete(session)
    db.commit()
    return StatusResponse(status="success", detail="セッションを削除しました")


@router.post("/exit", response_model=SimState)
def exit_simulation(db: Session = Depends(get_db)):
    """リアルタイムモードに戻る（セッションのデータは残る）。"""
    sim_service.deactivate_all(db)
    return SimState(active=False)


@router.post("/play", response_model=SimState)
def play(db: Session = Depends(get_db)):
    session = _require_active(db)
    try:
        sim_service.play(db, session)
    except SimError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _state(db, session)


@router.post("/pause", response_model=SimState)
def pause(db: Session = Depends(get_db)):
    session = _require_active(db)
    sim_service.pause(db, session)
    return _state(db, session)


@router.post("/speed", response_model=SimState)
def set_speed(req: SimSpeedRequest, db: Session = Depends(get_db)):
    """1営業日あたりの実時間（秒）を変更する。位置は保たれる。"""
    session = _require_active(db)
    try:
        sim_service.set_speed(db, session, req.seconds_per_day)
    except SimError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _state(db, session)


@router.post("/step", response_model=SimState)
def step(req: SimStepRequest, db: Session = Depends(get_db)):
    """一時停止したまま指定営業日数だけ進む／戻る（負数で巻き戻し）。"""
    session = _require_active(db)
    sim_service.step(db, session, req.days)
    return _state(db, session)


@router.post("/seek", response_model=SimState)
def seek(req: SimSeekRequest, db: Session = Depends(get_db)):
    """指定日付へジャンプする。"""
    session = _require_active(db)
    try:
        sim_service.seek(db, session, req.date)
    except SimError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _state(db, session)


@router.post("/reset", response_model=SimState)
def reset(db: Session = Depends(get_db)):
    """現在のセッションを開始日・初期資金の状態に戻す。"""
    session = _require_active(db)
    db.execute(delete(SimHolding).where(SimHolding.session_id == session.id))
    db.execute(delete(SimTrade).where(SimTrade.session_id == session.id))
    session.cash_balance = session.initial_cash
    session.status = "paused"
    db.commit()
    sim_service.seek(db, session, session.start_date)
    return _state(db, session)
