const BASE_URL = 'http://localhost:8000'

class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new ApiError('バックエンドに接続できません（uvicorn が起動しているか確認してください）', 0)
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : `エラーが発生しました (HTTP ${res.status})`
    throw new ApiError(message, res.status)
  }
  return data
}

export const api = {
  getPrice: (ticker) => request(`/api/stocks/${encodeURIComponent(ticker)}/price`),
  getHistory: (ticker, period) =>
    request(`/api/stocks/${encodeURIComponent(ticker)}/history?period=${period}`),
  executeTrade: (ticker, side, quantity) =>
    request('/api/trades', {
      method: 'POST',
      body: JSON.stringify({ ticker, side, quantity }),
    }),
  getTradeHistory: () => request('/api/trades/history'),
  getPortfolio: () => request('/api/portfolio'),
  getAccount: () => request('/api/account'),
  resetAccount: () => request('/api/account/reset', { method: 'POST' }),
  getWatchlist: () => request('/api/watchlist'),
  addWatchlist: (ticker) =>
    request('/api/watchlist', { method: 'POST', body: JSON.stringify({ ticker }) }),
  removeWatchlist: (ticker) =>
    request(`/api/watchlist/${encodeURIComponent(ticker)}`, { method: 'DELETE' }),
}
