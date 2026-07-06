import { useState } from 'react'
import { api } from '../api/client'
import { fmtMoney, fmtNumber } from '../utils/format'

export default function TradePanel({ quote, account, holding, onTraded }) {
  const [quantity, setQuantity] = useState(100)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null) // {type, text}

  const qty = Number(quantity) || 0
  const estimated = quote ? quote.price * qty : 0
  const heldQty = holding?.quantity ?? 0
  const cash = account?.cash_balance ?? 0
  const cantBuy = !quote || qty <= 0 || estimated > cash
  const cantSell = !quote || qty <= 0 || qty > heldQty

  const execute = async (side) => {
    setBusy(true)
    setMessage(null)
    try {
      const res = await api.executeTrade(quote.ticker, side, qty)
      setMessage({
        type: 'success',
        text: `${side === 'buy' ? '買い' : '売り'}注文が約定しました: ${res.ticker} ${fmtNumber(res.quantity)}株 @ ${fmtMoney(res.price, quote.currency)}（合計 ${fmtMoney(res.total, quote.currency)}）`,
      })
      onTraded?.()
    } catch (e) {
      setMessage({ type: 'error', text: e.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h3 className="section-title">注文パネル</h3>

      {!quote && <p className="muted">銘柄を検索すると注文できます。</p>}

      {quote && (
        <>
          <div className="flex-between mb-12">
            <span className="muted">現金残高</span>
            <strong>{fmtMoney(cash, 'JPY')}</strong>
          </div>
          <div className="flex-between mb-12">
            <span className="muted">保有株数</span>
            <strong>{fmtNumber(heldQty)} 株</strong>
          </div>

          <label className="muted" style={{ fontSize: 12, fontWeight: 600 }}>
            株数
          </label>
          <input
            type="number"
            min="1"
            step="1"
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            style={{ width: '100%', margin: '6px 0 12px' }}
          />

          <div className="flex-between mb-12">
            <span className="muted">概算約定金額</span>
            <strong>{fmtMoney(estimated, quote.currency)}</strong>
          </div>

          {quote.currency !== 'JPY' && (
            <div className="alert info">
              この銘柄は {quote.currency} 建てです。デモでは現金残高から同じ数値で計算します（為替換算なし）。
            </div>
          )}

          <div className="flex gap-8">
            <button
              className="buy-btn"
              style={{ flex: 1 }}
              disabled={busy || cantBuy}
              onClick={() => execute('buy')}
            >
              買い
            </button>
            <button
              className="sell-btn"
              style={{ flex: 1 }}
              disabled={busy || cantSell}
              onClick={() => execute('sell')}
            >
              売り
            </button>
          </div>

          {qty > 0 && estimated > cash && (
            <div className="alert error">残高不足のため買い注文できません。</div>
          )}
          {qty > 0 && qty > heldQty && heldQty > 0 && (
            <div className="alert info">売り注文は保有 {fmtNumber(heldQty)} 株までです。</div>
          )}
        </>
      )}

      {message && <div className={`alert ${message.type}`}>{message.text}</div>}
    </div>
  )
}
