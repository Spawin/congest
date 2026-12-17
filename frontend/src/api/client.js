/**
 * Client HTTP de l'API. Authentification par cookie de session (HttpOnly) :
 * le frontend ne manipule jamais de token, il renvoie seulement le jeton CSRF.
 */

export class ApiError extends Error {
  constructor(status, code, detail, payload) {
    super(detail)
    this.status = status
    this.code = code
    this.payload = payload
  }
}

let onUnauthenticated = () => {}

export function setUnauthenticatedHandler(handler) {
  onUnauthenticated = handler
}

function readCookie(name) {
  const entry = document.cookie.split('; ').find((item) => item.startsWith(`${name}=`))
  return entry ? decodeURIComponent(entry.split('=')[1]) : ''
}

function describeFieldErrors(payload) {
  return Object.entries(payload || {})
    .map(([field, messages]) => `${field} : ${[].concat(messages).join(' ')}`)
    .join(' | ')
}

async function request(method, url, body) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (method !== 'GET') headers['X-CSRFToken'] = readCookie('csrftoken')

  const response = await fetch(`/api${url}`, {
    method,
    headers,
    credentials: 'same-origin',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (response.status === 204) return null

  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const code = payload.code || 'error'
    if (code === 'not_authenticated') onUnauthenticated()
    throw new ApiError(response.status, code, payload.detail || describeFieldErrors(payload) || 'Erreur inattendue.', payload)
  }
  return payload
}

export const api = {
  get: (url, params) => request('GET', params ? `${url}?${new URLSearchParams(params)}` : url),
  post: (url, body = {}) => request('POST', url, body),
  delete: (url) => request('DELETE', url),
}
