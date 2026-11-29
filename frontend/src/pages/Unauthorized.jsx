import { Link } from 'react-router-dom'
import { useAuth } from '../context/useAuth'

export default function Unauthorized() {
  const { role } = useAuth()

  return (
    <main className="auth-page">
      <section className="auth-card" style={{ textAlign: 'center' }}>
        <div className="brand-mark" style={{ margin: '0 auto 20px', background: 'linear-gradient(135deg, #e11d48, #be123c)' }}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{ width: 22, height: 22 }}>
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
        </div>

        <p className="eyebrow" style={{ color: '#e11d48' }}>SECURITY RESTRICTION</p>
        <h1 style={{ fontSize: 24, marginBottom: 8 }}>Access Denied</h1>

        <p className="auth-description">
          You do not have permission to view this section of the clinical platform. Ensure your role is granted access in the governance registry.
        </p>

        {role && (
          <p className="security-note" style={{ justifyContent: 'center', margin: '20px 0' }}>
            Current Authenticated Role: <strong style={{ color: 'var(--slate-800)', textTransform: 'capitalize' }}>{role}</strong>
          </p>
        )}

        <Link to="/" className="primary-button" style={{ width: '100%', textDecoration: 'none', marginTop: 12 }}>
          Return to Authorized Dashboard
        </Link>

        <p className="auth-footer" style={{ marginTop: 20 }}>
          Need different credentials? <Link to="/login">Sign in with another account</Link>
        </p>
      </section>
    </main>
  )
}
