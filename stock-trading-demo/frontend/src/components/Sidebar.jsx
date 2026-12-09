import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', icon: '📊', label: 'ダッシュボード' },
  { to: '/trade', icon: '📈', label: '取引' },
  { to: '/portfolio', icon: '💼', label: 'ポートフォリオ' },
  { to: '/watchlist', icon: '⭐', label: 'ウォッチリスト' },
  { to: '/history', icon: '📋', label: '取引履歴' },
  { to: '/simulation', icon: '⏮', label: 'リプレイ' },
]

export default function Sidebar() {
  return (
    <nav className="sidebar">
      <div className="brand">
        株トレード<span>デモ</span>
        <small>PAPER TRADING SIMULATOR</small>
      </div>
      {links.map((l) => (
        <NavLink key={l.to} to={l.to} end={l.to === '/'} className="nav-link">
          <span className="icon">{l.icon}</span>
          <span className="label-text">{l.label}</span>
        </NavLink>
      ))}
      <div className="footer-note">
        学習用デモアプリです。実際の証券取引は行われません。株価データ: Yahoo Finance (yfinance)
      </div>
    </nav>
  )
}
