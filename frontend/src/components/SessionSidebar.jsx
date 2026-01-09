import React, { useState, useEffect, useCallback } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { Plus, MessageSquare, Trash2, Edit2, Check, X, Loader2 } from 'lucide-react'

const API_URL = 'http://localhost:8000'

function SessionSidebar({ currentSessionId, onSelectSession, onNewSession }) {
    const { token, isAuthenticated } = useAuth()
    const [sessions, setSessions] = useState([])
    const [loading, setLoading] = useState(false)
    const [editingId, setEditingId] = useState(null)
    const [editTitle, setEditTitle] = useState('')
    const [creating, setCreating] = useState(false)

    // Fetch sessions on mount
    useEffect(() => {
        if (isAuthenticated && token) {
            fetchSessions()
        }
    }, [isAuthenticated, token])

    const fetchSessions = async () => {
        setLoading(true)
        try {
            const response = await fetch(`${API_URL}/api/sessions`, {
                headers: { 'Authorization': `Bearer ${token}` }
            })
            if (response.ok) {
                const data = await response.json()
                setSessions(data)
            }
        } catch (error) {
            console.error('Error fetching sessions:', error)
        } finally {
            setLoading(false)
        }
    }

    const createSession = async () => {
        if (creating) return
        setCreating(true)

        try {
            const response = await fetch(`${API_URL}/api/sessions`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ title: 'New Chat' })
            })
            if (response.ok) {
                const newSession = await response.json()
                setSessions(prev => [newSession, ...prev])
                // Clear any localStorage for this new session (just in case)
                localStorage.removeItem(`chat_messages_${newSession.id}`)
                // Select the new session - this will trigger WebSocket reconnect and clear chat
                onNewSession(newSession.id)
            }
        } catch (error) {
            console.error('Error creating session:', error)
        } finally {
            setCreating(false)
        }
    }

    const updateSession = async (sessionId, title) => {
        if (!title.trim()) {
            setEditingId(null)
            return
        }

        try {
            const response = await fetch(`${API_URL}/api/sessions/${sessionId}`, {
                method: 'PUT',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ title: title.trim() })
            })
            if (response.ok) {
                setSessions(prev => prev.map(s =>
                    s.id === sessionId ? { ...s, title: title.trim() } : s
                ))
            }
        } catch (error) {
            console.error('Error updating session:', error)
        } finally {
            setEditingId(null)
        }
    }

    const deleteSession = async (sessionId) => {
        try {
            const response = await fetch(`${API_URL}/api/sessions/${sessionId}`, {
                method: 'DELETE',
                headers: { 'Authorization': `Bearer ${token}` }
            })
            if (response.ok) {
                setSessions(prev => prev.filter(s => s.id !== sessionId))
                if (currentSessionId === sessionId) {
                    onSelectSession(null)
                }
            }
        } catch (error) {
            console.error('Error deleting session:', error)
        }
    }

    const handleSessionClick = (sessionId) => {
        if (editingId) return
        if (sessionId !== currentSessionId) {
            onSelectSession(sessionId)
        }
    }

    if (!isAuthenticated) return null

    return (
        <div className="flex flex-col h-full">
            {/* New Chat Button */}
            <button
                onClick={createSession}
                disabled={creating}
                className="flex items-center justify-center gap-2 mx-3 mt-3 mb-2 px-4 py-3 bg-gradient-to-r from-cyan-500 to-blue-500 hover:from-cyan-400 hover:to-blue-400 rounded-xl font-medium transition-all shadow-lg shadow-cyan-500/20 disabled:opacity-50"
            >
                {creating ? (
                    <Loader2 size={18} className="animate-spin" />
                ) : (
                    <Plus size={18} />
                )}
                <span>New Chat</span>
            </button>

            {/* Sessions List */}
            <div className="flex-1 overflow-y-auto px-3 space-y-1 py-2">
                {loading && (
                    <div className="flex items-center justify-center py-8">
                        <Loader2 className="animate-spin text-gray-500" size={24} />
                    </div>
                )}

                {!loading && sessions.length === 0 && (
                    <div className="text-center py-8 text-gray-500 text-sm">
                        No conversations yet
                    </div>
                )}

                {sessions.map((session) => (
                    <div
                        key={session.id}
                        className={`group relative flex items-center gap-2 px-3 py-2.5 rounded-lg cursor-pointer transition-all ${currentSessionId === session.id
                            ? 'bg-white/10 border border-white/10'
                            : 'hover:bg-white/5'
                            }`}
                        onClick={() => handleSessionClick(session.id)}
                    >
                        <MessageSquare size={16} className="text-gray-400 flex-shrink-0" />

                        {editingId === session.id ? (
                            <div className="flex-1 flex items-center gap-1">
                                <input
                                    type="text"
                                    value={editTitle}
                                    onChange={(e) => setEditTitle(e.target.value)}
                                    onKeyDown={(e) => {
                                        if (e.key === 'Enter') updateSession(editingId, editTitle)
                                        if (e.key === 'Escape') setEditingId(null)
                                    }}
                                    className="flex-1 bg-dark-800 border border-white/10 rounded px-2 py-1 text-sm focus:outline-none focus:border-cyan-500"
                                    autoFocus
                                    onClick={(e) => e.stopPropagation()}
                                />
                                <button
                                    onClick={(e) => { e.stopPropagation(); updateSession(editingId, editTitle) }}
                                    className="p-1 hover:bg-white/10 rounded"
                                >
                                    <Check size={14} className="text-green-400" />
                                </button>
                                <button
                                    onClick={(e) => { e.stopPropagation(); setEditingId(null) }}
                                    className="p-1 hover:bg-white/10 rounded"
                                >
                                    <X size={14} className="text-red-400" />
                                </button>
                            </div>
                        ) : (
                            <>
                                <span className="flex-1 text-sm truncate text-gray-300">
                                    {session.title || 'Untitled'}
                                </span>
                                <div className="hidden group-hover:flex items-center gap-1">
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation()
                                            setEditingId(session.id)
                                            setEditTitle(session.title || '')
                                        }}
                                        className="p-1 hover:bg-white/10 rounded"
                                    >
                                        <Edit2 size={14} className="text-gray-400" />
                                    </button>
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation()
                                            deleteSession(session.id)
                                        }}
                                        className="p-1 hover:bg-white/10 rounded"
                                    >
                                        <Trash2 size={14} className="text-red-400" />
                                    </button>
                                </div>
                            </>
                        )}
                    </div>
                ))}
            </div>
        </div>
    )
}

export default SessionSidebar
