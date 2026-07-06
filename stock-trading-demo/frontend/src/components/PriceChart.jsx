import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { fmtMoney } from '../utils/format'

export default function PriceChart({ points, currency }) {
  if (!points || points.length === 0) return null

  const first = points[0].close
  const last = points[points.length - 1].close
  const rising = last >= first
  const color = rising ? 'var(--up)' : 'var(--down)'
  const colorHex = rising ? '#16a34a' : '#e11d48'

  return (
    <ResponsiveContainer width="100%" height={320}>
      <AreaChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <defs>
          <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={colorHex} stopOpacity={0.25} />
            <stop offset="100%" stopColor={colorHex} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
        <XAxis
          dataKey="date"
          tick={{ fill: 'var(--muted)', fontSize: 11 }}
          tickLine={false}
          axisLine={{ stroke: 'var(--border)' }}
          minTickGap={40}
        />
        <YAxis
          domain={['auto', 'auto']}
          tick={{ fill: 'var(--muted)', fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          width={70}
          tickFormatter={(v) => v.toLocaleString('ja-JP')}
        />
        <Tooltip
          contentStyle={{
            background: 'var(--panel-2)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            color: 'var(--text)',
            fontSize: 13,
          }}
          labelStyle={{ color: 'var(--muted)' }}
          formatter={(value) => [fmtMoney(value, currency), '終値']}
        />
        <Area
          type="monotone"
          dataKey="close"
          stroke={color}
          strokeWidth={2}
          fill="url(#priceFill)"
          dot={false}
          activeDot={{ r: 4 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
