"""ヒストリカル・リプレイ（過去株価の再生）ロジック。

設計の要点
----------
1. 仮想時計をバックグラウンドループで進めない。
   「基準点（anchor）＋速度」から毎回計算するので、サーバー再起動・
   ブラウザを閉じる・スリープなどで壊れない。一時停止／速度変更は
   その瞬間の位置を新しい基準点として打ち直すだけ。

2. 時間軸は「営業日（月〜金）」を 0 始まりで数えたインデックス（cursor）。
   土日は飛ばす。祝日はバーが無いだけで直前の終値が維持される。
   この軸は銘柄データに依存しないため、途中で銘柄を増やしても壊れない。

3. 株価はセッション作成時／銘柄の初回参照時に yfinance から期間ぶん
   一括ダウンロードして price_bars に保存する。以降は DB を引くだけなので
   何倍速で再生しても通信は発生しない。

4. 仮想時点より未来のデータは絶対に返さない（教育用途では最重要）。
"""
import logging
from datetime import date, datetime, timedelta, timezone

import yfinance as yf
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import (
    SIM_MAX_SECONDS_PER_DAY,
    SIM_MIN_DATE,
    SIM_MIN_SECONDS_PER_DAY,
)
from ..models import BarSeries, PriceBar, SimSession

logger = logging.getLogger(__name__)


class SimError(Exception):
    """リプレイ操作の不正（期間指定ミスなど）"""


class NoBarYetError(Exception):
    """その銘柄の、仮想時点までのバーがまだ存在しない"""

    def __init__(self, ticker: str, first_bar_date: str | None = None):
        self.ticker = ticker
        self.first_bar_date = first_bar_date
        super().__init__(ticker)


# ---------------------------------------------------------------- 営業日軸

def _parse_date(s: str) -> date:
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        raise SimError(f"日付の形式が不正です（YYYY-MM-DD）: {s}")


def _next_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _prev_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def weekday_count(a: date, b: date) -> int:
    """[a, b) の営業日数。a <= b 前提。"""
    days = (b - a).days
    if days <= 0:
        return 0
    full, rem = divmod(days, 7)
    n = full * 5
    for i in range(rem):
        if (a + timedelta(days=full * 7 + i)).weekday() < 5:
            n += 1
    return n


