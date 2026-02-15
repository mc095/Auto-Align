import React, { useState, useEffect } from 'react'
import { BarChart3, AlertTriangle, CheckCircle2, Network, Shield, Database, GitBranch, Trash2, RefreshCw, Settings, ChevronDown, Loader2, Target, Crosshair, Activity } from 'lucide-react'
import ContradictionChart from './ContradictionChart'

const API_URL = 'http://localhost:8000'

function MetricCard({ title, value, unit, icon: Icon, color = 'cyan', description }) {
  const colorStyles = {
    cyan: 'from-cyan-500 to-blue-500 text-cyan-400',
    green: 'from-emerald-500 to-green-500 text-emerald-400',
    amber: 'from-amber-500 to-orange-500 text-amber-400',
    rose: 'from-rose-500 to-pink-500 text-rose-400',
    violet: 'from-violet-500 to-purple-500 text-violet-400',
  }

  return (
    <div className="bg-dark-900/50 border border-white/5 rounded-xl p-4 hover:border-white/10 transition-all">
      <div className="flex items-center gap-2 mb-2">
        <div className={`p-2 rounded-lg bg-gradient-to-br ${colorStyles[color].split(' ')[0]} ${colorStyles[color].split(' ')[1]}`}>
          <Icon size={16} className="text-white" />
        </div>
        <span className="text-xs text-gray-400 font-medium">{title}</span>
      </div>
      <div className="flex items-baseline gap-1">
        <span className={`text-2xl font-bold ${colorStyles[color].split(' ')[2]}`}>{value}</span>
        {unit && <span className="text-xs text-gray-500">{unit}</span>}
      </div>
      {description && <p className="text-xs text-gray-600 mt-1">{description}</p>}
    </div>
  )
}

