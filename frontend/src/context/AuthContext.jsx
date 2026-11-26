import { useEffect, useState } from 'react'
import { AuthContext } from './AuthContext.js'

const TOKEN_KEY = 'vrapg_access_token'

async function parseResponse(response) {
  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const error = new Error(data.error || 'Something went wrong.')
    error.status = response.status
    throw error
  }

  return data
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(
    () => Boolean(sessionStorage.getItem(TOKEN_KEY))
  )
  useEffect(() => {
    const token = sessionStorage.getItem(TOKEN_KEY)

    if (!token) {
      return
    }

    let cancelled = false

    async function verifySession() {
      try {
        const response = await fetch('/api/auth/me', {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        })

        const data = await parseResponse(response)

        if (!cancelled) {
          setUser(data.user)
        }
      } catch {
        if (!cancelled) {
          sessionStorage.removeItem(TOKEN_KEY)
          setUser(null)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    verifySession()

    return () => {
      cancelled = true
    }
  }, [])

  const login = async (email, password) => {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ email, password }),
    })

    const data = await parseResponse(response)

    if (!data.access_token || !data.user) {
      throw new Error('Invalid authentication response.')
    }

    sessionStorage.setItem(TOKEN_KEY, data.access_token)
    setUser(data.user)

    return data.user
  }

  const register = async (email, password) => {
    const response = await fetch('/api/auth/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ email, password }),
    })

    return parseResponse(response)
  }

  const logout = () => {
    sessionStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }

  const value = {
    user,
    role: user?.role ?? null,
    loading,
    isAuthenticated: Boolean(user),
    login,
    register,
    logout,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
