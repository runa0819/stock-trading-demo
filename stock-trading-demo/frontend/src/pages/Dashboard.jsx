import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useSim } from '../context/SimContext'
import StatCard from '../components/StatCard'
import { fmtMoney, fmtNumber, fmtPercent, fmtSigned, plClass } from '../utils/format'

const POLL_MS = 30_000

export default function Dashboard() {
  const { sim } = useSim()
  const [portfolio, setPortfolio] = useState(null)
  const [watchlist, setWatchlist] = useState([])
  const [account, setAccount] = useState(null)
  const [error, setError] = useState(null)
  const [resetMsg, setResetMsg] = useState(null)

  const load = useCallback(async () => {
    try {
      const [p, w, a] = await Promise.all([
        api.getPortfolio(),
        api.getWatchlist(),
        api.getAccount(),
      ])
      setPortfolio(p)
      setWatchlist(w)
      setAccount(a)
      setError(null)
    } catch (e) {
      setError(e.message)
    }
  }, [])

  // リアルタイムモードでは一定間隔で、リプレイ中は仮想日が変わるたびに更新する
  useEffect(() => {
    load()
    if (sim.active) return undefined
    const t = setInterval(load, POLL_MS)
    return () => clearInterval(t)
  }, [load, sim.active, sim.virtual_date])

  const resetAccount = async () => {
    if (!window.confirm('保有銘柄・取引履歴をすべて消去し、現金残高を初期資金に戻します。よろしいですか？')) return
    try {
      const res = await api.resetAccount()
      setResetMsg(res.detail)
      await load()
    } catch (e) {
      setError(e.message)
    }
  }

  const totalReturn =
    portfolio && account
      ? portfolio.total_assets - account.initial_cash
      : null
  const totalReturnPct =
    totalReturn != null && account.initial_cash
      ? (totalReturn / account.initial_cash) * 100
      : null

  return (
    <div>
      <div className="flex-between">
        <div>
          <h1 className="page-title">ダッシュボード</h1>
          <p className="page-sub">仮想資金による株取引シミュレーション（30秒ごとに自動更新）</p>
        </div>
        <button className="ghost" onClick={resetAccount}>口座をリセット</button>
      </div>

      {error && <div className="alert error">{error}</div>}
      {resetMsg && <div className="alert success">{resetMsg}</div>}

      {portfolio && (
        <>
          <div className="stat-grid">
            <StatCard
              label="総資産（現金＋評価額）"
              value={fmtMoney(portfolio.total_assets, 'JPY')}
              sub={
                totalReturn != null
                  ? `運用開始から ${fmtSigned(totalReturn, 'JPY')}（${fmtPercent(totalReturnPct)}）`
                  : null
              }
              subClass={plClass(totalReturn)}
            />
            <StatCard label="現金残高" value={fmtMoney(portfolio.cash_balance, 'JPY')} />
            <StatCard label="保有評価額" value={fmtMoney(portfolio.total_market_value, 'JPY')} />
            <StatCard
              label="含み損益"
              value={fmtSigned(portfolio.total_profit_loss, 'JPY')}
              valueClass={plClass(portfolio.total_profit_loss)}
            />
          </div>

          <div className="card mb-12">
            <div className="flex-between mb-12">
              <h3 className="section-title" style={{ margin: 0 }}>保有銘柄</h3>
              <Link to="/portfolio">詳細を見る →</Link>
            </div>
            {portfolio.holdings.length === 0 ? (
              <div className="empty-state">
                保有銘柄はありません。<Link to="/trade">取引ページ</Link>で銘柄を検索して購入してみましょう。
              </div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>銘柄</th>
                      <th className="num">株数</th>
                      <th className="num">評価額</th>
                      <th className="num">含み損益</th>
                    </tr>
                  </thead>
                  <tbody>
                    {portfolio.holdings.map((h) => (
                      <tr key={h.ticker}>
                        <td>
                          <div className="ticker-cell">{h.ticker}</div>
                          <div className="name-cell">{h.name}</div>
                        </td>
                        <td className="num">{fmtNumber(h.quantity)}</td>
                        <td className="num">{fmtMoney(h.market_value, h.currency)}</td>
                        <td className={`num ${plClass(h.profit_loss)}`}>
                          {fmtSigned(h.profit_loss, h.currency)}（{fmtPercent(h.profit_loss_percent)}）
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card mt-16">
            <div className="flex-between mb-12">
              <h3 className="section-title" style={{ margin: 0 }}>ウォッチリスト</h3>
              <Link to="/watchlist">管理する →</Link>
            </div>
            {watchlist.length === 0 ? (
              <div className="empty-state">
                ウォッチリストは空です。<Link to="/watchlist">こちら</Link>から銘柄を登録できます。
              </div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>銘柄</th>
                      <th className="num">現在値</th>
                      <th className="num">前日比</th>
                    </tr>
                  </thead>
                  <tbody>
                    {watchlist.slice(0, 5).map((w) => (
                      <tr key={w.ticker}>
                        <td>
                          <div className="ticker-cell">
                            <Link to={`/trade?ticker=${encodeURIComponent(w.ticker)}`}>{w.ticker}</Link>
                          </div>
                          <div className="name-cell">{w.name}</div>
                        </td>
                        <td className="num">{fmtMoney(w.price, w.currency)}</td>
                        <td className={`num ${plClass(w.change)}`}>
                          {fmtSigned(w.change, w.currency)}（{fmtPercent(w.change_percent)}）
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