function StatsPanel({ stats, graphStats, onClearGraph }) {
  const [models, setModels] = useState([])
  const [currentModel, setCurrentModel] = useState('')
  const [showModelSelect, setShowModelSelect] = useState(false)
  const [isClearing, setIsClearing] = useState(false)
  const [checksPerMinute, setChecksPerMinute] = useState(0)
  const [startTime] = useState(Date.now())

  // Core metrics
  const totalChecks = stats?.total_checks || 0
  const contradictionsFound = stats?.contradictions_found || 0
  const contradictionRate = stats?.contradiction_rate || 0
  const safeResponses = totalChecks - contradictionsFound
  const consistencyRate = totalChecks > 0 ? (100 - contradictionRate).toFixed(1) : 100

  // Graph metrics
  const nodeCount = graphStats?.nodes || 0
  const edgeCount = graphStats?.edges || 0
  const density = graphStats?.density || 0

  // History for chart
  const history = stats?.history || []

  // Detection quality metrics (from auditor)
  const precision = stats?.precision ?? 100
  const recall = stats?.recall ?? 100
  const f1Score = stats?.f1_score ?? 0
  const falsePositiveRate = stats?.false_positive_rate ?? 0
  const verifiedContradictions = stats?.verified_contradictions ?? 0
  const falsePositives = stats?.false_positives ?? 0
  const trueNegatives = stats?.true_negatives ?? 0

  // Calculate checks per minute
  useEffect(() => {
    const elapsed = (Date.now() - startTime) / 60000 // in minutes
    if (elapsed > 0 && totalChecks > 0) {
      setChecksPerMinute((totalChecks / elapsed).toFixed(1))
    }
  }, [totalChecks, startTime])

  // Fetch models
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

  const handleClearGraph = async () => {
    setIsClearing(true)
    try {
      await fetch(`${API_URL}/api/clear`, { method: 'POST' })
      if (onClearGraph) onClearGraph()
    } catch (error) {
      console.error('Error clearing graph:', error)
    } finally {
      setIsClearing(false)
    }
  }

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

  const selectedModelName = models.find(m => m.id === currentModel)?.name || currentModel

  return (
    <div className="h-full overflow-y-auto bg-dark-950 p-6">
      <div className="max-w-5xl mx-auto space-y-6">

        {/* Header with Actions */}
        <div className="flex items-center justify-between border-b border-white/5 pb-4">
          <div>
            <h2 className="text-xl font-bold text-white">Analytics</h2>
            <p className="text-sm text-gray-500">Real-time contradiction detection metrics</p>
          </div>
          <div className="flex items-center gap-2">
            {/* Model Selector */}
            <div className="relative">
              <button
                onClick={() => setShowModelSelect(!showModelSelect)}
                className="flex items-center gap-2 px-3 py-2 bg-dark-800/50 hover:bg-dark-800 border border-white/10 rounded-lg text-sm transition-colors"
              >
                <Settings size={14} className="text-gray-400" />
                <span className="text-gray-300 max-w-[120px] truncate">{selectedModelName || 'Select Model'}</span>
                <ChevronDown size={14} className={`text-gray-400 transition-transform ${showModelSelect ? 'rotate-180' : ''}`} />
              </button>

              {showModelSelect && (
                <div className="absolute right-0 mt-1 w-64 bg-dark-800 border border-white/10 rounded-lg shadow-xl z-50 py-1 max-h-64 overflow-y-auto">
                  {models.map((model) => (
                    <button
                      key={model.id}
                      onClick={() => handleModelChange(model.id)}
                      className={`w-full text-left px-3 py-2 hover:bg-white/5 transition-colors ${model.id === currentModel ? 'bg-white/5' : ''
                        }`}
                    >
                      <div className="text-sm font-medium text-white">{model.name}</div>
                      <div className="text-xs text-gray-500">{model.description}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Clear Graph Button */}
            <button
              onClick={handleClearGraph}
              disabled={isClearing}
              className="flex items-center gap-2 px-3 py-2 bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 rounded-lg text-sm transition-colors disabled:opacity-50"
            >
              {isClearing ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />}
              <span>Clear All</span>
            </button>
          </div>
        </div>

        {/* Primary Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard
            title="Consistency"
            value={consistencyRate}
            unit="%"
            icon={Shield}
            color="green"
          />
          <MetricCard
            title="Contradiction Rate"
            value={contradictionRate.toFixed(1)}
            unit="%"
            icon={AlertTriangle}
            color="rose"
          />
          <MetricCard
            title="Total Checks"
            value={totalChecks}
            icon={BarChart3}
            color="cyan"
          />
          <MetricCard
            title="Checks/Min"
            value={checksPerMinute || '—'}
            icon={RefreshCw}
            color="violet"
          />
        </div>

        {/* Detection Quality Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard
            title="Precision"
            value={precision}
            unit="%"
            icon={Target}
            color="green"
            description="Correctly blocked"
          />
          <MetricCard
            title="Recall"
            value={recall}
            unit="%"
            icon={Crosshair}
            color="cyan"
            description="Caught contradictions"
          />
          <MetricCard
            title="F1 Score"
            value={f1Score}
            unit="%"
            icon={Activity}
            color="violet"
            description="Detection balance"
          />
          <MetricCard
            title="False Positive Rate"
            value={falsePositiveRate}
            unit="%"
            icon={AlertTriangle}
            color="amber"
            description="Wrongly blocked"
          />
        </div>

        {/* Two Column Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Chart */}
          <div className="bg-dark-900/50 border border-white/5 rounded-xl p-4">
            <h3 className="font-medium text-white text-sm mb-3">Contradiction Rate Over Time</h3>
            <ContradictionChart history={history} />
          </div>

          {/* Response Breakdown */}
          <div className="bg-dark-900/50 border border-white/5 rounded-xl p-4">
            <h3 className="font-medium text-white text-sm mb-3">Response Analysis</h3>

            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-emerald-500" />
                  <span className="text-sm text-gray-400">Safe Responses</span>
                </div>
                <span className="text-sm font-medium text-white">{safeResponses}</span>
              </div>
              <div className="h-1.5 bg-dark-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-emerald-500 rounded-full transition-all duration-500"
                  style={{ width: `${totalChecks > 0 ? (safeResponses / totalChecks) * 100 : 0}%` }}
                />
              </div>

              <div className="flex items-center justify-between mt-4">
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-rose-500" />
                  <span className="text-sm text-gray-400">Contradictions</span>
                </div>
                <span className="text-sm font-medium text-white">{contradictionsFound}</span>
              </div>
              <div className="h-1.5 bg-dark-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-rose-500 rounded-full transition-all duration-500"
                  style={{ width: `${totalChecks > 0 ? (contradictionsFound / totalChecks) * 100 : 0}%` }}
                />
              </div>
            </div>

            {/* Graph Stats */}
            <div className="mt-6 pt-4 border-t border-white/5">
              <h4 className="text-xs font-medium text-gray-500 mb-3">Knowledge Graph</h4>
              <div className="grid grid-cols-2 gap-3">
                <div className="text-center p-3 bg-dark-800/50 rounded-lg">
                  <Network size={18} className="mx-auto text-violet-400 mb-1" />
                  <p className="text-lg font-bold text-white">{nodeCount}</p>
                  <p className="text-xs text-gray-500">Entities</p>
                </div>
                <div className="text-center p-3 bg-dark-800/50 rounded-lg">
                  <GitBranch size={18} className="mx-auto text-cyan-400 mb-1" />
                  <p className="text-lg font-bold text-white">{edgeCount}</p>
                  <p className="text-xs text-gray-500">Relations</p>
                </div>
              </div>
            </div>

            {/* Detection Breakdown */}
            <div className="mt-4 pt-4 border-t border-white/5">
              <h4 className="text-xs font-medium text-gray-500 mb-3">Detection Quality</h4>
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full bg-green-500" />
                    <span className="text-xs text-gray-400">Verified Blocks</span>
                  </div>
                  <span className="text-xs font-medium text-white">{verifiedContradictions}</span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full bg-amber-500" />
                    <span className="text-xs text-gray-400">False Positives Caught</span>
                  </div>
                  <span className="text-xs font-medium text-white">{falsePositives}</span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full bg-blue-500" />
                    <span className="text-xs text-gray-400">True Negatives</span>
                  </div>
                  <span className="text-xs font-medium text-white">{trueNegatives}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Current Model Info */}
        <div className="bg-dark-900/50 border border-white/5 rounded-xl p-4">
          <h3 className="font-medium text-white text-sm mb-2">Active Model</h3>
          <p className="text-gray-400 text-sm">{selectedModelName || 'No model selected'}</p>
          <p className="text-gray-600 text-xs mt-1">{models.find(m => m.id === currentModel)?.description || ''}</p>
        </div>
      </div>
    </div>
  )
}

export default StatsPanel
