import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useSim } from '../context/SimContext'
import StatCard from '../components/StatCard'
import { fmtMoney, fmtNumber, fmtPercent, fmtSigned, plClass } from '../utils/format'

const POLL_MS = 30_000

export default function Portfolio() {
  const { sim } = useSim()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [updatedAt, setUpdatedAt] = useState(null)

  const load = useCallback(async () => {
    try {
      setData(await api.getPortfolio())
      setError(null)
      setUpdatedAt(new Date())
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

  return (
    <div>
      <div className="flex-between">
        <div>
          <h1 className="page-title">ポートフォリオ</h1>
          <p className="page-sub">
            保有銘柄の評価損益（30秒ごとに自動更新
            {updatedAt && ` ／ 最終更新 ${updatedAt.toLocaleTimeString('ja-JP')}`}）
          </p>
        </div>
        <button className="ghost" onClick={load}>🔄 更新</button>
      </div>

      {error && <div className="alert error">{error}</div>}

      {data && (
        <>
          <div className="stat-grid">
            <StatCard label="総資産" value={fmtMoney(data.total_assets, 'JPY')} />
            <StatCard label="現金残高" value={fmtMoney(data.cash_balance, 'JPY')} />
            <StatCard label="保有評価額" value={fmtMoney(data.total_market_value, 'JPY')} />
            <StatCard
              label="含み損益合計"
              value={fmtSigned(data.total_profit_loss, 'JPY')}
              valueClass={plClass(data.total_profit_loss)}
            />
          </div>

          <div className="card">
            {data.holdings.length === 0 ? (
              <div className="empty-state">
                <div className="big">💼</div>
                保有銘柄はありません。<Link to="/trade">取引ページ</Link>から購入してみましょう。
              </div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>銘柄</th>
                      <th className="num">保有株数</th>
                      <th className="num">平均取得単価</th>
                      <th className="num">現在値</th>
                      <th className="num">評価額</th>
                      <th className="num">含み損益</th>
                      <th className="num">損益率</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.holdings.map((h) => (
                      <tr key={h.ticker}>
                        <td>
                          <div className="ticker-cell">
                            {h.ticker}{' '}
                            {h.is_cached && <span className="badge cached">キャッシュ</span>}
                          </div>
                          <div className="name-cell">{h.name}</div>
                        </td>
                        <td className="num">{fmtNumber(h.quantity)}</td>
                        <td className="num">{fmtMoney(h.avg_price, h.currency)}</td>
                        <td className="num">{fmtMoney(h.current_price, h.currency)}</td>
                        <td className="num">{fmtMoney(h.market_value, h.currency)}</td>
                        <td className={`num ${plClass(h.profit_loss)}`}>
                          {fmtSigned(h.profit_loss, h.currency)}
                        </td>
                        <td className={`num ${plClass(h.profit_loss)}`}>
                          {fmtPercent(h.profit_loss_percent)}
                        </td>
                        <td className="num">
                          <Link to={`/trade?ticker=${encodeURIComponent(h.ticker)}`}>取引</Link>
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
