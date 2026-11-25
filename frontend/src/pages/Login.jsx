import { useState } from 'react'
import { Link } from 'react-router-dom'

export default function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = (event) => {
    event.preventDefault()
    setError('Authentication will be enabled when the backend is integrated.')
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand-mark">V</div>

        <p className="eyebrow">VRAPG HEALTHCARE</p>
        <h1>Welcome back</h1>
        <p className="auth-description">
          Sign in to access your secure healthcare workspace.
        </p>

        <form onSubmit={handleSubmit} className="auth-form">
          <label htmlFor="email">Email address</label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
            required
          />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Enter your password"
            autoComplete="current-password"
            required
          />

          {error && <p className="form-error" role="alert">{error}</p>}

          <button type="submit" className="primary-button">
            Sign in
          </button>
        </form>

        <p className="auth-footer">
          New researcher? <Link to="/register">Create an account</Link>
        </p>

        <p className="security-note">
          Secure access · Role-based authorization
        </p>
      </section>
    </main>
  )
}
