import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useSim } from '../context/SimContext'
import { fmtMoney, fmtPercent, fmtSigned, plClass } from '../utils/format'

const POLL_MS = 30_000

export default function Watchlist() {
  const { sim } = useSim()
  const [items, setItems] = useState(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [updatedAt, setUpdatedAt] = useState(null)

  const load = useCallback(async () => {
    try {
      setItems(await api.getWatchlist())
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

  const add = async (e) => {
    e.preventDefault()
    if (!input.trim()) return
    setBusy(true)
    setError(null)
    try {
      await api.addWatchlist(input.trim())
      setInput('')
      await load()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const remove = async (ticker) => {
    try {
      await api.removeWatchlist(ticker)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <h1 className="page-title">ウォッチリスト</h1>
      <p className="page-sub">
        気になる銘柄の現在値と前日比をまとめて確認（30秒ごとに自動更新
        {updatedAt && ` ／ 最終更新 ${updatedAt.toLocaleTimeString('ja-JP')}`}）
      </p>

      <form className="flex gap-8 mb-12" onSubmit={add}>
        <input
          placeholder="銘柄コードを追加（7203, AAPL など）"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          style={{ width: 280 }}
        />
        <button type="submit" disabled={busy || !input.trim()}>
          {busy ? <span className="spinner" /> : '追加'}
        </button>
      </form>

      {error && <div className="alert error">{error}</div>}

      <div className="card mt-16">
        {items === null ? (
          <div className="empty-state"><span className="spinner" /> 読み込み中...</div>
        ) : items.length === 0 ? (
          <div className="empty-state">
            <div className="big">⭐</div>
            ウォッチリストは空です。銘柄コードを入力して追加してください。
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>銘柄</th>
                  <th className="num">現在値</th>
                  <th className="num">前日比</th>
                  <th className="num">前日比（％）</th>
                  <th></th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {items.map((w) => (
                  <tr key={w.ticker}>
                    <td>
                      <div className="ticker-cell">
                        {w.ticker}{' '}
                        {w.is_cached && <span className="badge cached">キャッシュ</span>}
                      </div>
                      <div className="name-cell">{w.name}</div>
                    </td>
                    <td className="num">{fmtMoney(w.price, w.currency)}</td>
                    <td className={`num ${plClass(w.change)}`}>{fmtSigned(w.change, w.currency)}</td>
                    <td className={`num ${plClass(w.change_percent)}`}>{fmtPercent(w.change_percent)}</td>
                    <td className="num">
                      <Link to={`/trade?ticker=${encodeURIComponent(w.ticker)}`}>チャート・取引</Link>
                    </td>
                    <td className="num">
                      <button className="danger-ghost" onClick={() => remove(w.ticker)}>削除</button>
                    </td>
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
