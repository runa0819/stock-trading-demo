export default function StatCard({ label, value, sub, subClass = 'muted', valueClass = '' }) {
  return (
    <div className="card stat-card">
      <div className="label">{label}</div>
      <div className={`value ${valueClass}`}>{value}</div>
      {sub != null && <div className={`sub ${subClass}`}>{sub}</div>}
    </div>
  )
}
