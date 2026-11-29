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
          © {new Date().getFullYear()} AuraHealth · Decentralized Healthcare Intelligence & Clinical Record Exchange
        </p>
        <div className="footer-badges">
          <span className="footer-pill">HIPAA & GDPR Compliant Architecture</span>
          <span className="footer-pill">Blockchain Verified</span>
        </div>
      </footer>
    </div>
  )
}
