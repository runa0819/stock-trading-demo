import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { fmtSpeed, fmtVirtualDate, useSim } from '../context/SimContext'
import { fmtMoney } from '../utils/format'

// よく使う相場イベントのプリセット
const PRESETS = [
  { label: 'ITバブル崩壊（2000〜2003）', start: '2000-01-01', end: '2003-12-31', tickers: '7203, 6758' },
  { label: '小泉相場（2003〜2007）', start: '2003-04-01', end: '2007-12-31', tickers: '7203, 8306' },
  { label: 'リーマンショック（2007〜2010）', start: '2007-06-01', end: '2010-12-31', tickers: '7203, 8306' },
  { label: 'アベノミクス（2012〜2018）', start: '2012-11-01', end: '2018-12-31', tickers: '7203, 9984' },
  { label: 'コロナショック（2020〜2021）', start: '2020-01-01', end: '2021-12-31', tickers: '7203, AAPL' },
]

const today = new Date().toISOString().slice(0, 10)

export default function Simulation() {
  const { sim, setSim, refresh } = useSim()
  const navigate = useNavigate()

  const [form, setForm] = useState({
    start_date: '2000-01-01',
    end_date: '2005-12-31',
    seconds_per_day: '1',
    initial_cash: '1000000',
    tickers: '7203, 6758',
  })
  const [sessions, setSessions] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const loadSessions = useCallback(async () => {
    try {
      setSessions(await api.getSimSessions())
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => {
    loadSessions()
  }, [loadSessions, sim.id, sim.active])

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const applyPreset = (p) => {
    setForm((f) => ({ ...f, start_date: p.start, end_date: p.end, tickers: p.tickers }))
  }

  const create = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const body = {
        start_date: form.start_date,
        end_date: form.end_date,
        seconds_per_day: Number(form.seconds_per_day),
        initial_cash: Number(form.initial_cash),
        tickers: form.tickers.split(',').map((t) => t.trim()).filter(Boolean),
      }
      const state = await api.createSimSession(body)
      setSim(state)
      await loadSessions()
      navigate('/trade')
    } catch (e2) {
      setError(e2.message)
    } finally {
      setBusy(false)
    }
  }

  const activate = async (id) => {
    setBusy(true)
    setError(null)
    try {
      setSim(await api.activateSimSession(id))
      await loadSessions()
      navigate('/trade')
    } catch (e2) {
      setError(e2.message)
    } finally {
      setBusy(false)
    }
  }

  const remove = async (id) => {
    if (!window.confirm('このセッションと、その中の取引履歴を削除します。よろしいですか？')) return
    setBusy(true)
    try {
      await api.deleteSimSession(id)
      await refresh()
      await loadSessions()
    } catch (e2) {
      setError(e2.message)
    } finally {
      setBusy(false)
    }
  }

  const exitSim = async () => {
    setBusy(true)
    try {
      setSim(await api.simExit())
      await loadSessions()
    } catch (e2) {
      setError(e2.message)
    } finally {
      setBusy(false)
    }
  }

  const secPerDay = Number(form.seconds_per_day)
  const estMinutes =
    Number.isFinite(secPerDay) && secPerDay > 0
      ? estimateMinutes(form.start_date, form.end_date, secPerDay)
      : null

  return (
    <div>
      <h1 className="page-title">ヒストリカル・リプレイ</h1>
      <p className="page-sub">
        過去の任意の時点から株価を再生し、当時の値動きを見ながら売買を練習できます。
        未来の株価は表示されないため、実際のトレードと同じ条件で判断する練習になります。
      </p>

      {error && <div className="alert error">{error}</div>}

      {sim.active && (
        <div className="alert info">
          現在 <strong>{fmtVirtualDate(sim.virtual_date)}</strong> のリプレイ中です（{fmtSpeed(sim.seconds_per_day)}）。
          画面上部のバーで再生・停止・速度変更ができます。
          <button className="ghost" style={{ marginLeft: 12 }} onClick={exitSim} disabled={busy}>
            リアルタイムに戻る
          </button>
        </div>
      )}

      <div className="card mb-12">
        <h3 className="section-title">新しいリプレイを開始</h3>

        <div className="preset-row">
          {PRESETS.map((p) => (
            <button key={p.label} className="ghost" onClick={() => applyPreset(p)}>
              {p.label}
            </button>
          ))}
        </div>

        <form className="sim-form" onSubmit={create}>
          <label>
            <span>開始日</span>
            <input type="date" value={form.start_date} min="1990-01-01" max={today}
                   onChange={set('start_date')} required />
          </label>
          <label>
            <span>終了日</span>
            <input type="date" value={form.end_date} min="1990-01-02" max={today}
                   onChange={set('end_date')} required />
          </label>
          <label>
            <span>速度（1営業日あたりの秒数）</span>
            <input type="number" step="0.05" min="0.05" max="600"
                   value={form.seconds_per_day} onChange={set('seconds_per_day')} required />
          </label>
          <label>
            <span>初期資金</span>
            <input type="number" step="10000" min="10000"
                   value={form.initial_cash} onChange={set('initial_cash')} required />
          </label>
          <label className="wide">
            <span>銘柄（カンマ区切り・あとから追加もできます）</span>
            <input value={form.tickers} onChange={set('tickers')}
                   placeholder="7203, 6758, AAPL" />
          </label>

          <div className="sim-form-footer">
            <div className="muted">
              {estMinutes != null && (
                <>この設定だと全期間の再生に約 <strong>{estMinutes}</strong> かかります。</>
              )}
              <br />
              日足のみ対応です（分足は Yahoo Finance が直近30〜60日ぶんしか配信していないため）。
            </div>
            <button type="submit" disabled={busy}>
              {busy ? <span className="spinner" /> : 'この設定で開始'}
            </button>
          </div>
        </form>
        <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>
          ※ 開始時に指定銘柄の日足を一括ダウンロードします（数千日ぶんで数秒かかります）。
          以降は何倍速で再生してもインターネット通信は発生しません。
        </div>
      </div>

      <div className="card">
        <h3 className="section-title">保存済みセッション</h3>
        {sessions.length === 0 ? (
          <div className="empty-state">まだセッションがありません。</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>期間</th>
                  <th>現在の仮想日</th>
                  <th className="num">進捗</th>
                  <th className="num">現金残高</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {sessions.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <div className="ticker-cell">
                        {s.start_date} 〜 {s.end_date}
                        {s.is_active && <span className="badge active-badge">選択中</span>}
                      </div>
                      <div className="name-cell">{fmtSpeed(s.seconds_per_day)}</div>
                    </td>
                    <td>{fmtVirtualDate(s.virtual_date)}</td>
                    <td className="num">{s.day_index + 1} / {s.total_days}</td>
                    <td className="num">{fmtMoney(s.cash_balance, 'JPY')}</td>
                    <td className="num">
                      <div className="flex gap-8" style={{ justifyContent: 'flex-end' }}>
                        {!s.is_active && (
                          <button className="ghost" disabled={busy} onClick={() => activate(s.id)}>
                            再開
                          </button>
                        )}
                        <button className="ghost danger" disabled={busy} onClick={() => remove(s.id)}>
                          削除
                        </button>
                      </div>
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

/** 全期間を再生しきるのにかかる実時間のざっくり見積もり */
function estimateMinutes(start, end, secPerDay) {
  const s = new Date(start)
  const e = new Date(end)
  if (Number.isNaN(s) || Number.isNaN(e) || e <= s) return null
  const businessDays = Math.round(((e - s) / 86400000) * (5 / 7))
  const totalSec = businessDays * secPerDay
  if (totalSec < 90) return `${Math.round(totalSec)}秒`
  if (totalSec < 5400) return `${Math.round(totalSec / 60)}分`
  return `${(totalSec / 3600).toFixed(1)}時間`
}
