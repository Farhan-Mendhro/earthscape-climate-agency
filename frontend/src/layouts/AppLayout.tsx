import { useEffect, useState } from 'react'
import { Bell, Globe, LayoutDashboard, MessageSquare } from 'lucide-react'
import { Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import type { User } from '../types'

export default function AppLayout() {
  const title = useLocation().pathname.slice(1)
  const navigate = useNavigate()
  const [user, setUser] = useState<User | null>()   // undefined = still checking

  useEffect(() => {
    api<User>('/auth/me').then(setUser).catch(() => setUser(null))
  }, [])

  if (user === undefined) return <main>Loading...</main>
  // Preview is allowed only on the Vite development server
  if (user === null && !import.meta.env.DEV) return <Navigate to="/login" replace />

  async function logout() {
    try {
      await api('/auth/logout', {})
      navigate('/')
    } catch (error) {
      alert((error as Error).message)
    }
  }

  return (
    <div className="app">
      <aside>
        <NavLink to="/" className="brand"><Globe /> EarthScape</NavLink>
        <NavLink to="/dashboard"><LayoutDashboard size={18} /> Dashboard</NavLink>
        <NavLink to="/alerts"><Bell size={18} /> Alerts</NavLink>
        <NavLink to="/feedback"><MessageSquare size={18} /> Feedback</NavLink>
        {user && <button className="btn" onClick={logout}>Sign out</button>}
      </aside>
      <main>
        <div className="app-container">
          {!user && <p className="notice">PREVIEW MODE — SAMPLE DATA ONLY</p>}
          <header className="row">
            <h1 className="title">{title}</h1>
            <span className="pill">{user ? `${user.username} | ${user.role}` : 'Role: not signed in'}</span>
          </header>
          <Outlet context={user} />
        </div>
      </main>
    </div>
  )
}
