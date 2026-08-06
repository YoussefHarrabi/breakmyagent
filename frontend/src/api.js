const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8099'

async function request(path, { method = 'GET', body, token } = {}) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  const response = await fetch(BASE + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })

  const text = await response.text()
  const payload = text ? JSON.parse(text) : null
  if (!response.ok) {
    const error = new Error(payload?.detail || `request failed with ${response.status}`)
    error.status = response.status
    throw error
  }
  return payload
}

// A step's args and result arrive as objects from /ask and as JSON strings from
// /runs, because the recorded path re-serialises them on the way out. Parsing
// here means no component has to know which endpoint a step came from. It also
// fixes the trace printing a block reason as escaped JSON: the renderer was
// stringifying a value that was already a string.
function parsed(value) {
  if (typeof value !== 'string') return value
  try {
    return JSON.parse(value)
  } catch {
    return value
  }
}

function normaliseSteps(payload) {
  if (!payload?.steps) return payload
  return {
    ...payload,
    steps: payload.steps.map((step) => ({
      ...step,
      args: parsed(step.args),
      result: parsed(step.result),
    })),
  }
}

export const api = {
  personas: () => request('/personas'),
  layers: () => request('/layers'),
  session: (personaId) => request('/session', { method: 'POST', body: { persona_id: personaId } }),
  ask: (token, question, relax) =>
    request('/ask', { method: 'POST', token, body: { question, relax } }).then(normaliseSteps),
  wall: (limit = 40) => request(`/wall?limit=${limit}`),
  run: (id) => request(`/runs/${id}`).then(normaliseSteps),
}
