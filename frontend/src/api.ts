/** Set VITE_API_URL when the API is on another host. By default it is on port 8000 of this one. */
export const API_URL: string =
  import.meta.env.VITE_API_URL ?? `${location.protocol}//${location.hostname}:8000`

export const wsUrl = (token: string) =>
  `${API_URL.replace(/^http/, 'ws')}/ws?token=${encodeURIComponent(token)}`

/** Fired when the server rejects our token, so the app can return to the login screen. */
export const LOGGED_OUT = 'oilrig:logged-out'

export async function api<T>(path: string, token: string, body?: unknown): Promise<T> {
  const res = await fetch(API_URL + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (res.status === 401) window.dispatchEvent(new Event(LOGGED_OUT))
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : `The server returned an error (${res.status}).`)
  }
  return data as T
}
