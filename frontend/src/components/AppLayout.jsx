import { Outlet } from 'react-router-dom'
import Navbar from './Navbar'

export default function AppLayout() {
  return (
    <div className="app-layout">
      <Navbar />

      <div className="app-content">
        <Outlet />
      </div>

      <footer className="app-footer">
        <p>
          VRAPG Healthcare · Secure Healthcare Information Exchange
        </p>
      </footer>
    </div>
  )
}
