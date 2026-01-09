import React, { useState, useEffect, useCallback } from 'react'
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from './contexts/AuthContext'
import ChatInterface from './components/ChatInterface'
import GraphVisualization from './components/GraphVisualization'
import StatsPanel from './components/StatsPanel'
import SessionSidebar from './components/SessionSidebar'
import Login from './pages/Login'
import Register from './pages/Register'
import { MessageSquare, Network, BarChart3, Zap, LogOut, User, ChevronDown, Loader2, Trash2, RefreshCw } from 'lucide-react'

const API_URL = 'http://localhost:8000'

function ProtectedRoute({ children }) {
    const { isAuthenticated, loading } = useAuth()

    if (loading) {
        return (
            <div className="min-h-screen bg-dark-950 flex items-center justify-center">
                <Loader2 className="animate-spin text-primary-400" size={32} />
            </div>
        )
    }

    if (!isAuthenticated) {
        return <Navigate to="/login" replace />
    }

    return children
}

function MainApp() {
    const { user, token, logout } = useAuth()
    const navigate = useNavigate()
    const [activeTab, setActiveTab] = useState('chat')
    const [ws, setWs] = useState(null)
    const [graphData, setGraphData] = useState({ nodes: [], edges: [], stats: {} })
    const [stats, setStats] = useState({ total_checks: 0, contradictions_found: 0, contradiction_rate: 0, history: [] })
    const [isConnected, setIsConnected] = useState(false)
    const [currentSessionId, setCurrentSessionId] = useState(null)
    const [showUserMenu, setShowUserMenu] = useState(false)
    const [isClearing, setIsClearing] = useState(false)

    // Connect WebSocket
    useEffect(() => {
        if (!token) return

        let websocket = null
        let reconnectTimeout = null

        const connect = () => {
            const wsUrl = currentSessionId
                ? `ws://localhost:8000/ws?token=${token}&session_id=${currentSessionId}`
                : `ws://localhost:8000/ws?token=${token}`

            websocket = new WebSocket(wsUrl)

            websocket.onopen = () => {
                console.log('WebSocket connected')
                setIsConnected(true)
                setWs(websocket)
            }

            websocket.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data)

                    switch (data.type) {
                        case 'graph_update':
                            setGraphData(data.data)
                            break
                        case 'stats':
                            setStats(data.data)
                            break
                    }
                } catch (err) {
                    console.error('WebSocket message error:', err)
                }
            }

            websocket.onclose = () => {
                setIsConnected(false)
                setWs(null)
                reconnectTimeout = setTimeout(connect, 3000)
            }

            websocket.onerror = (error) => {
                console.error('WebSocket error:', error)
            }
        }

        connect()

        return () => {
            if (websocket) websocket.close()
            if (reconnectTimeout) clearTimeout(reconnectTimeout)
        }
    }, [token, currentSessionId])

    const sendMessage = useCallback((message) => {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'user_message', message }))
        }
    }, [ws])

    const clearConversation = useCallback(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'clear_conversation' }))
        }
    }, [ws])

    const handleSelectSession = useCallback((sessionId) => {
        setCurrentSessionId(sessionId)
    }, [])

    const handleNewSession = useCallback((sessionId) => {
        setCurrentSessionId(sessionId)
    }, [])

    const handleLogout = async () => {
        await logout()
        navigate('/login')
    }

    // Clear memory (graph + stats + conversation + localStorage) - FULL WIPE
    const handleClearMemory = async () => {
        setIsClearing(true)
        try {
            // Clear backend knowledge graph and stats
            await fetch(`${API_URL}/api/clear`, {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` }
            })

            // Send clear to WebSocket to reset backend conversation state
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: 'clear_conversation' }))
            }

            // Clear ALL localStorage chat keys
            const keysToRemove = []
            for (let i = 0; i < localStorage.length; i++) {
                const key = localStorage.key(i)
                if (key && key.startsWith('chat_messages_')) {
                    keysToRemove.push(key)
                }
            }
            keysToRemove.forEach(key => localStorage.removeItem(key))

            // Force page reload for guaranteed clean state
            // This ensures all React state, WebSocket connections, and any cached data is cleared
            window.location.reload()
        } catch (error) {
            console.error('Error clearing memory:', error)
            setIsClearing(false)
        }
    }

    const navItems = [
        { id: 'chat', icon: MessageSquare, label: 'Chat', color: 'from-cyan-500 to-blue-500' },
        { id: 'graph', icon: Network, label: 'Knowledge Graph', color: 'from-violet-500 to-purple-500' },
        { id: 'stats', icon: BarChart3, label: 'Statistics', color: 'from-pink-500 to-rose-500' },
    ]

    return (
        <div className="flex h-screen bg-dark-950 text-white overflow-hidden">
            {/* Background */}
            <div className="fixed inset-0 bg-gradient-to-br from-dark-950 via-dark-900 to-dark-950 pointer-events-none" />

            {/* Session Sidebar */}
            <div className="relative z-20 w-64 bg-dark-900/80 backdrop-blur border-r border-white/5 flex flex-col">
                <div className="flex items-center gap-3 p-4 border-b border-white/5">
                    <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 via-blue-500 to-violet-500 flex items-center justify-center">
                        <Zap size={22} className="text-white" />
                    </div>
                    <span className="font-bold text-lg">Auto-Align</span>
                </div>

                <div className="flex-1 overflow-hidden">
                    <SessionSidebar
                        currentSessionId={currentSessionId}
                        onSelectSession={handleSelectSession}
                        onNewSession={handleNewSession}
                    />
                </div>

                {/* User Menu */}
                <div className="p-3 border-t border-white/5">
                    <div className="relative">
                        <button
                            onClick={() => setShowUserMenu(!showUserMenu)}
                            className="w-full flex items-center gap-3 p-2 hover:bg-white/5 rounded-lg transition-colors"
                        >
                            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-500 to-purple-500 flex items-center justify-center">
                                <User size={16} />
                            </div>
                            <span className="flex-1 text-left text-sm truncate">{user?.name || user?.email}</span>
                            <ChevronDown size={16} className={`transition-transform ${showUserMenu ? 'rotate-180' : ''}`} />
                        </button>

                        {showUserMenu && (
                            <div className="absolute bottom-full left-0 right-0 mb-1 bg-dark-800 border border-white/10 rounded-lg overflow-hidden shadow-xl">
                                <button
                                    onClick={handleClearMemory}
                                    disabled={isClearing}
                                    className="w-full flex items-center gap-2 px-3 py-2 hover:bg-white/5 transition-colors text-amber-400 text-sm"
                                >
                                    {isClearing ? <Loader2 size={16} className="animate-spin" /> : <Trash2 size={16} />}
                                    <span>Clear Memory</span>
                                </button>
                                <button
                                    onClick={handleLogout}
                                    className="w-full flex items-center gap-2 px-3 py-2 hover:bg-white/5 transition-colors text-red-400 text-sm"
                                >
                                    <LogOut size={16} />
                                    <span>Sign out</span>
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Navigation Sidebar */}
            <div className="relative z-20 w-16 bg-dark-900/80 backdrop-blur border-r border-white/5 flex flex-col items-center py-4 gap-2">
                {navItems.map((item) => {
                    const Icon = item.icon
                    const isActive = activeTab === item.id
                    return (
                        <button
                            key={item.id}
                            onClick={() => setActiveTab(item.id)}
                            title={item.label}
                            className={`group relative p-3 rounded-xl transition-all duration-200 ${isActive
                                ? `bg-gradient-to-r ${item.color} shadow-lg`
                                : 'hover:bg-white/5'
                                }`}
                        >
                            <Icon
                                size={22}
                                className={`${isActive
                                    ? 'text-white'
                                    : 'text-gray-400 group-hover:text-white'
                                    } transition-all`}
                            />
                            <div className="absolute left-full ml-2 px-2 py-1 bg-dark-800 text-white text-xs rounded-lg opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity whitespace-nowrap z-50 border border-white/10">
                                {item.label}
                            </div>
                        </button>
                    )
                })}

                {/* Connection Status */}
                <div className="mt-auto px-3" title={isConnected ? 'Connected' : 'Disconnected'}>
                    <div className={`w-3 h-3 rounded-full ${isConnected ? 'bg-emerald-400' : 'bg-red-400'}`} />
                </div>
            </div>

            {/* Main Content */}
            <div className="flex-1 flex flex-col relative z-10 min-w-0">
                <header className="bg-dark-900/80 backdrop-blur border-b border-white/5 px-6 py-4">
                    <div className="flex items-center justify-between">
                        <div>
                            <h1 className="text-2xl font-bold">
                                <span className="bg-gradient-to-r from-cyan-400 via-blue-400 to-violet-400 bg-clip-text text-transparent">
                                    Dialectical Hallucination Detector
                                </span>
                            </h1>
                            <p className="text-sm text-gray-400 mt-0.5">
                                Real-time knowledge graph with contradiction detection
                            </p>
                        </div>
                        <div className="hidden md:flex items-center gap-4">
                            <div className="flex items-center gap-4 px-4 py-2 bg-dark-800/50 rounded-xl border border-white/5">
                                <div className="flex items-center gap-2 text-sm">
                                    <Network size={16} className="text-violet-400" />
                                    <span className="text-gray-400">Nodes:</span>
                                    <span className="font-semibold text-white">{graphData.nodes?.length || 0}</span>
                                </div>
                                <div className="w-px h-4 bg-white/10" />
                                <div className="flex items-center gap-2 text-sm">
                                    <BarChart3 size={16} className="text-cyan-400" />
                                    <span className="text-gray-400">Checks:</span>
                                    <span className="font-semibold text-white">{stats.total_checks || 0}</span>
                                </div>
                            </div>
                            <button
                                onClick={handleClearMemory}
                                disabled={isClearing}
                                className="flex items-center gap-2 px-4 py-2 bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 hover:border-red-500/50 rounded-xl text-red-400 hover:text-red-300 transition-all text-sm font-medium disabled:opacity-50"
                                title="Wipe all LLM knowledge and reset the knowledge graph"
                            >
                                {isClearing ? <Loader2 size={16} className="animate-spin" /> : <Trash2 size={16} />}
                                <span>Wipe Memory</span>
                            </button>
                        </div>
                    </div>
                </header>

                {/* Tab Content - All tabs stay mounted to preserve state */}
                <div className="flex-1 overflow-hidden relative">
                    <div className={activeTab === 'chat' ? 'h-full' : 'hidden'}>
                        <ChatInterface
                            ws={ws}
                            sendMessage={sendMessage}
                            clearConversation={clearConversation}
                            isConnected={isConnected}
                            sessionId={currentSessionId}
                        />
                    </div>
                    <div className={activeTab === 'graph' ? 'h-full' : 'hidden'}>
                        <GraphVisualization graphData={graphData} />
                    </div>
                    <div className={activeTab === 'stats' ? 'h-full' : 'hidden'}>
                        <StatsPanel stats={stats} graphStats={graphData.stats} />
                    </div>
                </div>
            </div>
        </div>
    )
}

function App() {
    return (
        <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/*" element={<ProtectedRoute><MainApp /></ProtectedRoute>} />
        </Routes>
    )
}

export default App
