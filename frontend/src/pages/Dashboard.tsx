import { useOutletContext } from 'react-router-dom'
import Panels from '../components/Panels'
import { sample } from '../data/demo'
import { useData } from '../services/useData'
import type { DashboardData, User } from '../types'

export default function Dashboard() {
  const preview = useOutletContext<User | null>() === null
  const { data, error } = useData<DashboardData>('/dashboard', sample, preview)
  if (!data) return <p role="status">{error || 'Loading...'}</p>
  return <Panels data={data} tag={preview ? 'SAMPLE DATA' : 'DATABASE DATA'} />
}
