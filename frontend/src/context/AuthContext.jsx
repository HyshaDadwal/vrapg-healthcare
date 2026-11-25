import { useState } from 'react'
import { AuthContext } from './AuthContext.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const savedUser = sessionStorage.getItem('vrapg_user')
      return savedUser ? JSON.parse(savedUser) : null
    } catch {
      sessionStorage.removeItem('vrapg_user')
      return null
    }
  })

  const login = (userData) => {
    setUser(userData)
    sessionStorage.setItem('vrapg_user', JSON.stringify(userData))
  }

  const logout = () => {
    setUser(null)
    sessionStorage.removeItem('vrapg_user')
  }

  const value = {
    user,
    role: user?.role ?? null,
    isAuthenticated: Boolean(user),
    login,
    logout,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
