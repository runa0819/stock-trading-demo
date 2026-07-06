// 通貨表示: JPY は整数、その他は小数2桁
export function fmtMoney(value, currency = 'JPY') {
  if (value == null) return '—'
  const opts =
    currency === 'JPY'
      ? { style: 'currency', currency: 'JPY', maximumFractionDigits: 0 }
      : { style: 'currency', currency, maximumFractionDigits: 2 }
  try {
    return new Intl.NumberFormat('ja-JP', opts).format(value)
  } catch {
    return value.toLocaleString('ja-JP')
  }
}

export function fmtNumber(value) {
  if (value == null) return '—'
  return value.toLocaleString('ja-JP')
}

// 符号付きで表示（+92.5 / -176）
export function fmtSigned(value, currency) {
  if (value == null) return '—'
  const sign = value > 0 ? '+' : ''
  return sign + (currency ? fmtMoney(value, currency) : value.toLocaleString('ja-JP'))
}

export function fmtPercent(value) {
  if (value == null) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(2)}%`
}

export function plClass(value) {
  if (value == null || value === 0) return 'muted'
  return value > 0 ? 'up' : 'down'
}

export function fmtDateTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z')
  return d.toLocaleString('ja-JP', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}
