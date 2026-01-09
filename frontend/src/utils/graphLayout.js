// Force-directed graph layout algorithm for better visualization
export function calculateForceDirectedLayout(nodes, edges, iterations = 50) {
  if (nodes.length === 0) return {}
  
  const positions = {}
  const forces = {}
  const k = Math.sqrt((400 * 400) / nodes.length) // Optimal distance
  
  // Initialize positions
  nodes.forEach((node, idx) => {
    const angle = (idx / nodes.length) * Math.PI * 2
    const radius = 3
    positions[node.id] = {
      x: Math.cos(angle) * radius,
      y: Math.sin(angle) * radius,
      z: (Math.random() - 0.5) * 2
    }
  })
  
  // Build adjacency list
  const adjacency = {}
  nodes.forEach(node => {
    adjacency[node.id] = []
  })
  
  edges.forEach(edge => {
    if (!adjacency[edge.source]) adjacency[edge.source] = []
    if (!adjacency[edge.target]) adjacency[edge.target] = []
    adjacency[edge.source].push(edge.target)
    adjacency[edge.target].push(edge.source)
  })
  
  // Force-directed iterations
  for (let iter = 0; iter < iterations; iter++) {
    // Reset forces
    nodes.forEach(node => {
      forces[node.id] = { x: 0, y: 0, z: 0 }
    })
    
    // Repulsion forces (all nodes repel each other)
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const node1 = nodes[i]
        const node2 = nodes[j]
        const pos1 = positions[node1.id]
        const pos2 = positions[node2.id]
        
        const dx = pos2.x - pos1.x
        const dy = pos2.y - pos1.y
        const dz = pos2.z - pos1.z
        const distance = Math.sqrt(dx * dx + dy * dy + dz * dz) || 0.1
        
        const force = k * k / distance
        const fx = (dx / distance) * force
        const fy = (dy / distance) * force
        const fz = (dz / distance) * force
        
        forces[node1.id].x -= fx
        forces[node1.id].y -= fy
        forces[node1.id].z -= fz
        forces[node2.id].x += fx
        forces[node2.id].y += fy
        forces[node2.id].z += fz
      }
    }
    
    // Attraction forces (connected nodes attract)
    edges.forEach(edge => {
      const pos1 = positions[edge.source]
      const pos2 = positions[edge.target]
      
      if (!pos1 || !pos2) return
      
      const dx = pos2.x - pos1.x
      const dy = pos2.y - pos1.y
      const dz = pos2.z - pos1.z
      const distance = Math.sqrt(dx * dx + dy * dy + dz * dz) || 0.1
      
      const force = (distance * distance) / k
      const fx = (dx / distance) * force * 0.1
      const fy = (dy / distance) * force * 0.1
      const fz = (dz / distance) * force * 0.1
      
      forces[edge.source].x += fx
      forces[edge.source].y += fy
      forces[edge.source].z += fz
      forces[edge.target].x -= fx
      forces[edge.target].y -= fy
      forces[edge.target].z -= fz
    })
    
    // Apply forces with damping
    const damping = 0.8
    nodes.forEach(node => {
      const force = forces[node.id]
      positions[node.id].x += force.x * damping
      positions[node.id].y += force.y * damping
      positions[node.id].z += force.z * damping
    })
  }
  
  // Convert to array format
  const result = {}
  nodes.forEach(node => {
    const pos = positions[node.id]
    result[node.id] = [pos.x, pos.y, pos.z]
  })
  
  return result
}


