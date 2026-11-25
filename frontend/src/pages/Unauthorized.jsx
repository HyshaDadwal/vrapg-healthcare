import { Link } from 'react-router-dom'
import { useAuth } from '../context/useAuth'

export default function Unauthorized() {
  const { role } = useAuth()

  return (
    <main className="auth-page">
      <section className="auth-card unauthorized-card">
        <div className="brand-mark">!</div>

        <p className="eyebrow">ACCESS RESTRICTED</p>
        <h1>Unauthorized access</h1>

        <p className="auth-description">
          You do not have permission to access this section of the healthcare
          workspace.
        </p>

        {role && (
          <p className="security-note">
            Your current role: <strong>{role}</strong>
          </p>
        )}

        <Link to="/" className="primary-button button-link">
          Return to dashboard
        </Link>

        <p className="auth-footer">
          Need a different account? <Link to="/login">Sign in again</Link>
        </p>
      </section>
    </main>
  )
}
