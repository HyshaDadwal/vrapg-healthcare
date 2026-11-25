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
        <span className="brand-mark">V</span>
        <span>
          <strong>VRAPG</strong>
          <small>Healthcare Platform</small>
        </span>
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
