import { useEffect, useState } from 'react'
import { api } from './api'

// Preview shows the sample; a signed-in user gets database data
export function useData<T>(path: string, sample: T, preview: boolean) {
  const [data, setData] = useState<T | null>(preview ? sample : null)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!preview) api<T>(path).then(setData).catch((e: Error) => setError(e.message))
  }, [path, preview])
  return { data, error }
}
