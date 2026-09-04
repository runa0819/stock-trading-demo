import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { fmtSpeed, fmtVirtualDate, useSim } from '../context/SimContext'

// 1営業日あたりの実時間（秒）のプリセット
const SPEEDS = [
  { sec: 5, label: '1日=5秒' },
  { sec: 2, label: '1日=2秒' },
  { sec: 1, label: '1日=1秒' },
  { sec: 0.5, label: '1日=0.5秒' },
  { sec: 0.2, label: '1日=0.2秒' },
]

export default function SimBar() {
  const { sim, setSim, running } = useSim()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [customSec, setCustomSec] = useState('')
  const [jumpDate, setJumpDate] = useState('')

  useEffect(() => {
    if (sim.active) setCustomSec(String(sim.seconds_per_day))
  }, [sim.id, sim.seconds_per_day, sim.active])

  if (!sim.active) return null

  const call = async (fn) => {
    setBusy(true)
    setError(null)
    try {
      setSim(await fn())
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const applyCustomSpeed = (e) => {
    e.preventDefault()
    const v = Number(customSec)
    if (!Number.isFinite(v) || v <= 0) {
      setError('速度は正の数で入力してください')
      return
    }
    call(() => api.simSpeed(v))
  }

  const exitSim = async () => {
    await call(() => api.simExit())
    navigate('/simulation')
  }

  const resetSim = async () => {
    if (!window.confirm('このセッションの保有・取引履歴を消去し、開始日・初期資金の状態に戻します。よろしいですか？')) return
    call(() => api.simReset())
  }

  const finished = sim.status === 'finished'
  const pct = Math.round((sim.progress ?? 0) * 100)

  return (
    <div className={`sim-bar${running ? ' running' : ''}`}>
      <div className="sim-bar-main">
        <div className="sim-clock">
          <div className="sim-clock-label">
            リプレイ中
            <span className={`sim-dot ${running ? 'on' : finished ? 'end' : 'off'}`} />
            {running ? '再生中' : finished ? '最終日' : '一時停止'}
          </div>
          <div className="sim-date">{fmtVirtualDate(sim.virtual_date)}</div>
          <div className="sim-meta">
            {sim.day_index + 1} / {sim.total_days} 営業日・{fmtSpeed(sim.seconds_per_day)}
          </div>
        </div>

        <div className="sim-controls">
          <button className="ghost" disabled={busy} onClick={() => call(() => api.simStep(-20))} title="20営業日戻る">⏪</button>
          <button className="ghost" disabled={busy} onClick={() => call(() => api.simStep(-1))} title="1営業日戻る">◀</button>
          {running ? (
            <button className="sim-play" disabled={busy} onClick={() => call(() => api.simPause())}>⏸ 一時停止</button>
          ) : (
            <button className="sim-play" disabled={busy || finished} onClick={() => call(() => api.simPlay())}>▶ 再生</button>
          )}
          <button className="ghost" disabled={busy} onClick={() => call(() => api.simStep(1))} title="1営業日進む">▶|</button>
          <button className="ghost" disabled={busy} onClick={() => call(() => api.simStep(20))} title="20営業日進む">⏩</button>
        </div>

        <div className="sim-speeds">
          {SPEEDS.map((s) => (
            <button
              key={s.sec}
              className={sim.seconds_per_day === s.sec ? 'active' : ''}
              disabled={busy}
              onClick={() => call(() => api.simSpeed(s.sec))}
            >
              {s.label}
            </button>
          ))}
          <form className="sim-custom" onSubmit={applyCustomSpeed}>
            <span>1日 =</span>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="600"
              value={customSec}
              onChange={(e) => setCustomSec(e.target.value)}
            />
            <span>秒</span>
            <button type="submit" className="ghost" disabled={busy}>適用</button>
          </form>
        </div>

        <div className="sim-right">
          <form
            className="sim-jump"
            onSubmit={(e) => {
              e.preventDefault()
              if (jumpDate) call(() => api.simSeek(jumpDate))
            }}
          >
            <input
              type="date"
              value={jumpDate}
              min={sim.start_date}
              max={sim.end_date}
              onChange={(e) => setJumpDate(e.target.value)}
            />
            <button type="submit" className="ghost" disabled={busy || !jumpDate}>移動</button>
          </form>
          <div className="flex gap-8">
            <button className="ghost" disabled={busy} onClick={resetSim}>やり直す</button>
            <button className="ghost" disabled={busy} onClick={exitSim}>リアルタイムに戻る</button>
          </div>
        </div>
      </div>

      <div className="sim-progress" title={`${pct}%`}>
        <div className="sim-progress-fill" style={{ width: `${pct}%` }} />
      </div>

      {error && <div className="alert error" style={{ margin: '8px 16px 12px' }}>{error}</div>}
    </div>
  )
}
