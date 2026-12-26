import { useOutletContext } from 'react-router-dom'
import { alerts } from '../data/demo'
import { useData } from '../services/useData'
import type { Alert, User } from '../types'

export default function Alerts() {
  const preview = useOutletContext<User | null>() === null
  const { data, error } = useData<Alert[]>('/alerts', alerts, preview)
  if (!data) return <p role="status">{error || 'Loading...'}</p>
  if (data.length === 0) return <p>No alerts yet.</p>
  return (
    <>
      {data.map((a) => (
        <article className="card" key={a.title + a.date}>
          <div className="row"><h3>{a.title}</h3><span className={`pill ${a.severity}`}>{a.severity}</span></div>
          <p>{a.text}</p><p>{a.region} | {a.date}</p><em>{preview ? 'SAMPLE DATA' : 'DATABASE DATA'}</em>
        </article>
      ))}
    </>
  )
}
