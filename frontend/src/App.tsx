import { Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import PublicLayout from './layouts/PublicLayout'
import About from './pages/About'
import Alerts from './pages/Alerts'
import Dashboard from './pages/Dashboard'
import Features from './pages/Features'
import Feedback from './pages/Feedback'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Overview from './pages/Overview'

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/" element={<Landing />} />
        <Route path="/overview" element={<Overview />} />
        <Route path="/features" element={<Features />} />
        <Route path="/about" element={<About />} />
        <Route path="*" element={<Landing />} />
      </Route>
      <Route path="/login" element={<Login />} />
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/feedback" element={<Feedback />} />
      </Route>
    </Routes>
  )
}
