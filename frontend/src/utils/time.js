export function formatDateTime(isoStr) {
  if (!isoStr) return '-'
  // Treat as UTC (database stores UTC), auto-convert to local time
  const d = new Date(isoStr + 'Z')
  if (isNaN(d.getTime())) {
    return isoStr.slice(0, 16).replace('T', ' ')
  }
  const pad = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
