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
│   │   ├── routers/           # stocks / trades / portfolio / watchlist / simulation
│   │   └── services/
│   │       ├── stock_service.py  # 株価取得（リアルタイム／リプレイを透過的に切替）
│   │       └── sim_service.py    # 仮想時計・日足バーの取得と保存
│   └── requirements.txt
└── frontend/
    └── src/
        ├── api/client.js      # バックエンドAPI呼び出し
        ├── context/SimContext.jsx  # リプレイ状態の共有
        ├── components/        # サイドバー・チャート・注文パネル・リプレイ操作バー等
        └── pages/             # ダッシュボード/取引/ポートフォリオ/ウォッチリスト/取引履歴/リプレイ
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
- **ヒストリカル・リプレイ** — 過去の任意の時点から株価を再生し、倍速で売買を練習できます（後述）。

### 銘柄コードの入力

- 日本株: `7203`（4桁コードだけで自動的に `.T` を補完）または `7203.T`
- 米国株: `AAPL`, `MSFT` など（USD建て。デモのため為替換算はせず同一数値で計算します）

## ヒストリカル・リプレイ（過去株価の再生）

サイドバーの「⏮ リプレイ」から、**過去の任意の時点を起点に株価を再生**しながら売買を練習できます。
株式投資の教育用途を想定した機能です。

### できること

- 1990年以降の任意の期間を指定して開始（例: 2000年1月1日〜2005年12月31日）
- 再生速度を **「1営業日 = N秒」** で自由に指定（0.05秒〜600秒）。プリセット（1日=5/2/1/0.5/0.2秒）もあり
- 再生 / 一時停止 / 1営業日ずつのステップ実行 / 20営業日単位の早送り・巻き戻し / 任意の日付へジャンプ
- **仮想時点より先の株価は表示されない** ため、答えを見ずに当時と同じ条件で判断する練習になります
- リプレイ中の口座（現金・保有・取引履歴）はリアルタイムモードとは完全に分離されます
- セッションは保存され、あとから「再開」できます。サーバーを再起動しても仮想日付は失われません

### 制約: 日足のみ

Yahoo Finance は細かい足ほど過去に遡れません。

| 足 | 遡れる範囲 |
|---|---|
| 1分足 | 直近30日 |
| 5〜30分足 | 直近60日 |
| 1時間足 | 直近730日（約2年） |
| **日足** | **数十年** |

「2000年から」のような長期リプレイは日足でしか実現できないため、本機能は**日足専用**です。
1日を1秒で再生すれば、1年ぶん（約250営業日）を約4分で体験できます。

### 仕組み

- **仮想時計**はバックグラウンドで時間を刻まず、「基準点（いつ・どの営業日から再生を始めたか）＋速度」から都度計算します。
  そのためサーバー再起動・ブラウザを閉じる・PCのスリープでも状態が壊れません。一時停止や速度変更は基準点を打ち直すだけです。
- **時間軸は営業日（月〜金）**を 0 から数えたインデックスです。土日は飛ばします。祝日はバーが存在しないため直前の終値が維持されます。
- **株価データ**はセッション開始時（および銘柄の初回検索時）に、期間ぶんの日足を一括ダウンロードして
  SQLite の `price_bars` テーブルに保存します。以降は DB を引くだけなので、**何倍速で再生してもインターネット通信は発生しません**。
- 株価は `auto_adjust=True`（株式分割・配当で補正済み）で取得しています。分割による見かけ上の急落が起きないかわりに、
  当時の実際の株価そのものではなく調整後の値である点にご注意ください。

### 主なAPI

| メソッド | パス | 説明 |
|---|---|---|
| GET | `/api/simulation/state` | 現在のモードと仮想日付。`active: false` ならリアルタイムモード |
| POST | `/api/simulation/sessions` | セッション作成（`start_date` / `end_date` / `seconds_per_day` / `initial_cash` / `tickers`） |
| GET | `/api/simulation/sessions` | 保存済みセッション一覧 |
| POST | `/api/simulation/play` \| `/pause` | 再生 / 一時停止 |
| POST | `/api/simulation/speed` | 速度変更（`seconds_per_day`） |
| POST | `/api/simulation/step` | 営業日単位で進む・戻る（`days`、負数で巻き戻し） |
| POST | `/api/simulation/seek` | 指定日付へジャンプ（`date`） |
| POST | `/api/simulation/reset` | 現在のセッションを開始日・初期資金に戻す |
| POST | `/api/simulation/exit` | リアルタイムモードに戻る |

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

