import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'

export default function Navbar() {
  const { user, role, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  const dashboardPaths = {
    researcher: '/researcher',
    admin: '/admin',
    patient: '/patient',
  }

  const dashboardPath = dashboardPaths[role]

  return (
    <header className="app-header">
      <Link to={dashboardPath || '/'} className="navbar-brand">
        <div className="brand-mark">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
          </svg>
        </div>
        <div className="brand-title">
          <strong>AuraHealth</strong>
          <small>Clinical Exchange Platform</small>
        </div>
      </Link>

      <div className="navbar-actions">
        <div className="navbar-user">
          <span className="user-avatar">
            {(user?.email?.[0] || role?.[0] || 'U').toUpperCase()}
          </span>

          <span className="user-details">
            <strong>{user?.email || 'Platform User'}</strong>
            <small>{role || 'Guest'}</small>
          </span>
        </div>

        <button
          type="button"
          className="logout-button"
          onClick={handleLogout}
        >
          Sign out
        </button>
      </div>
    </header>
  )
}
