import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useSim } from '../context/SimContext'
import { fmtDateTime, fmtMoney, fmtNumber } from '../utils/format'

export default function History() {
  const { sim } = useSim()
  const [trades, setTrades] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.getTradeHistory().then(setTrades).catch((e) => setError(e.message))
  }, [sim.active, sim.id])

  return (
    <div>
      <h1 className="page-title">取引履歴</h1>
      <p className="page-sub">これまでの売買履歴（新しい順）</p>

      {error && <div className="alert error">{error}</div>}

      <div className="card">
        {trades === null && !error ? (
          <div className="empty-state"><span className="spinner" /> 読み込み中...</div>
        ) : trades?.length === 0 ? (
          <div className="empty-state">
            <div className="big">📋</div>
            まだ取引がありません。<Link to="/trade">取引ページ</Link>から始めましょう。
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>日時</th>
                  <th>売買</th>
                  <th>銘柄</th>
                  <th className="num">株数</th>
                  <th className="num">約定単価</th>
                  <th className="num">約定金額</th>
                </tr>
              </thead>
              <tbody>
                {trades?.map((t) => (
                  <tr key={t.id}>
                    <td className="muted">{fmtDateTime(t.executed_at)}</td>
                    <td>
                      <span className={`badge ${t.side}`}>
                        {t.side === 'buy' ? '買い' : '売り'}
                      </span>
                    </td>
                    <td>
                      <div className="ticker-cell">{t.ticker}</div>
                      <div className="name-cell">{t.name}</div>
                    </td>
                    <td className="num">{fmtNumber(t.quantity)}</td>
                    <td className="num">{fmtMoney(t.price)}</td>
                    <td className="num">{fmtMoney(t.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
