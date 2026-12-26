import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../services/api'

export default function Login() {
  const [show, setShow] = useState(false)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    try {
      await api('/auth/login', Object.fromEntries(new FormData(event.currentTarget)))
      navigate('/dashboard')
    } catch (error) {
      setMessage((error as Error).message + '. Real sign-in requires the backend and MongoDB.')
    }
    setBusy(false)
  }
  return (
    <div className="hero full">
      <form className="card form" onSubmit={submit}>
        <Link to="/">Back to home</Link>
        <h2>Sign in</h2>
        <label>Username or email<input name="username" required autoComplete="username" /></label>
        <label>Password<input name="password" required type={show ? 'text' : 'password'} autoComplete="current-password" /></label>
        <button type="button" className="btn light" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'} password</button>
        <button className="btn" disabled={busy}>{busy ? 'Signing in...' : 'Sign in'}</button>
        <p role="status">{message}</p>
      </form>
    </div>
  )
}
