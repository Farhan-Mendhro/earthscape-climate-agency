import { Globe } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import Circuit from '../components/Circuit'

// Shared shell for public pages: sticky translucent navbar, circuit lines, footer
export default function PublicLayout() {
  return (
    <div className="site">
      <Circuit side="left" />
      <Circuit side="right" />
      <div className="nav-bar">
        <nav className="wrap">
          <Link to="/" className="brand"><Globe /> EarthScape</Link>
          <div className="links">
            <NavLink to="/overview">Overview</NavLink>
            <NavLink to="/features">Features</NavLink>
            <NavLink to="/about">About</NavLink>
            <NavLink to="/dashboard">Dashboard</NavLink>
          </div>
          <Link className="btn" to="/login">Sign in</Link>
        </nav>
      </div>
      <div className="site-body">
        <Outlet />
      </div>
      <footer className="center">EarthScape Climate Agency — university project</footer>
    </div>
  )
}
