import { useState, useEffect } from 'react'
import {
  Calendar, TrendingUp, Building2, DollarSign, Clock, Star, RefreshCw, ExternalLink
} from 'lucide-react'

interface IPO {
  symbol: string
  company_name: string
  exchange: string
  ipo_date: string
  price_range_low?: number
  price_range_high?: number
  shares_offered?: number
  category?: string
  popularity_score: number
  days_until_ipo?: number
  estimated_valuation?: number
  status: string
}

interface IPOCalendarData {
  ipos: IPO[]
  total_count: number
  days_ahead: number
  date_range: {
    from: string
    to: string
  }
  data_source: string
  data_available: boolean
  message?: string
  timestamp: string
}

export default function IPOCalendar() {
  const [data, setData] = useState<IPOCalendarData | null>(null)
  const [loading, setLoading] = useState(true)
  const [daysAhead, setDaysAhead] = useState(30)

  const fetchIPOs = async () => {
    setLoading(true)
    try {
      const response = await fetch(`/api/stocks/ipos/calendar?days_ahead=${daysAhead}&limit=10`)
      if (response.ok) {
        const result = await response.json()
        setData(result)
      }
    } catch (error) {
      console.error('Failed to fetch IPO calendar:', error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchIPOs()
    // Refresh every 5 minutes
    const interval = setInterval(fetchIPOs, 300000)
    return () => clearInterval(interval)
  }, [daysAhead])

  const formatValuation = (value?: number) => {
    if (!value) return '-'
    if (value >= 1e9) return `$${(value / 1e9).toFixed(1)}B`
    if (value >= 1e6) return `$${(value / 1e6).toFixed(0)}M`
    return `$${value.toLocaleString()}`
  }

  const formatShares = (shares?: number) => {
    if (!shares) return '-'
    if (shares >= 1e6) return `${(shares / 1e6).toFixed(1)}M`
    if (shares >= 1e3) return `${(shares / 1e3).toFixed(0)}K`
    return shares.toLocaleString()
  }

  const getUrgencyColor = (days?: number) => {
    if (days === undefined || days === null) return 'text-slate-400'
    if (days <= 1) return 'text-red-400'
    if (days <= 7) return 'text-yellow-400'
    if (days <= 14) return 'text-blue-400'
    return 'text-slate-400'
  }

  const getUrgencyBg = (days?: number) => {
    if (days === undefined || days === null) return 'bg-slate-500/10'
    if (days <= 1) return 'bg-red-500/20'
    if (days <= 7) return 'bg-yellow-500/10'
    if (days <= 14) return 'bg-blue-500/10'
    return 'bg-slate-500/10'
  }

  const getCategoryColor = (category?: string) => {
    switch (category?.toLowerCase()) {
      case 'fintech': return 'bg-green-500/20 text-green-400'
      case 'ai/ml': return 'bg-purple-500/20 text-purple-400'
      case 'enterprise software': return 'bg-blue-500/20 text-blue-400'
      case 'e-commerce': return 'bg-orange-500/20 text-orange-400'
      case 'social media': return 'bg-pink-500/20 text-pink-400'
      case 'design software': return 'bg-cyan-500/20 text-cyan-400'
      case 'defense tech': return 'bg-red-500/20 text-red-400'
      default: return 'bg-slate-500/20 text-slate-400'
    }
  }

  if (loading && !data) {
    return (
      <div className="bg-slate-800 rounded-lg p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-6 bg-slate-700 rounded w-1/3"></div>
          <div className="h-32 bg-slate-700 rounded"></div>
        </div>
      </div>
    )
  }

  return (
    <div className="bg-slate-800 rounded-lg p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Calendar className="w-6 h-6 text-purple-400" />
          IPO Calendar
        </h2>
        <div className="flex items-center gap-3">
          {/* Days Ahead Selector */}
          <select
            value={daysAhead}
            onChange={(e) => setDaysAhead(parseInt(e.target.value))}
            className="bg-slate-700 text-white text-sm px-3 py-1.5 rounded border border-slate-600 focus:outline-none focus:border-purple-500"
          >
            <option value={7}>Next 7 days</option>
            <option value={14}>Next 14 days</option>
            <option value={30}>Next 30 days</option>
            <option value={60}>Next 60 days</option>
          </select>
          <button
            onClick={fetchIPOs}
            className="p-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Summary Stats */}
      {data && (
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div className="bg-slate-700/50 rounded-lg p-3 text-center">
            <div className="text-2xl font-bold text-white">{data.total_count}</div>
            <div className="text-xs text-slate-400">Upcoming IPOs</div>
          </div>
          <div className="bg-slate-700/50 rounded-lg p-3 text-center">
            <div className="text-2xl font-bold text-purple-400">
              {data.ipos.filter(ipo => (ipo.days_until_ipo ?? 999) <= 7).length}
            </div>
            <div className="text-xs text-slate-400">This Week</div>
          </div>
          <div className="bg-slate-700/50 rounded-lg p-3 text-center">
            <div className="text-2xl font-bold text-green-400">
              {formatValuation(
                data.ipos.reduce((sum, ipo) => sum + (ipo.estimated_valuation || 0), 0)
              )}
            </div>
            <div className="text-xs text-slate-400">Total Value</div>
          </div>
        </div>
      )}

      {/* IPO List */}
      <div className="space-y-3 max-h-[500px] overflow-y-auto pr-2">
        {data?.ipos.map((ipo, index) => (
          <div
            key={ipo.symbol}
            className={`p-4 rounded-lg border ${getUrgencyBg(ipo.days_until_ipo)} border-slate-600/50 hover:border-slate-500 transition-colors`}
          >
            {/* Top Row: Company Info */}
            <div className="flex items-start justify-between mb-3">
              <div className="flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-lg font-bold text-white">{ipo.symbol}</span>
                  <span className="text-xs bg-slate-600 px-2 py-0.5 rounded text-slate-300">
                    {ipo.exchange}
                  </span>
                  {ipo.category && (
                    <span className={`text-xs px-2 py-0.5 rounded ${getCategoryColor(ipo.category)}`}>
                      {ipo.category}
                    </span>
                  )}
                </div>
                <div className="text-sm text-slate-300">{ipo.company_name}</div>
                {/* Quick Links */}
                <div className="flex items-center gap-3 mt-2">
                  <a
                    href={`https://finance.yahoo.com/quote/${ipo.symbol}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1"
                  >
                    <ExternalLink className="w-3 h-3" />
                    Yahoo
                  </a>
                  <a
                    href={`https://www.nasdaq.com/market-activity/ipos`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1"
                  >
                    <ExternalLink className="w-3 h-3" />
                    NASDAQ
                  </a>
                  <a
                    href={`https://www.google.com/search?q=${encodeURIComponent(ipo.company_name + ' IPO')}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1"
                  >
                    <ExternalLink className="w-3 h-3" />
                    Search
                  </a>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Star className="w-4 h-4 text-yellow-400" />
                <span className="text-sm font-medium text-yellow-400">
                  {ipo.popularity_score.toFixed(0)}
                </span>
              </div>
            </div>

            {/* Middle Row: Key Metrics */}
            <div className="grid grid-cols-4 gap-3 mb-3">
              <div>
                <div className="flex items-center gap-1 text-xs text-slate-500 mb-1">
                  <Clock className="w-3 h-3" />
                  IPO Date
                </div>
                <div className={`text-sm font-medium ${getUrgencyColor(ipo.days_until_ipo)}`}>
                  {new Date(ipo.ipo_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                  {ipo.days_until_ipo !== undefined && (
                    <span className="ml-1 text-xs">
                      ({ipo.days_until_ipo === 0 ? 'Today!' : `${ipo.days_until_ipo}d`})
                    </span>
                  )}
                </div>
              </div>
              <div>
                <div className="flex items-center gap-1 text-xs text-slate-500 mb-1">
                  <DollarSign className="w-3 h-3" />
                  Price Range
                </div>
                <div className="text-sm font-medium text-white">
                  {ipo.price_range_low && ipo.price_range_high
                    ? `$${ipo.price_range_low} - $${ipo.price_range_high}`
                    : '-'}
                </div>
              </div>
              <div>
                <div className="flex items-center gap-1 text-xs text-slate-500 mb-1">
                  <TrendingUp className="w-3 h-3" />
                  Shares
                </div>
                <div className="text-sm font-medium text-white">
                  {formatShares(ipo.shares_offered)}
                </div>
              </div>
              <div>
                <div className="flex items-center gap-1 text-xs text-slate-500 mb-1">
                  <Building2 className="w-3 h-3" />
                  Est. Valuation
                </div>
                <div className="text-sm font-medium text-green-400">
                  {formatValuation(ipo.estimated_valuation)}
                </div>
              </div>
            </div>

            {/* Bottom Row: Ranking */}
            <div className="flex items-center justify-between pt-2 border-t border-slate-600/50">
              <div className="text-xs text-slate-500">
                Ranked #{index + 1} by popularity
              </div>
              {ipo.days_until_ipo !== undefined && ipo.days_until_ipo <= 7 && (
                <span className={`text-xs px-2 py-0.5 rounded ${
                  ipo.days_until_ipo <= 1 ? 'bg-red-500/20 text-red-400' : 'bg-yellow-500/20 text-yellow-400'
                }`}>
                  {ipo.days_until_ipo === 0 ? 'IPO Today!' : ipo.days_until_ipo === 1 ? 'IPO Tomorrow!' : 'IPO This Week'}
                </span>
              )}
            </div>
          </div>
        ))}

        {(!data || data.ipos.length === 0) && !loading && (
          <div className="text-center py-8 px-4">
            <Calendar className="w-12 h-12 text-slate-600 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-slate-300 mb-2">No IPO Data Available</h3>
            <p className="text-sm text-slate-500 max-w-md mx-auto">
              {data?.message || "Unable to fetch IPO calendar data from free sources."}
            </p>
            <p className="text-xs text-slate-600 mt-4">
              For real-time IPO data, configure a Finnhub API key in your environment.
            </p>
          </div>
        )}
      </div>

      {/* Footer */}
      {data && data.data_available && (
        <div className="mt-4 pt-4 border-t border-slate-700 text-xs text-slate-500 text-center">
          Showing top {data.ipos.length} IPOs • {data.date_range.from} to {data.date_range.to}
          {data.data_source && data.data_source !== 'none' && (
            <span className="ml-2">• Source: {data.data_source}</span>
          )}
        </div>
      )}
    </div>
  )
}
