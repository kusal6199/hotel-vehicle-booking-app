export function bookingFilterQuery(entries) {
  const params = new URLSearchParams()
  for (const [key, value] of entries) {
    const trimmed = value.trim()
    if (trimmed) params.set(key, trimmed)
  }
  return params
}
