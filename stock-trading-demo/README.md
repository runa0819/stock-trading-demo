# 株トレードデモアプリ

株取引の仕組み（売買・損益計算・ポートフォリオ管理）を学ぶための**学習用デモアプリ**です。

> ⚠️ 実際の証券会社との連携は一切行いません。仮想資金によるシミュレーションで、完全にローカル環境で完結します。
> 株価データの取得のみインターネット接続が必要です（yfinance が Yahoo Finance にアクセスします）。

## 構成

| レイヤー | 技術 |
|---|---|
| フロントエンド | React (Vite) + Recharts + React Router |
| バックエンド | FastAPI (Python) |
| ORM / DB | SQLAlchemy + SQLite（`backend/trading_demo.db` に永続化） |
| 株価データ | yfinance（APIキー不要） |

```
stock-trading-demo/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPIエントリポイント（CORS設定・DB初期化）
│   │   ├── config.py          # 初期資金・キャッシュTTLなどの設定
│   │   ├── database.py        # SQLite接続
│   │   ├── models.py          # SQLAlchemyモデル（account/holdings/trades/watchlist/price_cache）
│   │   ├── schemas.py         # Pydanticスキーマ
│   │   ├── routers/           # stocks / trades / portfolio / watchlist
│   │   └── services/stock_service.py  # yfinance連携＋キャッシュフォールバック
│   └── requirements.txt
└── frontend/
    └── src/
        ├── api/client.js      # バックエンドAPI呼び出し
        ├── components/        # サイドバー・チャート・注文パネル等
        └── pages/             # ダッシュボード/取引/ポートフォリオ/ウォッチリスト/取引履歴
```

## 起動方法

バックエンドとフロントエンドを **それぞれ別のターミナル** で起動します。Mac / Linux と Windows (PowerShell) でコマンドが異なる箇所は両方を記載しています。

### 1. バックエンド（localhost:8000）

**Mac / Linux**

```bash
cd backend
python3 -m venv .venv                          # 初回のみ
./.venv/bin/pip install -r requirements.txt    # 初回のみ
./.venv/bin/uvicorn app.main:app --reload --port 8000
```

**Windows (PowerShell)**

Windows の仮想環境は `bin/` ではなく `Scripts/` に実行ファイルが置かれるため、パスが異なります。

```powershell
cd backend
py -m venv .venv                                                 # 初回のみ
.\.venv\Scripts\python.exe -m pip install -r requirements.txt    # 初回のみ
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

> 💡 `py` コマンドが無い場合は `python -m venv .venv` を使ってください。
> 💡 PowerShell では `&&` が使えません（Windows PowerShell 5.1 の場合）。コマンドは1行ずつ実行してください。

- API ドキュメント（Swagger UI）: http://localhost:8000/docs
- ヘルスチェック: http://localhost:8000/api/health

### 2. フロントエンド（localhost:5173）

npm のコマンドは Mac / Linux / Windows 共通です。

```bash
cd frontend
npm install        # 初回のみ
npm run dev
```

ブラウザで http://localhost:5173 を開きます。

## 停止方法

起動中のターミナルで **Ctrl + C** を押すと、そのサーバーが停止します。

ターミナルを閉じてしまった場合など、バックグラウンドで動き続けているときは以下のコマンドで停止できます。

### Mac / Linux

```bash
# バックエンド（uvicorn）を停止
pkill -f "uvicorn app.main:app"

# フロントエンド（Vite）を停止
pkill -f vite
```

ポートが解放されたかは次のコマンドで確認できます（何も表示されなければ停止済み）。

```bash
lsof -i :8000 -i :5173 | grep LISTEN
```

> 💡 ポートを指定して止めたい場合は `lsof -ti :8000 | xargs kill` のようにも書けます。

### Windows (PowerShell)

Windows には `pkill` / `lsof` がありません。ポート番号からプロセスを特定して停止します。

```powershell
# バックエンド（ポート8000）を停止
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }

# フロントエンド（ポート5173）を停止
Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

ポートが解放されたかは次のコマンドで確認できます（何も表示されなければ停止済み）。

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue
```

> 💡 プロセスIDだけ確認したい場合は `netstat -ano | findstr ":8000 :5173"` でも調べられます。

> データは SQLite に保存されているため、サーバーを停止しても取引データは失われません。

## 主な機能

- **売買シミュレーション** — 初期資金100万円（`backend/app/config.py` の `INITIAL_CASH`、または環境変数 `INITIAL_CASH` で変更可能）。現在値で即時約定。残高不足の買い・保有超過の売りは拒否されます。
- **ポートフォリオ** — 保有株数・平均取得単価・現在値・評価額・含み損益（金額/％）・総資産を表示。30秒ごとに自動更新。
- **株価チャート** — 銘柄コード検索で過去株価を折れ線表示。期間切替（1ヶ月/3ヶ月/6ヶ月/1年）。
- **ウォッチリスト** — 銘柄の登録・削除、現在値・前日比の一覧表示。
- **取引履歴** — 全売買の記録。
- **口座リセット** — ダッシュボードから保有・履歴を全消去して初期資金に戻せます。

### 銘柄コードの入力

- 日本株: `7203`（4桁コードだけで自動的に `.T` を補完）または `7203.T`
- 米国株: `AAPL`, `MSFT` など（USD建て。デモのため為替換算はせず同一数値で計算します）

## エラー時の挙動（yfinance フォールバック)

取得した株価は SQLite の `price_cache` テーブルに保存されます（TTL 60秒）。
Yahoo Finance との通信に失敗した場合は、期限切れでもキャッシュ値を返し、画面に「キャッシュ値」バッジを表示します。キャッシュも無い場合はエラーメッセージを表示します。

## データの永続化

売買・保有・ウォッチリスト・口座残高はすべて `backend/trading_demo.db`（SQLite）に保存され、再起動後も引き継がれます。完全に初期化したい場合はこのファイルを削除して再起動してください。

```bash
# Mac / Linux
rm backend/trading_demo.db
```

```powershell
# Windows (PowerShell)
Remove-Item backend\trading_demo.db
```

> 💡 アプリ内のダッシュボードにある「口座をリセット」ボタンでも、DBファイルを消さずに初期資金の状態へ戻せます。

