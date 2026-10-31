export async function adminApi(path, method = 'GET', data) {
  const token = document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || ''
  const response = await fetch(`/api/administration/${path}`, method === 'GET' ? {} : { method, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token }, body: JSON.stringify(data) })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.detail || Object.values(result).flat().join(' ') || 'Request failed.')
  return result
}
