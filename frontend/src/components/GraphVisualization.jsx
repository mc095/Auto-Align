import React, { useEffect, useRef, useState, useMemo, useCallback } from 'react'
import { Network, ZoomIn, ZoomOut, RotateCcw, Maximize2, Minimize2, Database, Move } from 'lucide-react'

function GraphVisualization({ graphData }) {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  const [zoom, setZoom] = useState(1)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [dimensions, setDimensions] = useState({ width: 800, height: 500 })
  const [nodePositions, setNodePositions] = useState({})
  const [hoveredNode, setHoveredNode] = useState(null)
  const [selectedNode, setSelectedNode] = useState(null)
  const [dragging, setDragging] = useState(null)
  const [offset, setOffset] = useState({ x: 0, y: 0 })

  const nodes = useMemo(() => graphData?.nodes || [], [graphData])
  const edges = useMemo(() => graphData?.edges || [], [graphData])
  const stats = useMemo(() => graphData?.stats || {}, [graphData])

  // Node colors based on type
  const getNodeColor = useCallback((node, index) => {
    const colors = ['#06b6d4', '#3b82f6', '#8b5cf6', '#ec4899', '#10b981', '#f59e0b', '#ef4444', '#6366f1']
    return colors[index % colors.length]
  }, [])

  // Initialize positions when nodes change
  useEffect(() => {
    if (nodes.length === 0) {
      setNodePositions({})
      return
    }

    const centerX = dimensions.width / 2
    const centerY = dimensions.height / 2

    setNodePositions(prev => {
      const updated = { ...prev }

      nodes.forEach((node, i) => {
        if (!updated[node.id]) {
          // New node - place in circle
          const angle = (i / Math.max(nodes.length, 1)) * Math.PI * 2
          const radius = Math.min(dimensions.width, dimensions.height) * 0.3
          updated[node.id] = {
            x: centerX + Math.cos(angle) * radius,
            y: centerY + Math.sin(angle) * radius
          }
        }
      })

      // Remove old nodes
      Object.keys(updated).forEach(id => {
        if (!nodes.find(n => n.id === id)) {
          delete updated[id]
        }
      })

      return updated
    })
  }, [nodes, dimensions])

  // Resize observer
  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const observer = new ResizeObserver(entries => {
      for (const entry of entries) {
        setDimensions({
          width: entry.contentRect.width || 800,
          height: entry.contentRect.height || 500
        })
      }
    })

    observer.observe(container)
    return () => observer.disconnect()
  }, [])

  // Draw graph
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    const dpr = window.devicePixelRatio || 1

    canvas.width = dimensions.width * dpr
    canvas.height = dimensions.height * dpr
    canvas.style.width = `${dimensions.width}px`
    canvas.style.height = `${dimensions.height}px`
    ctx.scale(dpr * zoom, dpr * zoom)

    // Clear with dark background
    ctx.fillStyle = '#0a0f1a'
    ctx.fillRect(0, 0, dimensions.width / zoom, dimensions.height / zoom)

    // Subtle grid
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.02)'
    ctx.lineWidth = 1
    const gridSize = 50
    for (let x = 0; x < dimensions.width / zoom; x += gridSize) {
      ctx.beginPath()
      ctx.moveTo(x, 0)
      ctx.lineTo(x, dimensions.height / zoom)
      ctx.stroke()
    }
    for (let y = 0; y < dimensions.height / zoom; y += gridSize) {
      ctx.beginPath()
      ctx.moveTo(0, y)
      ctx.lineTo(dimensions.width / zoom, y)
      ctx.stroke()
    }

    // Draw edges first
    edges.forEach(edge => {
      const source = nodePositions[edge.source]
      const target = nodePositions[edge.target]
      if (!source || !target) return

      const dx = target.x - source.x
      const dy = target.y - source.y
      const angle = Math.atan2(dy, dx)
      const len = Math.sqrt(dx * dx + dy * dy)

      // Edge line
      ctx.strokeStyle = 'rgba(99, 102, 241, 0.5)'
      ctx.lineWidth = 1.5
      ctx.beginPath()
      ctx.moveTo(source.x, source.y)
      ctx.lineTo(target.x, target.y)
      ctx.stroke()

      // Arrow at midpoint
      const midX = (source.x + target.x) / 2
      const midY = (source.y + target.y) / 2
      const arrowSize = 8

      ctx.fillStyle = 'rgba(99, 102, 241, 0.8)'
      ctx.beginPath()
      ctx.moveTo(
        midX + Math.cos(angle) * arrowSize,
        midY + Math.sin(angle) * arrowSize
      )
      ctx.lineTo(
        midX + Math.cos(angle + 2.5) * arrowSize * 0.6,
        midY + Math.sin(angle + 2.5) * arrowSize * 0.6
      )
      ctx.lineTo(
        midX + Math.cos(angle - 2.5) * arrowSize * 0.6,
        midY + Math.sin(angle - 2.5) * arrowSize * 0.6
      )
      ctx.closePath()
      ctx.fill()

      // Edge label
      const label = (edge.predicate || '').replace(/_/g, ' ')
      if (label) {
        ctx.font = '10px Roboto, sans-serif'
        ctx.fillStyle = 'rgba(255, 255, 255, 0.5)'
        ctx.textAlign = 'center'
        ctx.textBaseline = 'bottom'
        ctx.fillText(label, midX, midY - 6)
      }
    })

    // Draw nodes
    nodes.forEach((node, index) => {
      const pos = nodePositions[node.id]
      if (!pos) return

      const color = getNodeColor(node, index)
      const isHovered = hoveredNode === node.id
      const isSelected = selectedNode === node.id
      const isDragging = dragging === node.id
      const radius = isHovered || isSelected || isDragging ? 26 : 20

      // Outer glow for hovered/selected
      if (isHovered || isSelected || isDragging) {
        ctx.shadowColor = color
        ctx.shadowBlur = 15
      }

      // Node circle with gradient
      const gradient = ctx.createRadialGradient(pos.x, pos.y, 0, pos.x, pos.y, radius)
      gradient.addColorStop(0, color)
      gradient.addColorStop(1, `${color}99`)

      ctx.fillStyle = gradient
      ctx.beginPath()
      ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2)
      ctx.fill()

      // Reset shadow
      ctx.shadowColor = 'transparent'
      ctx.shadowBlur = 0

      // Inner dark circle
      ctx.fillStyle = '#0a0f1a'
      ctx.beginPath()
      ctx.arc(pos.x, pos.y, radius - 3, 0, Math.PI * 2)
      ctx.fill()

      // Node letter
      ctx.fillStyle = color
      ctx.font = `bold ${radius - 4}px Roboto, sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const letter = (node.label || node.id || '?').charAt(0).toUpperCase()
      ctx.fillText(letter, pos.x, pos.y)

      // Node label below
      const label = (node.label || node.id || '').replace(/_/g, ' ')
      ctx.fillStyle = '#ffffff'
      ctx.font = '11px Roboto, sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'top'
      ctx.fillText(label.substring(0, 15), pos.x, pos.y + radius + 6)
    })

  }, [nodePositions, nodes, edges, dimensions, hoveredNode, selectedNode, dragging, zoom, getNodeColor])

  // Mouse handlers for dragging
  const getMousePos = (e) => {
    const rect = canvasRef.current.getBoundingClientRect()
    return {
      x: (e.clientX - rect.left) / zoom,
      y: (e.clientY - rect.top) / zoom
    }
  }

  const findNodeAtPosition = (pos) => {
    for (const node of nodes) {
      const nodePos = nodePositions[node.id]
      if (!nodePos) continue
      const dist = Math.sqrt((nodePos.x - pos.x) ** 2 + (nodePos.y - pos.y) ** 2)
      if (dist < 30) return node.id
    }
    return null
  }

  const handleMouseDown = (e) => {
    const pos = getMousePos(e)
    const nodeId = findNodeAtPosition(pos)
    if (nodeId) {
      setDragging(nodeId)
      setOffset({
        x: nodePositions[nodeId].x - pos.x,
        y: nodePositions[nodeId].y - pos.y
      })
    }
  }

  const handleMouseMove = (e) => {
    const pos = getMousePos(e)

    if (dragging) {
      setNodePositions(prev => ({
        ...prev,
        [dragging]: {
          x: pos.x + offset.x,
          y: pos.y + offset.y
        }
      }))
    } else {
      setHoveredNode(findNodeAtPosition(pos))
    }
  }

  const handleMouseUp = () => {
    setDragging(null)
  }

  const handleClick = (e) => {
    const pos = getMousePos(e)
    const nodeId = findNodeAtPosition(pos)
    setSelectedNode(prev => prev === nodeId ? null : nodeId)
  }

  const resetPositions = () => {
    const centerX = dimensions.width / 2
    const centerY = dimensions.height / 2
    const positions = {}

    nodes.forEach((node, i) => {
      const angle = (i / Math.max(nodes.length, 1)) * Math.PI * 2
      const radius = Math.min(dimensions.width, dimensions.height) * 0.3
      positions[node.id] = {
        x: centerX + Math.cos(angle) * radius,
        y: centerY + Math.sin(angle) * radius
      }
    })

    setNodePositions(positions)
    setZoom(1)
  }

  const toggleFullscreen = () => {
    setIsFullscreen(!isFullscreen)
  }

  return (
    <div className={`flex flex-col bg-dark-950 ${isFullscreen ? 'fixed inset-0 z-50' : 'h-full'}`}>
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-3 border-b border-white/5 bg-dark-900/80">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-violet-500/20 rounded-lg">
            <Network size={18} className="text-violet-400" />
          </div>
          <div>
            <h2 className="font-medium text-white text-sm">Knowledge Graph</h2>
            <p className="text-xs text-gray-500">{nodes.length} nodes • {edges.length} edges</p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <button
            onClick={() => setZoom(z => Math.min(z + 0.2, 2))}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
            title="Zoom In"
          >
            <ZoomIn size={16} className="text-gray-400" />
          </button>
          <button
            onClick={() => setZoom(z => Math.max(z - 0.2, 0.5))}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
            title="Zoom Out"
          >
            <ZoomOut size={16} className="text-gray-400" />
          </button>
          <button
            onClick={resetPositions}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
            title="Reset Layout"
          >
            <RotateCcw size={16} className="text-gray-400" />
          </button>
          <button
            onClick={toggleFullscreen}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
            title={isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
          >
            {isFullscreen ? (
              <Minimize2 size={16} className="text-gray-400" />
            ) : (
              <Maximize2 size={16} className="text-gray-400" />
            )}
          </button>
        </div>
      </div>

      {/* Graph Canvas */}
      <div ref={containerRef} className="flex-1 relative overflow-hidden">
        {nodes.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <div className="w-14 h-14 mx-auto mb-3 rounded-xl bg-dark-800/50 flex items-center justify-center">
                <Database size={28} className="text-gray-600" />
              </div>
              <p className="text-gray-500 font-medium text-sm">No Knowledge Yet</p>
              <p className="text-gray-600 text-xs mt-1">Start chatting to build the graph</p>
            </div>
          </div>
        ) : (
          <>
            <canvas
              ref={canvasRef}
              className="cursor-grab active:cursor-grabbing"
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseUp}
              onClick={handleClick}
            />
            <div className="absolute bottom-3 left-3 text-xs text-gray-500 flex items-center gap-1">
              <Move size={12} />
              Drag nodes to rearrange
            </div>
          </>
        )}
      </div>

      {/* Facts Panel */}
      {edges.length > 0 && (
        <div className="border-t border-white/5 px-5 py-3 bg-dark-900/80 max-h-32 overflow-y-auto">
          <h3 className="text-xs font-medium text-gray-500 mb-2">Extracted Facts ({edges.length})</h3>
          <div className="flex flex-wrap gap-2">
            {edges.slice(-8).map((edge, i) => (
              <div key={i} className="flex items-center gap-1.5 text-xs bg-dark-800/50 px-2 py-1 rounded-md">
                <span className="text-cyan-400">{(edge.source || '').replace(/_/g, ' ')}</span>
                <span className="text-gray-600">→</span>
                <span className="text-gray-400">{(edge.predicate || '').replace(/_/g, ' ')}</span>
                <span className="text-gray-600">→</span>
                <span className="text-violet-400">{(edge.target || '').replace(/_/g, ' ')}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default GraphVisualization
