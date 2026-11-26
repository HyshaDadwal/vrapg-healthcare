import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext.jsx'
import { useAuth } from './context/useAuth'
import ProtectedRoute from './routes/ProtectedRoute'
import AppLayout from './components/AppLayout'

import Login from './pages/Login'
import Register from './pages/Register'
import ResearcherDashboard from './pages/ResearcherDashboard'
import AdminDashboard from './pages/AdminDashboard'
import PatientDashboard from './pages/PatientDashboard'
import Unauthorized from './pages/Unauthorized'

import './App.css'

function HomeRedirect() {
  const { role, isAuthenticated, loading } = useAuth()

  if (loading) {
    return (
      <main className="auth-page">
        <p>Verifying your session...</p>
      </main>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  const dashboardPaths = {
    researcher: '/researcher',
    admin: '/admin',
    patient: '/patient',
  }

  return <Navigate to={dashboardPaths[role] || '/unauthorized'} replace />
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/unauthorized" element={<Unauthorized />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route
            path="/researcher"
            element={
              <ProtectedRoute allowedRoles={['researcher']} />
            }
          >
            <Route index element={<ResearcherDashboard />} />
          </Route>

          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['admin']} />
            }
          >
            <Route index element={<AdminDashboard />} />
          </Route>

          <Route
            path="/patient"
            element={
              <ProtectedRoute allowedRoles={['patient']} />
            }
          >
            <Route index element={<PatientDashboard />} />
          </Route>
        </Route>
      </Route>

      <Route path="/" element={<HomeRedirect />} />
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
