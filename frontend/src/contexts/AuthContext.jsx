import React, { createContext, useContext, useState, useEffect, useCallback } from 'react'

const API_URL = 'http://localhost:8000'

const AuthContext = createContext(null)

export function useAuth() {
    const ctx = useContext(AuthContext)
    if (!ctx) {
        throw new Error('useAuth must be used within an AuthProvider')
    }
    return ctx
}

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null)
    const [token, setToken] = useState(() => localStorage.getItem('auth_token'))
    const [loading, setLoading] = useState(true)

    const isAuthenticated = !!user

    // Check current auth status on mount / token change
    useEffect(() => {
        if (!token) {
            setLoading(false)
            return
        }

        const checkAuth = async () => {
            try {
                const res = await fetch(`${API_URL}/api/auth/me`, {
                    headers: { 'Authorization': `Bearer ${token}` }
                })
                if (res.ok) {
                    const data = await res.json()
                    setUser(data)
                } else {
                    // Token expired or invalid
                    localStorage.removeItem('auth_token')
                    setToken(null)
                    setUser(null)
                }
            } catch {
                console.error('Auth check failed')
            } finally {
                setLoading(false)
            }
        }

        checkAuth()
    }, [token])

    const login = useCallback(async (email, password) => {
        const res = await fetch(`${API_URL}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        })

        if (!res.ok) {
            const err = await res.json().catch(() => ({}))
            throw new Error(err.detail || 'Login failed')
        }

        const data = await res.json()
        localStorage.setItem('auth_token', data.access_token)
        setToken(data.access_token)
        setUser(data.user)
    }, [])

    const register = useCallback(async (name, email, password) => {
        const res = await fetch(`${API_URL}/api/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, password })
        })

        if (!res.ok) {
            const err = await res.json().catch(() => ({}))
            throw new Error(err.detail || 'Registration failed')
        }

        const data = await res.json()
        localStorage.setItem('auth_token', data.access_token)
        setToken(data.access_token)
        setUser(data.user)
    }, [])

    const logout = useCallback(async () => {
        try {
            await fetch(`${API_URL}/api/auth/logout`, {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` }
            })
        } catch {
            // Logout endpoint failed, still clear local state
        }
        localStorage.removeItem('auth_token')
        setToken(null)
        setUser(null)
    }, [token])

    const value = {
        user,
        token,
        loading,
        isAuthenticated,
        login,
        register,
        logout
    }

    return (
        <AuthContext.Provider value={value}>
            {children}
        </AuthContext.Provider>
    )
}

export default AuthContext
