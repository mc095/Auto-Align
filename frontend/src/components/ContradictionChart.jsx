import React from 'react'
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { TrendingUp } from 'lucide-react'

function ContradictionChart({ history = [] }) {
  // Transform history data for the chart
  // History can be either array of numbers or array of objects with 'rate' property
  const chartData = history.map((item, index) => {
    const rate = typeof item === 'object' ? item.rate : item
    return {
      name: `#${index + 1}`,
      turn: typeof item === 'object' ? item.turn : index + 1,
      rate: rate || 0,
      safeRate: 100 - (rate || 0),
    }
  })

  // If no data, show placeholder
  if (chartData.length === 0) {
    return (
      <div className="h-48 flex items-center justify-center">
        <div className="text-center">
          <div className="w-12 h-12 mx-auto mb-3 rounded-lg bg-dark-800/50 flex items-center justify-center">
            <TrendingUp className="w-6 h-6 text-gray-600" />
          </div>
          <p className="text-sm text-gray-500">No data yet</p>
          <p className="text-xs text-gray-600 mt-1">Chart updates after each check</p>
        </div>
      </div>
    )
  }

  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-dark-800 border border-white/10 rounded-lg px-3 py-2 text-sm shadow-xl">
          <p className="font-medium text-white">Check {label}</p>
          <p className="text-rose-400">
            Rate: <span className="font-semibold">{payload[0].value.toFixed(1)}%</span>
          </p>
        </div>
      )
    }
    return null
  }

  return (
    <div className="h-48">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 5, right: 5, left: -25, bottom: 5 }}>
          <defs>
            <linearGradient id="colorRate" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#f43f5e" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="rgba(255,255,255,0.05)"
            vertical={false}
          />
          <XAxis
            dataKey="name"
            stroke="#475569"
            fontSize={10}
            tickLine={false}
            axisLine={{ stroke: 'rgba(255,255,255,0.1)' }}
          />
          <YAxis
            stroke="#475569"
            fontSize={10}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => `${value}%`}
            domain={[0, 100]}
          />
          <Tooltip content={<CustomTooltip />} />
          <Area
            type="monotone"
            dataKey="rate"
            stroke="#f43f5e"
            strokeWidth={2}
            fillOpacity={1}
            fill="url(#colorRate)"
            dot={false}
            activeDot={{
              r: 4,
              fill: '#f43f5e',
              stroke: '#fff',
              strokeWidth: 2
            }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export default ContradictionChart

