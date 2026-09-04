import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api } from '../api/client'

/**
 * リプレイ（過去株価再生）の状態を全画面で共有する。
 *
 * サーバー側は仮想時計を「基準点＋速度」で持っているので、
 * ここでは一定間隔で /api/simulation/state を取りに行くだけでよい。
 * ポーリング間隔は再生速度に合わせて調整する（1日=1秒なら約0.3秒ごと）。
 */
const SimContext = createContext(null)

const INACTIVE = { active: false }

export function SimProvider({ children }) {
  const [sim, setSim] = useState(INACTIVE)
  const [ready, setReady] = useState(false)

  const refresh = useCallback(async () => {
    try {
      setSim(await api.getSimState())
    } catch {
      // バックエンド停止中などはリアルタイムモード扱いのままにする
    } finally {
      setReady(true)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  const running = sim.active && sim.status === 'running'

  useEffect(() => {
    if (!running) return undefined
    const ms = Math.min(2000, Math.max(200, (sim.seconds_per_day * 1000) / 3))
    const t = setInterval(refresh, ms)
    return () => clearInterval(t)
  }, [running, sim.seconds_per_day, refresh])

  const value = useMemo(
    () => ({ sim, setSim, refresh, ready, running }),
    [sim, refresh, ready, running],
  )
  return <SimContext.Provider value={value}>{children}</SimContext.Provider>
}

export function useSim() {
  const ctx = useContext(SimContext)
  if (!ctx) throw new Error('useSim must be used within SimProvider')
  return ctx
}

const WEEKDAYS = ['日', '月', '火', '水', '木', '金', '土']

/** "2000-02-14" → "2000年2月14日（月）" */
export function fmtVirtualDate(iso) {
  if (!iso) return '—'
  const [y, m, d] = iso.split('-').map(Number)
  const w = WEEKDAYS[new Date(y, m - 1, d).getDay()]
  return `${y}年${m}月${d}日（${w}）`
}

/** 1営業日あたりの秒数を人間向けの表現にする */
export function fmtSpeed(secondsPerDay) {
  if (secondsPerDay == null) return '—'
  if (secondsPerDay >= 1) return `1日 = ${Number(secondsPerDay.toFixed(2))}秒`
  return `1秒 = ${Number((1 / secondsPerDay).toFixed(1))}日`
}