def cursor_to_date(base: date, index: int) -> date:
    """営業日軸の index 番目（0 始まり）の日付。base は営業日であること。"""
    b = base.weekday()
    t = b + index
    return base + timedelta(days=(t // 5) * 7 + (t % 5) - b)


def date_to_cursor(base: date, d: date) -> int:
    """日付 → 営業日インデックス（土日は直前の営業日に丸める）。"""
    x = (d - base).days + base.weekday()
    if x < 0:
        return 0
    q, r = divmod(x, 7)
    r = min(r, 4)  # 土日は金曜に丸める
    return q * 5 + r - base.weekday()


# ---------------------------------------------------------------- セッション

def get_active_session(db: Session) -> SimSession | None:
    """アクティブなリプレイセッション。無ければ None（＝リアルタイムモード）。"""
    return db.scalar(select(SimSession).where(SimSession.is_active.is_(True)).limit(1))


def axis(session: SimSession) -> tuple[date, int]:
    """(基準営業日, 総営業日数) を返す。"""
    base = _next_weekday(_parse_date(session.start_date))
    last = _prev_weekday(_parse_date(session.end_date))
    if last < base:
        raise SimError("期間内に営業日がありません")
    return base, weekday_count(base, last) + 1


def raw_cursor(session: SimSession, now: datetime | None = None) -> float:
    """現在の cursor（小数）。クランプ前。"""
    if session.status != "running":
        return session.anchor_cursor
    now = now or datetime.now(timezone.utc)
    anchor = session.anchor_real_at
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=timezone.utc)
    elapsed = (now - anchor).total_seconds()
    return session.anchor_cursor + elapsed / session.seconds_per_day


def sync(db: Session, session: SimSession) -> tuple[int, date, int]:
    """仮想時計を評価し、終端に達していれば finished に確定させる。

    returns (cursor_index, virtual_date, total_days)
    """
    base, total = axis(session)
    c = raw_cursor(session)

    if c >= total - 1:
        # 終端到達: 位置を固定して停止
        if session.status == "running":
            session.status = "finished"
            session.anchor_cursor = float(total - 1)
            session.anchor_real_at = datetime.now(timezone.utc)
            db.commit()
        idx = total - 1
    else:
        idx = max(0, int(c))

    return idx, cursor_to_date(base, idx), total


def current_date(db: Session, session: SimSession) -> date:
    return sync(db, session)[1]


def _reanchor(session: SimSession, cursor: float) -> None:
    session.anchor_cursor = cursor
    session.anchor_real_at = datetime.now(timezone.utc)


def play(db: Session, session: SimSession) -> None:
    idx, _, total = sync(db, session)
    if idx >= total - 1:
        raise SimError("最終日に到達しています。日付を戻すか、新しいセッションを作成してください。")
    _reanchor(session, float(idx))
    session.status = "running"
    db.commit()


def pause(db: Session, session: SimSession) -> None:
    _, total = axis(session)
    c = min(max(raw_cursor(session), 0.0), float(total - 1))
    _reanchor(session, c)
    if session.status == "running":
        session.status = "paused"
    db.commit()


def set_speed(db: Session, session: SimSession, seconds_per_day: float) -> None:
    if not (SIM_MIN_SECONDS_PER_DAY <= seconds_per_day <= SIM_MAX_SECONDS_PER_DAY):
        raise SimError(
            f"速度は {SIM_MIN_SECONDS_PER_DAY}〜{SIM_MAX_SECONDS_PER_DAY} 秒/営業日 の範囲で指定してください"
        )
    _reanchor(session, raw_cursor(session))  # 位置を保ったまま速度だけ変える
    session.seconds_per_day = seconds_per_day
    db.commit()


def step(db: Session, session: SimSession, days: int = 1) -> None:
    """一時停止したまま指定営業日数だけ進める／戻す（ステップ実行）。"""
    _, total = axis(session)
    idx = max(0, int(raw_cursor(session)))
    new = min(max(idx + days, 0), total - 1)
    _reanchor(session, float(new))
    session.status = "finished" if new >= total - 1 else "paused"
    db.commit()


def seek(db: Session, session: SimSession, to: str) -> None:
    """指定日付へジャンプする（一時停止状態になる）。"""
    base, total = axis(session)
    idx = min(max(date_to_cursor(base, _parse_date(to)), 0), total - 1)
    _reanchor(session, float(idx))
    session.status = "finished" if idx >= total - 1 else "paused"
    db.commit()


def activate(db: Session, session: SimSession) -> None:
    """指定セッションだけをアクティブにする（他は一時停止して非アクティブ化）。"""
    for s in db.scalars(select(SimSession).where(SimSession.is_active.is_(True))).all():
        if s.id == session.id:
            continue
        if s.status == "running":
            _reanchor(s, raw_cursor(s))
            s.status = "paused"
        s.is_active = False
    if session.status == "running":
        # 再開時に時間が飛ばないよう、現在位置で打ち直して停止しておく
        _reanchor(session, session.anchor_cursor)
        session.status = "paused"
    session.is_active = True
    db.commit()


def deactivate_all(db: Session) -> None:
    """リアルタイムモードへ戻す。"""
    for s in db.scalars(select(SimSession).where(SimSession.is_active.is_(True))).all():
        if s.status == "running":
            _reanchor(s, raw_cursor(s))
            s.status = "paused"
        s.is_active = False
    db.commit()


def validate_range(start: str, end: str) -> tuple[date, date]:
    s, e = _parse_date(start), _parse_date(end)
    lo = _parse_date(SIM_MIN_DATE)
    today = datetime.now(timezone.utc).date()
    if s < lo:
        raise SimError(f"開始日は {SIM_MIN_DATE} 以降で指定してください")
    if e > today:
        e = today
    if e <= s:
        raise SimError("終了日は開始日より後にしてください")
    if weekday_count(_next_weekday(s), _prev_weekday(e)) + 1 < 2:
        raise SimError("期間が短すぎます（営業日が2日以上必要です）")
    return s, e


# ---------------------------------------------------------------- バーデータ

# 開始日の時点でもチャートに過去の値動きが出るよう、少し前から取得しておく
CHART_LEAD_IN_DAYS = 420


def fetch_range(session: SimSession) -> tuple[str, str]:
    """ダウンロードすべき期間（開始日より前の助走ぶんを含む）。"""
    start = _parse_date(session.start_date) - timedelta(days=CHART_LEAD_IN_DAYS)
    return start.isoformat(), session.end_date


def _guess_currency(ticker: str) -> str:
    return "JPY" if ticker.endswith(".T") else "USD"


def _f(v) -> float | None:
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def ensure_bars(db: Session, ticker: str, start: str, end: str) -> BarSeries:
    """[start, end] の日足を price_bars に用意する。取得済みならスキップ。

    銘柄の初回参照時に一度だけ通信が発生する。
    """
    series: BarSeries | None = db.get(BarSeries, ticker)
    need_from, need_to = _parse_date(start), _parse_date(end)

    if series is not None:
        have_from = _parse_date(series.covered_from)
        have_to = _parse_date(series.covered_to)
        if have_from <= need_from and have_to >= need_to:
            return series
        # 足りない場合は範囲を広げて取り直す
        need_from = min(need_from, have_from)
        need_to = max(need_to, have_to)

    yft = yf.Ticker(ticker)
    # auto_adjust=True: 株式分割・配当で補正済みの、連続した価格系列にする
    hist = yft.history(
        start=need_from.isoformat(),
        end=(need_to + timedelta(days=1)).isoformat(),
        interval="1d",
        auto_adjust=True,
    )
    if hist.empty:
        raise NoBarYetError(ticker)

    name = ticker
    currency = _guess_currency(ticker)
    try:
        info = yft.info
        name = info.get("shortName") or info.get("longName") or ticker
        currency = (info.get("currency") or currency).upper()
    except Exception:
        pass

    rows = []
    for idx, row in hist.iterrows():
        close = _f(row.get("Close"))
        if close is None:
            continue
        rows.append(
            PriceBar(
                ticker=ticker,
                date=idx.strftime("%Y-%m-%d"),
                open=_f(row.get("Open")),
                high=_f(row.get("High")),
                low=_f(row.get("Low")),
                close=close,
                volume=_f(row.get("Volume")),
            )
        )
    if not rows:
        raise NoBarYetError(ticker)

    db.execute(delete(PriceBar).where(PriceBar.ticker == ticker))
    db.add_all(rows)

    if series is None:
        series = BarSeries(ticker=ticker)
        db.add(series)
    series.name = name
    series.currency = currency
    series.covered_from = need_from.isoformat()
    series.covered_to = need_to.isoformat()
    series.first_bar_date = rows[0].date
    series.fetched_at = datetime.now(timezone.utc)
    db.commit()
    logger.info("downloaded %d bars for %s (%s .. %s)",
                len(rows), ticker, rows[0].date, rows[-1].date)
    return series


def ensure_session_bars(db: Session, ticker: str, session: SimSession) -> BarSeries:
    """セッション期間ぶんの日足を用意する。"""
    return ensure_bars(db, ticker, *fetch_range(session))


def bars_up_to(db: Session, ticker: str, on: date, limit: int | None = None,
               since: date | None = None) -> list[PriceBar]:
    """仮想日 on 以前のバーを古い順に返す（未来のデータは決して含めない）。"""
    stmt = select(PriceBar).where(
        PriceBar.ticker == ticker, PriceBar.date <= on.isoformat()
    )
    if since is not None:
        stmt = stmt.where(PriceBar.date >= since.isoformat())
    stmt = stmt.order_by(PriceBar.date.desc())
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(reversed(db.scalars(stmt).all()))


def quote_at(db: Session, session: SimSession, ticker: str
             ) -> tuple[BarSeries, PriceBar, PriceBar | None, date]:
    """仮想時点での (銘柄情報, 直近バー, その前のバー, 仮想日) を返す。"""
    on = current_date(db, session)
    series = ensure_session_bars(db, ticker, session)
    bars = bars_up_to(db, ticker, on, limit=2)
    if not bars:
        raise NoBarYetError(ticker, series.first_bar_date)
    latest = bars[-1]
    prev = bars[-2] if len(bars) >= 2 else None
    return series, latest, prev, on
