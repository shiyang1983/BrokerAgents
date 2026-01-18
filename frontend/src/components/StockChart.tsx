import { useState, useEffect } from 'react'
import {
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Area,
  AreaChart,
} from 'recharts'

interface StockChartProps {
  symbol: string
}

interface PriceData {
  timestamp: string
  close: number
  volume: number
}

export default function StockChart({ symbol }: StockChartProps) {
  const [data, setData] = useState<PriceData[]>([])
  const [loading, setLoading] = useState(true)
  const [period, setPeriod] = useState('3mo')

  useEffect(() => {
    async function fetchData() {
      setLoading(true)
      try {
        const response = await fetch(`/api/stocks/${symbol}/history?period=${period}&interval=1d`)
        if (response.ok) {
          const historyData = await response.json()
          setData(
            historyData.map((d: any) => ({
              timestamp: new Date(d.timestamp).toLocaleDateString(),
              close: d.close,
              volume: d.volume,
            }))
          )
        }
      } catch (error) {
        console.error('Failed to fetch stock data:', error)
      } finally {
        setLoading(false)
      }
    }

    fetchData()
  }, [symbol, period])

  const formatYAxis = (value: number) => {
    return `$${value.toFixed(0)}`
  }

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-slate-800 border border-slate-600 rounded px-3 py-2">
          <p className="text-slate-400 text-sm">{label}</p>
          <p className="text-white font-medium">${payload[0].value.toFixed(2)}</p>
        </div>
      )
    }
    return null
  }

  if (loading) {
    return (
      <div className="h-64 flex items-center justify-center">
        <div className="animate-pulse text-slate-400">Loading chart...</div>
      </div>
    )
  }

  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center">
        <div className="text-slate-400">No data available</div>
      </div>
    )
  }

  const minPrice = Math.min(...data.map((d) => d.close)) * 0.98
  const maxPrice = Math.max(...data.map((d) => d.close)) * 1.02
  const priceChange = data.length > 1 ? data[data.length - 1].close - data[0].close : 0
  const isPositive = priceChange >= 0

  return (
    <div>
      {/* Period Selector */}
      <div className="flex gap-2 mb-4">
        {['1mo', '3mo', '6mo', '1y'].map((p) => (
          <button
            key={p}
            onClick={() => setPeriod(p)}
            className={`px-3 py-1 rounded text-sm ${
              period === p
                ? 'bg-blue-600 text-white'
                : 'bg-slate-700 text-slate-400 hover:bg-slate-600'
            }`}
          >
            {p.toUpperCase()}
          </button>
        ))}
      </div>

      {/* Chart */}
      <ResponsiveContainer width="100%" height={250}>
        <AreaChart data={data} margin={{ top: 5, right: 5, left: 5, bottom: 5 }}>
          <defs>
            <linearGradient id="colorPrice" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="5%"
                stopColor={isPositive ? '#22c55e' : '#ef4444'}
                stopOpacity={0.3}
              />
              <stop
                offset="95%"
                stopColor={isPositive ? '#22c55e' : '#ef4444'}
                stopOpacity={0}
              />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis
            dataKey="timestamp"
            tick={{ fill: '#9ca3af', fontSize: 11 }}
            tickLine={{ stroke: '#4b5563' }}
            axisLine={{ stroke: '#4b5563' }}
            interval="preserveStartEnd"
            minTickGap={50}
          />
          <YAxis
            domain={[minPrice, maxPrice]}
            tickFormatter={formatYAxis}
            tick={{ fill: '#9ca3af', fontSize: 11 }}
            tickLine={{ stroke: '#4b5563' }}
            axisLine={{ stroke: '#4b5563' }}
            width={60}
          />
          <Tooltip content={<CustomTooltip />} />
          <Area
            type="monotone"
            dataKey="close"
            stroke={isPositive ? '#22c55e' : '#ef4444'}
            strokeWidth={2}
            fillOpacity={1}
            fill="url(#colorPrice)"
          />
        </AreaChart>
      </ResponsiveContainer>

      {/* Price Summary */}
      <div className="flex items-center justify-between mt-4 text-sm">
        <div>
          <span className="text-slate-400">Latest: </span>
          <span className="text-white font-medium">
            ${data[data.length - 1]?.close.toFixed(2)}
          </span>
        </div>
        <div className={isPositive ? 'text-green-500' : 'text-red-500'}>
          {isPositive ? '+' : ''}
          {priceChange.toFixed(2)} ({((priceChange / data[0]?.close) * 100).toFixed(2)}%)
        </div>
      </div>
    </div>
  )
}
