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

  // ---------- ヒストリカル・リプレイ ----------
  getSimState: () => request('/api/simulation/state'),
  getSimSessions: () => request('/api/simulation/sessions'),
  createSimSession: (body) =>
    request('/api/simulation/sessions', { method: 'POST', body: JSON.stringify(body) }),
  activateSimSession: (id) =>
    request(`/api/simulation/sessions/${id}/activate`, { method: 'POST' }),
  deleteSimSession: (id) =>
    request(`/api/simulation/sessions/${id}`, { method: 'DELETE' }),
  simPlay: () => request('/api/simulation/play', { method: 'POST' }),
  simPause: () => request('/api/simulation/pause', { method: 'POST' }),
  simSpeed: (secondsPerDay) =>
    request('/api/simulation/speed', {
      method: 'POST',
      body: JSON.stringify({ seconds_per_day: secondsPerDay }),
    }),
  simStep: (days) =>
    request('/api/simulation/step', { method: 'POST', body: JSON.stringify({ days }) }),
  simSeek: (date) =>
    request('/api/simulation/seek', { method: 'POST', body: JSON.stringify({ date }) }),
  simReset: () => request('/api/simulation/reset', { method: 'POST' }),
  simExit: () => request('/api/simulation/exit', { method: 'POST' }),
}
