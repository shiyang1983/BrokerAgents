import { useState, useEffect } from 'react'
import { TrendingUp, TrendingDown, Activity, Bell, BarChart3, Users, Plus, Search, Loader2 } from 'lucide-react'
import PredictionCard from './PredictionCard'
import AgentStatus from './AgentStatus'
import StockChart from './StockChart'
import TradingPanel from './TradingPanel'
import IPOCalendar from './IPOCalendar'

interface DashboardProps {
  events: any[]
}

interface Prediction {
  symbol: string
  direction: string
  confidence: number
  timeframe: string
  risk_level: string
  summary: string
  price_at_prediction: number
  price_target?: number
  stop_loss?: number
}

interface TopMover {
  symbol: string
  name: string
  price: number
  change: number
  change_percent: number
}

const DEFAULT_SYMBOLS = ['AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA', 'NVDA', 'META']

export default function Dashboard({ events }: DashboardProps) {
  const [predictions, setPredictions] = useState<Prediction[]>([])
  const [topMovers, setTopMovers] = useState<{ gainers: TopMover[], losers: TopMover[] }>({
    gainers: [],
    losers: [],
  })
  const [selectedSymbol, setSelectedSymbol] = useState<string>('AAPL')
  const [symbols, setSymbols] = useState<string[]>(DEFAULT_SYMBOLS)
  const [newTicker, setNewTicker] = useState<string>('')

  const handleAddTicker = () => {
    const ticker = newTicker.trim().toUpperCase()
    if (ticker && !symbols.includes(ticker)) {
      setSymbols([...symbols, ticker])
      setSelectedSymbol(ticker)
      setNewTicker('')
    }
  }

  const handleTickerKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleAddTicker()
    }
  }

  // Add symbol for prediction
  const [predictionSymbol, setPredictionSymbol] = useState('')
  const [addingSymbol, setAddingSymbol] = useState(false)
  const [addSymbolResult, setAddSymbolResult] = useState<{ success: boolean; message: string } | null>(null)

  const handleAddSymbolForPrediction = async () => {
    const symbol = predictionSymbol.trim().toUpperCase()
    if (!symbol) return

    setAddingSymbol(true)
    setAddSymbolResult(null)

    try {
      const response = await fetch('/api/predictions/add-symbol', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbol }),
      })

      const result = await response.json()

      if (response.ok && result.success) {
        setAddSymbolResult({ success: true, message: `${symbol} added for prediction` })
        setPredictionSymbol('')
        // Also add to chart symbols
        if (!symbols.includes(symbol)) {
          setSymbols([...symbols, symbol])
        }
        setTimeout(() => setAddSymbolResult(null), 3000)
      } else {
        setAddSymbolResult({ success: false, message: result.detail || 'Failed to add symbol' })
      }
    } catch (error) {
      setAddSymbolResult({ success: false, message: 'Failed to add symbol' })
    } finally {
      setAddingSymbol(false)
    }
  }

  const handlePredictionSymbolKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleAddSymbolForPrediction()
    }
  }

  // Fetch predictions (all predictions, including low confidence)
  useEffect(() => {
    async function fetchPredictions() {
      try {
        const response = await fetch('/api/predictions/?min_confidence=0&limit=20')
        if (response.ok) {
          const data = await response.json()
          setPredictions(data)
        }
      } catch (error) {
        console.error('Failed to fetch predictions:', error)
      }
    }

    fetchPredictions()
    const interval = setInterval(fetchPredictions, 30000) // Update every 30s
    return () => clearInterval(interval)
  }, [])

  // Fetch top movers
  useEffect(() => {
    async function fetchTopMovers() {
      try {
        const response = await fetch('/api/stocks/top-movers?limit=5')
        if (response.ok) {
          const data = await response.json()
          setTopMovers(data)
        }
      } catch (error) {
        console.error('Failed to fetch top movers:', error)
      }
    }

    fetchTopMovers()
    const interval = setInterval(fetchTopMovers, 300000)
    return () => clearInterval(interval)
  }, [])

  // Extract alerts from events
  const alerts = events
    .filter((e) => e.event_type === 'alert_generated')
    .slice(0, 5)

  return (
    <div className="p-6 space-y-6">
      {/* Top Stats Row */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <StatCard
          title="Top Gainers"
          value={topMovers.gainers[0]?.symbol || '-'}
          subvalue={topMovers.gainers[0] ? `+${topMovers.gainers[0].change_percent.toFixed(2)}%` : '-'}
          icon={<TrendingUp className="w-5 h-5 text-green-500" />}
          positive
        />
        <StatCard
          title="Top Losers"
          value={topMovers.losers[0]?.symbol || '-'}
          subvalue={topMovers.losers[0] ? `${topMovers.losers[0].change_percent.toFixed(2)}%` : '-'}
          icon={<TrendingDown className="w-5 h-5 text-red-500" />}
          positive={false}
        />
        <StatCard
          title="Active Predictions"
          value={predictions.length.toString()}
          subvalue="symbols tracked"
          icon={<BarChart3 className="w-5 h-5 text-blue-500" />}
        />
        <StatCard
          title="Alerts"
          value={alerts.length.toString()}
          subvalue="recent alerts"
          icon={<Bell className="w-5 h-5 text-yellow-500" />}
        />
      </div>

      {/* Main Content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chart Section */}
        <div className="lg:col-span-2 bg-slate-800 rounded-lg p-4">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-white">Price Chart</h2>
            <div className="flex items-center gap-2">
              <select
                value={selectedSymbol}
                onChange={(e) => setSelectedSymbol(e.target.value)}
                className="bg-slate-700 text-white px-3 py-1.5 rounded border border-slate-600"
              >
                {symbols.map((symbol) => (
                  <option key={symbol} value={symbol}>
                    {symbol}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={newTicker}
                onChange={(e) => setNewTicker(e.target.value)}
                onKeyDown={handleTickerKeyDown}
                placeholder="Add ticker"
                className="bg-slate-700 text-white px-3 py-1.5 rounded border border-slate-600 w-28 text-sm placeholder-slate-400"
              />
              <button
                onClick={handleAddTicker}
                className="bg-blue-600 hover:bg-blue-700 text-white p-1.5 rounded"
                title="Add ticker"
              >
                <Plus className="w-4 h-4" />
              </button>
            </div>
          </div>
          <StockChart symbol={selectedSymbol} />
        </div>

        {/* Agent Status */}
        <div className="bg-slate-800 rounded-lg p-4">
          <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <Users className="w-5 h-5" />
            Agent Status
          </h2>
          <AgentStatus />
        </div>
      </div>

      {/* Paper Trading Section */}
      <TradingPanel />

      {/* IPO Calendar Section */}
      <IPOCalendar />

      {/* Predictions Section */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <Activity className="w-5 h-5" />
            Predictions ({predictions.length})
          </h2>
          <div className="flex items-center gap-2">
            {addSymbolResult && (
              <span className={`text-sm ${addSymbolResult.success ? 'text-green-400' : 'text-red-400'}`}>
                {addSymbolResult.message}
              </span>
            )}
            <div className="flex items-center gap-1">
              <input
                type="text"
                value={predictionSymbol}
                onChange={(e) => setPredictionSymbol(e.target.value.toUpperCase())}
                onKeyDown={handlePredictionSymbolKeyDown}
                placeholder="Add stock..."
                className="bg-slate-700 text-white px-3 py-1.5 rounded border border-slate-600 w-32 text-sm placeholder-slate-400"
              />
              <button
                onClick={handleAddSymbolForPrediction}
                disabled={addingSymbol || !predictionSymbol.trim()}
                className="bg-green-600 hover:bg-green-700 disabled:bg-slate-600 disabled:cursor-not-allowed text-white p-1.5 rounded flex items-center justify-center"
                title="Add stock for prediction"
              >
                {addingSymbol ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Search className="w-4 h-4" />
                )}
              </button>
            </div>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {predictions.length > 0 ? (
            predictions.map((pred, idx) => (
              <PredictionCard key={`${pred.symbol}-${idx}`} prediction={pred} />
            ))
          ) : (
            <div className="col-span-3 text-center text-slate-400 py-8">
              No predictions available. Agents are analyzing the market...
            </div>
          )}
        </div>
      </div>

      {/* Top Movers */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-slate-800 rounded-lg p-4">
          <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-green-500" />
            Top Gainers
          </h2>
          <div className="space-y-2">
            {topMovers.gainers.map((stock) => (
              <MoverRow key={stock.symbol} stock={stock} />
            ))}
          </div>
        </div>

        <div className="bg-slate-800 rounded-lg p-4">
          <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <TrendingDown className="w-5 h-5 text-red-500" />
            Top Losers
          </h2>
          <div className="space-y-2">
            {topMovers.losers.map((stock) => (
              <MoverRow key={stock.symbol} stock={stock} />
            ))}
          </div>
        </div>
      </div>

      {/* Recent Events */}
      <div className="bg-slate-800 rounded-lg p-4">
        <h2 className="text-lg font-semibold text-white mb-4">Recent Events</h2>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {events.slice(0, 10).map((event, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between py-2 px-3 bg-slate-700/50 rounded text-sm"
            >
              <span className="text-slate-300">{event.event_type || event.type}</span>
              <span className="text-slate-500">
                {new Date(event.timestamp).toLocaleTimeString()}
              </span>
            </div>
          ))}
          {events.length === 0 && (
            <div className="text-center text-slate-400 py-4">
              Waiting for events...
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function StatCard({
  title,
  value,
  subvalue,
  icon,
  positive,
}: {
  title: string
  value: string
  subvalue: string
  icon: React.ReactNode
  positive?: boolean
}) {
  return (
    <div className="bg-slate-800 rounded-lg p-4">
      <div className="flex items-center justify-between">
        <span className="text-slate-400 text-sm">{title}</span>
        {icon}
      </div>
      <div className="mt-2">
        <span className="text-2xl font-bold text-white">{value}</span>
        <span
          className={`ml-2 text-sm ${
            positive === undefined
              ? 'text-slate-400'
              : positive
              ? 'text-green-500'
              : 'text-red-500'
          }`}
        >
          {subvalue}
        </span>
      </div>
    </div>
  )
}

function MoverRow({ stock }: { stock: TopMover }) {
  const isPositive = stock.change_percent >= 0

  return (
    <div className="flex items-center justify-between py-2 px-3 bg-slate-700/50 rounded">
      <div>
        <span className="font-medium text-white">{stock.symbol}</span>
        <span className="text-slate-400 text-sm ml-2">{stock.name}</span>
      </div>
      <div className="text-right">
        <div className="text-white">${stock.price.toFixed(2)}</div>
        <div className={isPositive ? 'text-green-500 text-sm' : 'text-red-500 text-sm'}>
          {isPositive ? '+' : ''}{stock.change_percent.toFixed(2)}%
        </div>
      </div>
    </div>
  )
}
