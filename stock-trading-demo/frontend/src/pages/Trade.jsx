import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { fmtVirtualDate, useSim } from '../context/SimContext'
import PriceChart from '../components/PriceChart'
import TradePanel from '../components/TradePanel'
import { fmtMoney, fmtPercent, fmtSigned, plClass } from '../utils/format'

const PERIODS = [
  { key: '1mo', label: '1ヶ月' },
  { key: '3mo', label: '3ヶ月' },
  { key: '6mo', label: '6ヶ月' },
  { key: '1y', label: '1年' },
]

export default function Trade() {
  const { sim } = useSim()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialTicker = searchParams.get('ticker') || ''

  const [input, setInput] = useState(initialTicker)
  const [period, setPeriod] = useState('3mo')
  const [quote, setQuote] = useState(null)
  const [history, setHistory] = useState(null)
  const [account, setAccount] = useState(null)
  const [holding, setHolding] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [watchMsg, setWatchMsg] = useState(null)

  const loadAccountAndHolding = useCallback(async (ticker) => {
    const [acct, portfolio] = await Promise.all([api.getAccount(), api.getPortfolio()])
    setAccount(acct)
    setHolding(ticker ? portfolio.holdings.find((h) => h.ticker === ticker) ?? null : null)
  }, [])

  const search = useCallback(
    async (ticker, targetPeriod) => {
      if (!ticker.trim()) return
      setLoading(true)
      setError(null)
      setWatchMsg(null)
      try {
        const q = await api.getPrice(ticker.trim())
        const h = await api.getHistory(q.ticker, targetPeriod)
        setQuote(q)
        setHistory(h)
        setSearchParams({ ticker: q.ticker }, { replace: true })
        await loadAccountAndHolding(q.ticker)
      } catch (e) {
        setError(e.message)
        setQuote(null)
        setHistory(null)
      } finally {
        setLoading(false)
      }
    },
    [loadAccountAndHolding, setSearchParams],
  )

  useEffect(() => {
    if (initialTicker) search(initialTicker, period)
    else loadAccountAndHolding(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // リプレイ中は仮想日が進むたびに、表示中の銘柄の株価・チャートを取り直す
  useEffect(() => {
    if (!sim.active || !quote) return undefined
    let cancelled = false
    ;(async () => {
      try {
        const q = await api.getPrice(quote.ticker)
        const h = await api.getHistory(quote.ticker, period)
        if (cancelled) return
        setQuote(q)
        setHistory(h)
        await loadAccountAndHolding(q.ticker)
      } catch (e) {
        if (!cancelled) setError(e.message)
      }
    })()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sim.active, sim.virtual_date])

  const changePeriod = async (p) => {
    setPeriod(p)
    if (quote) {
      try {
        setHistory(await api.getHistory(quote.ticker, p))
      } catch (e) {
        setError(e.message)
      }
    }
  }

  const addToWatchlist = async () => {
    try {
      await api.addWatchlist(quote.ticker)
      setWatchMsg({ type: 'success', text: `${quote.ticker} をウォッチリストに追加しました` })
    } catch (e) {
      setWatchMsg({ type: e.status === 409 ? 'info' : 'error', text: e.message })
    }
  }

  return (
    <div>
      <h1 className="page-title">取引</h1>
      <p className="page-sub">
        {sim.active
          ? `${fmtVirtualDate(sim.virtual_date)} 時点の株価で売買します。チャートもこの日までしか表示されません（例: 7203 / 9984.T / AAPL）`
          : '銘柄コードを入力して株価チャートを確認し、仮想資金で売買できます（例: 7203 / 9984.T / AAPL）'}
      </p>

      <form
        className="flex gap-8 mb-12"
        onSubmit={(e) => {
          e.preventDefault()
          search(input, period)
        }}
      >
        <input
          placeholder="銘柄コード（7203, AAPL など）"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          style={{ width: 280 }}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          {loading ? <span className="spinner" /> : '検索'}
        </button>
      </form>

      {error && <div className="alert error">{error}</div>}

      {quote && (
        <div className="trade-layout mt-16">
          <div className="card">
            <div className="flex-between mb-12" style={{ flexWrap: 'wrap', gap: 12 }}>
              <div>
                <div className="flex gap-8" style={{ alignItems: 'baseline' }}>
                  <span style={{ fontSize: 20, fontWeight: 700 }}>{quote.ticker}</span>
                  <span className="muted">{quote.name}</span>
                  {quote.is_cached && (
                    <span className="badge cached" title="通信エラーのためキャッシュ値を表示しています">
                      キャッシュ値
                    </span>
                  )}
                </div>
                <div className="flex gap-12" style={{ alignItems: 'baseline' }}>
                  <span style={{ fontSize: 28, fontWeight: 700 }}>
                    {fmtMoney(quote.price, quote.currency)}
                  </span>
                  <span className={plClass(quote.change)} style={{ fontWeight: 600 }}>
                    {fmtSigned(quote.change, quote.currency)}（{fmtPercent(quote.change_percent)}）
                  </span>
                </div>
                <div className="muted" style={{ fontSize: 11 }}>
                  {quote.as_of ? `${quote.as_of} の終値（前営業日比）` : '前日終値比'}
                </div>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-end' }}>
                <div className="period-tabs">
                  {PERIODS.map((p) => (
                    <button
                      key={p.key}
                      className={period === p.key ? 'active' : ''}
                      onClick={() => changePeriod(p.key)}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
                <button className="ghost" onClick={addToWatchlist}>⭐ ウォッチリストに追加</button>
              </div>
            </div>
            {watchMsg && <div className={`alert ${watchMsg.type}`}>{watchMsg.text}</div>}
            <PriceChart points={history?.points} currency={quote.currency} />
          </div>

          <TradePanel
            quote={quote}
            account={account}
            holding={holding}
            onTraded={() => loadAccountAndHolding(quote.ticker)}
          />
        </div>
      )}

      {!quote && !error && (
        <div className="card empty-state mt-16">
          <div className="big">🔍</div>
          銘柄コードを入力して検索してください。<br />
          日本株は「7203」のように4桁コードだけでも検索できます（自動で .T を補完）。
        </div>
      )}
    </div>
  )
}
