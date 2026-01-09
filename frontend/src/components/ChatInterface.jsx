import React, { useState, useEffect, useRef, useCallback } from 'react'
import { Send, Trash2, AlertTriangle, CheckCircle2, Loader2, Sparkles, Bot, User, Settings, ChevronDown, Cpu } from 'lucide-react'

const API_URL = 'http://localhost:8000'

function ChatInterface({ ws, sendMessage, clearConversation, isConnected, sessionId }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isThinking, setIsThinking] = useState(false)
  const [models, setModels] = useState([])
  const [currentModel, setCurrentModel] = useState('')
  const [showModelSelect, setShowModelSelect] = useState(false)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  // Track current session to prevent race conditions
  const currentSessionRef = useRef(sessionId)
  const storageKey = `chat_messages_${sessionId || 'default'}`

  // Load messages when session changes - this runs FIRST
  useEffect(() => {
    // Update ref immediately
    currentSessionRef.current = sessionId

    // Load messages for this session
    const key = `chat_messages_${sessionId || 'default'}`
    try {
      const saved = localStorage.getItem(key)
      setMessages(saved ? JSON.parse(saved) : [])
    } catch {
      setMessages([])
    }
    setIsThinking(false)
    setInput('')
  }, [sessionId])

  // Save messages to localStorage - only save if session hasn't changed
  useEffect(() => {
    // Only save if we're still on the same session
    if (currentSessionRef.current === sessionId && messages.length > 0) {
      try {
        localStorage.setItem(storageKey, JSON.stringify(messages))
      } catch (e) {
        console.error('Error saving messages:', e)
      }
    }
  }, [messages, storageKey, sessionId])

  // Fetch models on mount
  useEffect(() => {
    const fetchModels = async () => {
      try {
        const response = await fetch(`${API_URL}/api/models`)
        if (response.ok) {
          const data = await response.json()
          setModels(data.models || [])
          setCurrentModel(data.current || '')
        }
      } catch (error) {
        console.error('Error fetching models:', error)
      }
    }
    fetchModels()
  }, [])

  // Handle WebSocket messages
  useEffect(() => {
    if (!ws) return

    const handleMessage = (event) => {
      try {
        const data = JSON.parse(event.data)

        switch (data.type) {
          case 'bot_response':
            setIsThinking(false)
            setMessages(prev => [...prev, {
              role: 'assistant',
              content: data.data.message,
              wasBlocked: data.data.was_blocked,
              contradictions: data.data.contradictions || [],
              originalDraft: data.data.original_draft,
              timestamp: new Date().toISOString()
            }])
            break
          case 'thinking':
            setIsThinking(true)
            break
          case 'session_messages':
            if (data.data?.messages) {
              setMessages(data.data.messages.map(msg => ({
                role: msg.role,
                content: msg.content,
                timestamp: msg.created_at,
                wasBlocked: msg.was_blocked || false,
                contradictions: msg.contradictions || []
              })))
            }
            break
          case 'clear':
            setMessages([])
            // Also clear localStorage for current session
            localStorage.removeItem(storageKey)
            break
        }
      } catch (error) {
        console.error('Error parsing message:', error)
      }
    }

    ws.addEventListener('message', handleMessage)
    return () => ws.removeEventListener('message', handleMessage)
  }, [ws])

  const handleSend = useCallback((e) => {
    e.preventDefault()
    if (!input.trim() || !isConnected || isThinking) return

    const userMessage = input.trim()
    setMessages(prev => [...prev, {
      role: 'user',
      content: userMessage,
      timestamp: new Date().toISOString()
    }])
    setInput('')
    setIsThinking(true)
    sendMessage(userMessage)
  }, [input, isConnected, isThinking, sendMessage])

  const handleClear = useCallback(() => {
    setMessages([])
    localStorage.removeItem(storageKey)
    clearConversation()
  }, [clearConversation, storageKey])

  const handleModelChange = async (modelId) => {
    try {
      const response = await fetch(`${API_URL}/api/models/${encodeURIComponent(modelId)}`, {
        method: 'POST'
      })
      if (response.ok) {
        setCurrentModel(modelId)
      }
    } catch (error) {
      console.error('Error changing model:', error)
    }
    setShowModelSelect(false)
  }

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isThinking])

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus()
  }, [sessionId])

  const formatTime = (timestamp) => {
    if (!timestamp) return ''
    return new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  const selectedModelName = models.find(m => m.id === currentModel)?.name || 'Select Model'

  return (
    <div className="flex flex-col h-full bg-dark-950">
      {/* Header with Model Selector */}
      <div className="flex items-center justify-between px-6 py-3 border-b border-white/5 bg-dark-900/50">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-500 to-blue-500 flex items-center justify-center">
            <Sparkles size={18} className="text-white" />
          </div>
          <div>
            <h2 className="font-medium text-white">Conversation</h2>
            <p className="text-xs text-gray-500">{messages.length} messages</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Model Selector */}
          <div className="relative">
            <button
              onClick={() => setShowModelSelect(!showModelSelect)}
              className="flex items-center gap-2 px-3 py-1.5 bg-dark-800 hover:bg-dark-700 border border-white/10 rounded-lg text-sm transition-colors"
            >
              <Cpu size={14} className="text-violet-400" />
              <span className="text-gray-300 max-w-[100px] truncate hidden sm:inline">{selectedModelName}</span>
              <ChevronDown size={14} className={`text-gray-400 transition-transform ${showModelSelect ? 'rotate-180' : ''}`} />
            </button>

            {showModelSelect && (
              <div className="absolute right-0 mt-1 w-72 bg-dark-800 border border-white/10 rounded-xl shadow-2xl z-50 py-2 max-h-80 overflow-y-auto">
                <div className="px-3 py-1 text-xs text-gray-500 font-medium">Select Model</div>
                {models.map((model) => (
                  <button
                    key={model.id}
                    onClick={() => handleModelChange(model.id)}
                    className={`w-full text-left px-3 py-2.5 hover:bg-white/5 transition-colors ${model.id === currentModel ? 'bg-violet-500/10 border-l-2 border-violet-500' : ''
                      }`}
                  >
                    <div className="text-sm font-medium text-white">{model.name}</div>
                    <div className="text-xs text-gray-500">{model.description}</div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Clear Button */}
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleClear}
              className="flex items-center gap-2 px-3 py-1.5 text-sm text-gray-400 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-all"
            >
              <Trash2 size={14} />
              <span className="hidden sm:inline">Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
        {messages.length === 0 && !isThinking && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center max-w-sm">
              <div className="w-16 h-16 mx-auto mb-4 rounded-xl bg-gradient-to-br from-cyan-500/10 to-violet-500/10 flex items-center justify-center">
                <Sparkles size={32} className="text-cyan-500" />
              </div>
              <h3 className="font-medium text-white mb-2">Start a Conversation</h3>
              <p className="text-sm text-gray-500">
                Share facts and I'll build a knowledge graph. Any contradictions will be automatically detected.
              </p>
              <p className="text-xs text-gray-600 mt-3">
                Model: <span className="text-violet-400">{selectedModelName}</span>
              </p>
            </div>
          </div>
        )}

        <div className="space-y-4 max-w-4xl mx-auto">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
            >
              <div className={`flex-shrink-0 w-8 h-8 rounded-lg flex items-center justify-center ${msg.role === 'user'
                ? 'bg-gradient-to-br from-violet-500 to-purple-500'
                : 'bg-gradient-to-br from-cyan-500 to-blue-500'
                }`}>
                {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
              </div>

              <div className={`flex flex-col max-w-[75%] ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                <div className={`px-4 py-2.5 rounded-2xl ${msg.role === 'user'
                  ? 'bg-violet-500/20 border border-violet-500/20 text-white rounded-br-sm'
                  : 'bg-dark-800/80 text-gray-100 rounded-bl-sm border border-white/5'
                  }`}>
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                </div>

                <div className="flex items-center gap-2 mt-1.5 px-1">
                  <span className="text-xs text-gray-600">{formatTime(msg.timestamp)}</span>

                  {msg.role === 'assistant' && (
                    msg.wasBlocked ? (
                      <div className="flex items-center gap-1 text-amber-500">
                        <AlertTriangle size={12} />
                        <span className="text-xs font-medium">Modified</span>
                      </div>
                    ) : (
                      <div className="flex items-center gap-1 text-emerald-500">
                        <CheckCircle2 size={12} />
                        <span className="text-xs">Verified</span>
                      </div>
                    )
                  )}
                </div>

                {msg.contradictions && msg.contradictions.length > 0 && (
                  <div className="mt-2 p-3 bg-amber-500/10 border border-amber-500/20 rounded-lg max-w-full">
                    <p className="text-xs text-amber-400 font-medium mb-1.5">Conflicts:</p>
                    <div className="space-y-1">
                      {msg.contradictions.map((c, i) => (
                        <p key={i} className="text-xs text-amber-300/80 font-mono">{c}</p>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}

          {isThinking && (
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-cyan-500 to-blue-500 flex items-center justify-center">
                <Bot size={16} />
              </div>
              <div className="px-4 py-2.5 bg-dark-800/80 rounded-2xl rounded-bl-sm border border-white/5">
                <div className="flex items-center gap-2 text-gray-400">
                  <Loader2 size={14} className="animate-spin" />
                  <span className="text-sm">Thinking...</span>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input Area */}
      <div className="px-6 py-4 border-t border-white/5 bg-dark-900/50">
        <form onSubmit={handleSend} className="flex gap-3 max-w-4xl mx-auto">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={isConnected ? "Type a message..." : "Connecting..."}
            disabled={!isConnected || isThinking}
            className="flex-1 bg-dark-800 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-500 focus:outline-none focus:border-cyan-500/50 focus:ring-1 focus:ring-cyan-500/20 disabled:opacity-50 transition-all text-sm"
          />
          <button
            type="submit"
            disabled={!isConnected || !input.trim() || isThinking}
            className="px-5 py-3 bg-gradient-to-r from-cyan-500 to-blue-500 hover:from-cyan-400 hover:to-blue-400 rounded-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 font-medium text-sm transition-all shadow-lg shadow-cyan-500/20 hover:shadow-cyan-500/30"
          >
            {isThinking ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
            Send
          </button>
        </form>
      </div>
    </div>
  )
}

export default ChatInterface
