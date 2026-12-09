#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
株や姫 ローカル用ダミーAPIサーバー (依存ライブラリ不要 / Python標準ライブラリのみ)

Unityクライアントが接続する2つのバックエンドを模擬します。

  ポート 8000 : 株価API
    GET /api/v1/quotes/{code}
    GET /api/v1/history/{code}?start=YYYY-MM-DD&end=YYYY-MM-DD&interval=5m|30m|1h|1d

  ポート 8001 : AI API
    POST /api/chat
    POST /api/trade-feedback

実データではなく、銘柄コードでシードを固定した“それっぽい”ダミー値を返します。
起動:  python3 server.py
停止:  Ctrl+C
"""

import json
import math
import random
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

JST = timezone(timedelta(hours=9))

# ----- 銘柄マスタ（主要3銘柄 + それ以外は自動生成） -----
KNOWN = {
    "7203": ("トヨタ自動車", 2800.0),
    "7974": ("任天堂", 8600.0),
    "6758": ("ソニーグループ", 3300.0),
    "9984": ("ソフトバンクグループ", 9500.0),
    "6861": ("キーエンス", 62000.0),
    "8306": ("三菱UFJフィナンシャル・グループ", 1900.0),
    "9983": ("ファーストリテイリング", 48000.0),
    "6098": ("リクルートホールディングス", 9800.0),
}

AI_CHARACTERS = [
    ("char_hime", "株や姫"),
    ("char_sensei", "投資先生"),
    ("char_bear", "クマ先輩"),
]


def _clean_code(raw: str) -> str:
    """パス末尾のコードを4桁コードへ正規化（.T などを除去）"""
    code = (raw or "").strip().upper()
    if code.endswith(".T"):
        code = code[:-2]
    return code or "0000"


def _meta(code: str):
    if code in KNOWN:
        return KNOWN[code]
    seed = int("".join(ch for ch in code if ch.isdigit()) or "0")
    base = 800.0 + (seed % 9000)  # 800〜9800円くらい
    return (f"銘柄{code}", float(base))


def _rng(code: str, salt: str = ""):
    return random.Random(f"{code}:{salt}")


def quote_payload(code: str) -> dict:
    name, base = _meta(code)
    r = _rng(code, "quote")
    # 前日終値を基準に、当日の変動率を ±3% の範囲で決定（コード固定で安定）
    previous_close = round(base * (1.0 + r.uniform(-0.04, 0.04)), 1)
    change_pct = round(r.uniform(-3.0, 3.0), 2)
    price = round(previous_close * (1.0 + change_pct / 100.0), 1)
    change = round(price - previous_close, 1)
    return {
        "ticker": code,
        "name": name,
        "price": price,
        "previous_close": previous_close,
        "change": change,
        "change_percent": change_pct,
        "currency": "JPY",
        "market_time": datetime.now(JST).isoformat(timespec="seconds"),
    }


def _parse_date(s: str, fallback: datetime) -> datetime:
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=JST)
    except (ValueError, TypeError):
        return fallback


def _timestamps(start: datetime, end: datetime, interval: str):
    """取引時間(平日9:00〜15:00 JST)に沿った時刻列を生成"""
    times = []
    step_minutes = {"5m": 5, "30m": 30, "1h": 60}.get(interval)
    day = start.date()
    last = end.date()
    while day <= last:
        wd = day.weekday()  # 0=月 .. 6=日
        if wd < 5:  # 平日のみ
            if interval == "1d":
                times.append(datetime(day.year, day.month, day.day, 15, 0, tzinfo=JST))
            elif step_minutes:
                t = datetime(day.year, day.month, day.day, 9, 0, tzinfo=JST)
                close_t = datetime(day.year, day.month, day.day, 15, 0, tzinfo=JST)
                while t <= close_t:
                    times.append(t)
                    t += timedelta(minutes=step_minutes)
        day += timedelta(days=1)
    # 多すぎる場合は直近側を優先して間引く
    cap = 400
    if len(times) > cap:
        stride = math.ceil(len(times) / cap)
        times = times[::stride]
    # 最低2件は保証
    if len(times) < 2:
        now = datetime.now(JST)
        times = [now - timedelta(hours=1), now]
    return times


def history_payload(code: str, start_s: str, end_s: str, interval: str) -> dict:
    name, base = _meta(code)
    now = datetime.now(JST)
    start = _parse_date(start_s, now - timedelta(days=30))
    end = _parse_date(end_s, now + timedelta(days=1))
    times = _timestamps(start, end, interval)

    r = _rng(code, f"hist:{interval}")
    # ランダムウォークで終値を生成
    price = base * (1.0 + r.uniform(-0.03, 0.03))
    vol = base * 0.004  # 1ステップあたりの変動幅
    bars = []
    for t in times:
        drift = r.uniform(-vol, vol)
        close = max(1.0, price + drift)
        open_ = max(1.0, price + r.uniform(-vol, vol) * 0.5)
        high = max(open_, close) + abs(r.uniform(0, vol))
        low = min(open_, close) - abs(r.uniform(0, vol))
        bars.append({
            "ts": t.isoformat(timespec="seconds"),
            "date": t.strftime("%Y-%m-%d %H:%M:%S"),
            "open": round(open_, 1),
            "high": round(high, 1),
            "low": round(max(1.0, low), 1),
            "close": round(close, 1),
            "volume": int(r.uniform(50_000, 2_000_000)),
        })
        price = close
    return {
        "ticker": code,
        "name": name,
        "currency": "JPY",
        "interval": interval,
        "bars": bars,
    }


def chat_payload(req: dict) -> dict:
    cid, cname = AI_CHARACTERS[0]
    q = (req.get("question") or "").strip()
    answer = (
        f"いい質問ね！「{q[:40]}」についてだけど、"
        "投資はまず少額で、分散して、長期で続けるのが基本よ。"
        "このデモではAIはダミー応答だから、本番サーバーをつなぐと"
        "もっと具体的なアドバイスが返ってくるわ。"
    ) if q else "気になることがあれば何でも聞いてね！（これはダミー応答です）"
    return {
        "answer": answer,
        "push_id": f"push_{random.randint(1000, 9999)}",
        "character_id": cid,
        "character_name": cname,
        "remaining_today": 5,
    }


def trade_feedback_payload(req: dict) -> dict:
    cid, cname = AI_CHARACTERS[0]
    side = req.get("side", "buy")
    name = req.get("stock_name") or req.get("stock_code") or "この銘柄"
    qty = req.get("quantity", 0)
    price = req.get("price", 0)
    if side == "sell":
        pl = req.get("realized_profit_loss", 0) or 0
        mood = "利益確定、おめでとう！" if pl >= 0 else "今回は損切りね。次に活かしましょう。"
        fb = (
            f"{name}を{qty}株、{price}円で売却したのね。{mood} "
            f"損益は約{round(float(pl)):,}円。感情で売らず、"
            "事前に決めたルールで判断できたかを振り返ってみて。（ダミー応答）"
        )
    else:
        fb = (
            f"{name}を{qty}株、{price}円で購入したのね。"
            "買う理由（業績・チャート・テーマ）を一言で説明できると強いわ。"
            "損切りラインも今のうちに決めておきましょう。（ダミー応答）"
        )
    return {
        "feedback": fb,
        "character_id": cid,
        "character_name": cname,
        "remaining_today": 5,
    }


class BaseHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[{self.server.server_port}] {self.address_string()} - {fmt % args}")

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}


class StockHandler(BaseHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/v1/quotes/"):
            code = _clean_code(path[len("/api/v1/quotes/"):])
            self._send_json(quote_payload(code))
            return
        if path.startswith("/api/v1/history/"):
            code = _clean_code(path[len("/api/v1/history/"):])
            q = parse_qs(parsed.query)
            start = (q.get("start") or [""])[0]
            end = (q.get("end") or [""])[0]
            interval = (q.get("interval") or ["1d"])[0]
            self._send_json(history_payload(code, start, end, interval))
            return
        if path in ("/", "/health"):
            self._send_json({"status": "ok", "service": "mock-stock-api"})
            return
        self._send_json({"error": "not found", "path": path}, status=404)


class AIHandler(BaseHandler):
    def do_POST(self):
        parsed = urlparse(self.path)
        req = self._read_json_body()
        if parsed.path == "/api/chat":
            self._send_json(chat_payload(req))
            return
        if parsed.path == "/api/trade-feedback":
            self._send_json(trade_feedback_payload(req))
            return
        self._send_json({"error": "not found", "path": parsed.path}, status=404)

    def do_GET(self):
        if urlparse(self.path).path in ("/", "/health"):
            self._send_json({"status": "ok", "service": "mock-ai-api"})
            return
        self._send_json({"error": "use POST"}, status=404)


def serve(port: int, handler):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"  http://127.0.0.1:{port}  ({handler.__name__})")
    httpd.serve_forever()


def main():
    print("株や姫 ダミーAPIサーバー起動中 ... (停止: Ctrl+C)")
    t = threading.Thread(target=serve, args=(8000, StockHandler), daemon=True)
    t.start()
    try:
        serve(8001, AIHandler)
    except KeyboardInterrupt:
        print("\n停止しました。")


if __name__ == "__main__":
    main()
