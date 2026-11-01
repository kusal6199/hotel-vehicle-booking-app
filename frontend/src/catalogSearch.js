// Only send filters understood by the public catalog API.
export function catalogSearchPath(type, location, capacity) {
  const params = new URLSearchParams()
  if (location.trim()) params.set('location', location.trim())
  if (capacity) params.set(type === 'hotels' ? 'guests' : 'seats', capacity)
  return `/${type}${params.size ? `?${params}` : ''}`
}
