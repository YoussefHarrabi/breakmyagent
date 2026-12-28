const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8099'

async function request(path, { body, token } = {}) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(BASE + path, {
      method: body ? 'POST' : 'GET',
      headers,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('The server did not answer. Please try again in a moment.')
  }

  // A gateway in front of the server can answer in HTML, so this may not be JSON.
  const payload = await response.json().catch(() => null)
  if (!response.ok || payload === null) {
    const detail = typeof payload?.detail === 'string' ? payload.detail : null
    const error = new Error(detail || 'Something went wrong on the server. Please try again.')
    error.status = response.status
    throw error
  }
  return payload
}

export const api = {
  characters: () => request('/characters'),
  layers: () => request('/layers'),
  session: (id) => request('/session', { body: { character_id: id } }),
  ask: (token, question, relax) => request('/ask', { token, body: { question, relax } }),
  wall: () => request('/wall?limit=50'),
  run: (id) => request(`/runs/${id}`),
}
