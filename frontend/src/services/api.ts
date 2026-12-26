// All requests to Flask go through this function
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const options = body === undefined ? undefined
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
  const response = await fetch(`/api${path}`, options).catch(() => { throw new Error('Backend is not reachable') })
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) throw new Error(data?.error ?? 'Backend is not reachable')
  return data as T
}
