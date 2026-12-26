import { useState, type FormEvent } from 'react'
import { api } from '../services/api'

export default function Feedback() {
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    setBusy(true)
    try {
      await api('/feedback', Object.fromEntries(new FormData(form)))
      form.reset()
      setMessage('Feedback saved.')
    } catch (error) {
      setMessage('Not saved: ' + (error as Error).message + '. Saving requires the backend and sign-in.')
    }
    setBusy(false)
  }
  return (
    <form className="card form" onSubmit={submit}>
      <label>Category<select name="category" required><option value="">Choose one</option><option>Bug</option><option>Suggestion</option><option>Support</option></select></label>
      <label>Subject<input name="subject" required maxLength={100} /></label>
      <label>Message<textarea name="message" required minLength={10} maxLength={1000} rows={6} /></label>
      <button className="btn" disabled={busy}>{busy ? 'Sending...' : 'Submit'}</button>
      <p role="status">{message}</p>
    </form>
  )
}
