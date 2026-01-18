import { useState, useEffect } from 'react'
import { TrendingUp, TrendingDown, Minus, AlertTriangle, ChevronDown, ChevronUp, Activity, Target, BarChart3, Info, Building2, DollarSign, ExternalLink, PieChart, ShoppingCart, X } from 'lucide-react'

interface Signal {
  symbol: string
  direction: string
  direction_value: number
  strength: number
  timeframe: string
  source_agent: string
  indicators: Record<string, number>
  explanation: string
  timestamp: string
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

interface SignalsResponse {
  symbol: string
  prediction_direction: string
  confidence: number
  signals: Signal[]
  signal_count: number
}

interface Fundamentals {
  symbol: string
  name: string
  sector?: string
  industry?: string
  description?: string
  website?: string
  market_cap?: number
  pe_ratio?: number
  forward_pe?: number
  eps?: number
  dividend_yield?: number
  revenue?: number
  profit_margin?: number
  return_on_equity?: number
  debt_to_equity?: number
  beta?: number
  fifty_two_week_high?: number
  fifty_two_week_low?: number
  target_mean_price?: number
  recommendation_key?: string
  number_of_analyst_opinions?: number
}

interface PredictionCardProps {
  prediction: Prediction
}

export default function PredictionCard({ prediction }: PredictionCardProps) {
  const [isExpanded, setIsExpanded] = useState(false)
  const [signals, setSignals] = useState<Signal[]>([])
  const [loadingSignals, setLoadingSignals] = useState(false)
  const [fundamentals, setFundamentals] = useState<Fundamentals | null>(null)
  const [loadingFundamentals, setLoadingFundamentals] = useState(false)
  const [showFundamentals, setShowFundamentals] = useState(false)

  // Trading state
  const [showTradeModal, setShowTradeModal] = useState(false)
  const [tradeQuantity, setTradeQuantity] = useState('10')
  const [isTrading, setIsTrading] = useState(false)
  const [tradeResult, setTradeResult] = useState<{ success: boolean; message: string } | null>(null)

  const executeTrade = async (type: 'buy' | 'sell') => {
    const quantity = parseInt(tradeQuantity)
    if (isNaN(quantity) || quantity <= 0) {
      setTradeResult({ success: false, message: 'Invalid quantity' })
      return
    }

    setIsTrading(true)
    setTradeResult(null)

    try {
      const response = await fetch('/api/trading/trade', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          symbol: prediction.symbol,
          transaction_type: type,
          quantity: quantity,
          prediction_direction: prediction.direction,
          prediction_confidence: prediction.confidence,
          trade_reason: `Prediction-based ${type}: ${prediction.direction} signal with ${Math.round(prediction.confidence * 100)}% confidence. Target: $${prediction.price_target?.toFixed(2) || 'N/A'}, Stop: $${prediction.stop_loss?.toFixed(2) || 'N/A'}`,
        }),
      })

      const result = await response.json()

      if (response.ok && result.success) {
        setTradeResult({
          success: true,
          message: `${type.toUpperCase()} ${quantity} ${prediction.symbol} @ $${result.price.toFixed(2)}`
        })
        setTimeout(() => {
          setShowTradeModal(false)
          setTradeResult(null)
        }, 2000)
      } else {
        setTradeResult({ success: false, message: result.detail || result.error || 'Trade failed' })
      }
    } catch (error) {
      setTradeResult({ success: false, message: 'Failed to execute trade' })
    } finally {
      setIsTrading(false)
    }
  }

  const isBullish = prediction.direction.includes('buy')
  const isBearish = prediction.direction.includes('sell')

  const directionConfig = {
    strong_buy: { label: 'Strong Buy', color: 'text-green-400', bg: 'bg-green-500/20', icon: TrendingUp },
    buy: { label: 'Buy', color: 'text-green-400', bg: 'bg-green-500/10', icon: TrendingUp },
    neutral: { label: 'Neutral', color: 'text-slate-400', bg: 'bg-slate-500/10', icon: Minus },
    sell: { label: 'Sell', color: 'text-red-400', bg: 'bg-red-500/10', icon: TrendingDown },
    strong_sell: { label: 'Strong Sell', color: 'text-red-400', bg: 'bg-red-500/20', icon: TrendingDown },
  }

  const config = directionConfig[prediction.direction as keyof typeof directionConfig] || directionConfig.neutral
  const Icon = config.icon

  const riskColors = {
    low: 'text-green-400',
    medium: 'text-yellow-400',
    high: 'text-red-400',
  }

  const confidencePercent = Math.round(prediction.confidence * 100)

  // Fetch signals when expanded
  useEffect(() => {
    if (isExpanded && signals.length === 0) {
      setLoadingSignals(true)
      fetch(`/api/predictions/${prediction.symbol}/signals`)
        .then(res => res.json())
        .then((data: SignalsResponse) => {
          setSignals(data.signals || [])
        })
        .catch(err => {
          console.error('Failed to fetch signals:', err)
        })
        .finally(() => {
          setLoadingSignals(false)
        })
    }
  }, [isExpanded, prediction.symbol, signals.length])

  // Fetch fundamentals when requested
  useEffect(() => {
    if (showFundamentals && !fundamentals) {
      setLoadingFundamentals(true)
      fetch(`/api/stocks/${prediction.symbol}/fundamentals`)
        .then(res => res.json())
        .then((data: Fundamentals) => {
          setFundamentals(data)
        })
        .catch(err => {
          console.error('Failed to fetch fundamentals:', err)
        })
        .finally(() => {
          setLoadingFundamentals(false)
        })
    }
  }, [showFundamentals, prediction.symbol, fundamentals])

  const formatLargeNumber = (num: number | undefined) => {
    if (!num) return '-'
    if (num >= 1e12) return `$${(num / 1e12).toFixed(2)}T`
    if (num >= 1e9) return `$${(num / 1e9).toFixed(2)}B`
    if (num >= 1e6) return `$${(num / 1e6).toFixed(2)}M`
    return `$${num.toLocaleString()}`
  }

  const formatPercent = (num: number | undefined) => {
    if (num === undefined || num === null) return '-'
    return `${(num * 100).toFixed(2)}%`
  }

  // Parse markdown-style summary into sections
  const parseSummary = (summary: string) => {
    const sections: { title: string; content: string[] }[] = []
    let currentSection = { title: 'Overview', content: [] as string[] }

    const lines = summary.split('\n')
    for (const line of lines) {
      if (line.startsWith('## ')) {
        if (currentSection.content.length > 0) {
          sections.push(currentSection)
        }
        currentSection = { title: line.replace('## ', ''), content: [] }
      } else if (line.startsWith('### ')) {
        if (currentSection.content.length > 0) {
          sections.push(currentSection)
        }
        currentSection = { title: line.replace('### ', ''), content: [] }
      } else if (line.trim()) {
        currentSection.content.push(line)
      }
    }
    if (currentSection.content.length > 0) {
      sections.push(currentSection)
    }
    return sections
  }

  const getSignalColor = (direction: string) => {
    if (direction.includes('buy')) return 'text-green-400 bg-green-500/10 border-green-500/30'
    if (direction.includes('sell')) return 'text-red-400 bg-red-500/10 border-red-500/30'
    return 'text-slate-400 bg-slate-500/10 border-slate-500/30'
  }

  const getStrengthBar = (strength: number) => {
    const percent = Math.round(strength * 100)
    return (
      <div className="flex items-center gap-2">
        <div className="flex-1 h-1.5 bg-slate-700 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full ${strength > 0.7 ? 'bg-green-500' : strength > 0.4 ? 'bg-yellow-500' : 'bg-slate-500'}`}
            style={{ width: `${percent}%` }}
          />
        </div>
        <span className="text-xs text-slate-400 w-8">{percent}%</span>
      </div>
    )
  }

  return (
    <div className={`bg-slate-800 rounded-lg border-l-4 ${isBullish ? 'border-green-500' : isBearish ? 'border-red-500' : 'border-slate-500'} transition-all duration-200`}>
      {/* Main Card Content */}
      <div className="p-4">
        {/* Header */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <span className="text-xl font-bold text-white">{prediction.symbol}</span>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${config.bg} ${config.color}`}>
              {config.label}
            </span>
          </div>
          <Icon className={`w-5 h-5 ${config.color}`} />
        </div>

        {/* Confidence Bar */}
        <div className="mb-3">
          <div className="flex justify-between text-sm mb-1">
            <span className="text-slate-400">Confidence</span>
            <span className="text-white font-medium">{confidencePercent}%</span>
          </div>
          <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${isBullish ? 'bg-green-500' : isBearish ? 'bg-red-500' : 'bg-slate-500'}`}
              style={{ width: `${confidencePercent}%` }}
            />
          </div>
        </div>

        {/* Price Targets */}
        <div className="grid grid-cols-3 gap-2 mb-3 text-sm">
          <div>
            <span className="text-slate-400 block">Current</span>
            <span className="text-white font-medium">${prediction.price_at_prediction.toFixed(2)}</span>
          </div>
          <div>
            <span className="text-slate-400 block">Target</span>
            <span className="text-green-400 font-medium">
              {prediction.price_target ? `$${prediction.price_target.toFixed(2)}` : '-'}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block">Stop</span>
            <span className="text-red-400 font-medium">
              {prediction.stop_loss ? `$${prediction.stop_loss.toFixed(2)}` : '-'}
            </span>
          </div>
        </div>

        {/* Meta */}
        <div className="flex items-center justify-between text-sm border-t border-slate-700 pt-3">
          <span className="text-slate-400 capitalize">{prediction.timeframe.replace('_', ' ')}</span>
          <div className="flex items-center gap-1">
            <AlertTriangle className={`w-3 h-3 ${riskColors[prediction.risk_level as keyof typeof riskColors]}`} />
            <span className={`capitalize ${riskColors[prediction.risk_level as keyof typeof riskColors]}`}>
              {prediction.risk_level} Risk
            </span>
          </div>
        </div>

        {/* Trade Button */}
        <button
          onClick={() => setShowTradeModal(true)}
          className="w-full mt-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium flex items-center justify-center gap-2 transition-colors"
        >
          <ShoppingCart className="w-4 h-4" />
          Trade {prediction.symbol}
        </button>

        {/* Trade Modal */}
        {showTradeModal && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={() => setShowTradeModal(false)}>
            <div className="bg-slate-800 rounded-lg p-6 w-80 border border-slate-700 shadow-xl" onClick={(e) => e.stopPropagation()}>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-bold text-white">Trade {prediction.symbol}</h3>
                <button onClick={() => setShowTradeModal(false)} className="text-slate-400 hover:text-white">
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Prediction Summary */}
              <div className={`p-3 rounded-lg mb-4 ${config.bg}`}>
                <div className="flex items-center gap-2 mb-1">
                  <Icon className={`w-4 h-4 ${config.color}`} />
                  <span className={`font-medium ${config.color}`}>{config.label}</span>
                  <span className="text-slate-400 text-sm">({confidencePercent}% confidence)</span>
                </div>
                <div className="text-xs text-slate-400">
                  Target: ${prediction.price_target?.toFixed(2) || 'N/A'} | Stop: ${prediction.stop_loss?.toFixed(2) || 'N/A'}
                </div>
              </div>

              {/* Quantity Input */}
              <div className="mb-4">
                <label className="block text-sm text-slate-400 mb-1">Quantity</label>
                <input
                  type="number"
                  value={tradeQuantity}
                  onChange={(e) => setTradeQuantity(e.target.value)}
                  min="1"
                  className="w-full px-3 py-2 bg-slate-700 text-white rounded border border-slate-600 focus:border-blue-500 focus:outline-none"
                />
              </div>

              {/* Trade Result */}
              {tradeResult && (
                <div className={`p-3 rounded mb-4 text-sm ${tradeResult.success ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                  {tradeResult.message}
                </div>
              )}

              {/* Trade Buttons */}
              <div className="flex gap-3">
                <button
                  onClick={() => executeTrade('buy')}
                  disabled={isTrading}
                  className="flex-1 py-2 bg-green-600 hover:bg-green-700 text-white rounded font-medium flex items-center justify-center gap-1 disabled:opacity-50"
                >
                  <TrendingUp className="w-4 h-4" />
                  Buy
                </button>
                <button
                  onClick={() => executeTrade('sell')}
                  disabled={isTrading}
                  className="flex-1 py-2 bg-red-600 hover:bg-red-700 text-white rounded font-medium flex items-center justify-center gap-1 disabled:opacity-50"
                >
                  <TrendingDown className="w-4 h-4" />
                  Sell
                </button>
              </div>

              <p className="text-xs text-slate-500 mt-3 text-center">
                Trade will be logged with prediction context
              </p>
            </div>
          </div>
        )}

        {/* Expand Button */}
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="w-full mt-3 pt-3 border-t border-slate-700 flex items-center justify-center gap-2 text-sm text-slate-400 hover:text-white transition-colors"
        >
          {isExpanded ? (
            <>
              <ChevronUp className="w-4 h-4" />
              Hide Analysis
            </>
          ) : (
            <>
              <ChevronDown className="w-4 h-4" />
              Show Detailed Analysis
            </>
          )}
        </button>
      </div>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="border-t border-slate-700 bg-slate-800/50">
          {/* Signals Section */}
          <div className="p-4">
            <div className="flex items-center gap-2 mb-4">
              <Activity className="w-4 h-4 text-blue-400" />
              <h3 className="text-white font-semibold">Supporting Signals</h3>
            </div>

            {loadingSignals ? (
              <div className="text-center py-4">
                <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-400 mx-auto"></div>
                <p className="text-slate-400 text-sm mt-2">Loading signals...</p>
              </div>
            ) : signals.length > 0 ? (
              <div className="space-y-3">
                {signals.map((signal, index) => (
                  <div
                    key={index}
                    className={`p-3 rounded-lg border ${getSignalColor(signal.direction)}`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded text-xs font-medium uppercase ${
                          signal.direction.includes('buy') ? 'bg-green-500/20 text-green-400' :
                          signal.direction.includes('sell') ? 'bg-red-500/20 text-red-400' :
                          'bg-slate-500/20 text-slate-400'
                        }`}>
                          {signal.direction.replace('_', ' ')}
                        </span>
                        <span className="text-xs text-slate-500">
                          from {signal.source_agent.replace('_', ' ')}
                        </span>
                      </div>
                      <div className="text-right">
                        <span className="text-xs text-slate-400">Strength</span>
                      </div>
                    </div>

                    {/* Strength Bar */}
                    {getStrengthBar(signal.strength)}

                    {/* Explanation */}
                    <p className="text-sm text-slate-300 mt-2 leading-relaxed">
                      {signal.explanation}
                    </p>

                    {/* Indicators */}
                    {Object.keys(signal.indicators).length > 0 && (
                      <div className="mt-2 pt-2 border-t border-slate-600/50">
                        <div className="flex items-center gap-1 mb-1">
                          <BarChart3 className="w-3 h-3 text-slate-500" />
                          <span className="text-xs text-slate-500">Indicator Values</span>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          {Object.entries(signal.indicators).slice(0, 6).map(([key, value]) => (
                            <span
                              key={key}
                              className="text-xs bg-slate-700/50 px-2 py-0.5 rounded text-slate-400"
                            >
                              {key.replace(/_/g, ' ')}: {typeof value === 'number' ? value.toFixed(2) : value}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-slate-400 text-sm">No detailed signals available.</p>
            )}
          </div>

          {/* Analysis Breakdown */}
          <div className="p-4 border-t border-slate-700">
            <div className="flex items-center gap-2 mb-4">
              <Target className="w-4 h-4 text-purple-400" />
              <h3 className="text-white font-semibold">Prediction Logic</h3>
            </div>

            {/* Summary Sections */}
            <div className="space-y-4">
              {parseSummary(prediction.summary).map((section, index) => (
                <div key={index}>
                  {section.title !== 'Overview' && (
                    <h4 className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
                      <Info className="w-3 h-3 text-slate-500" />
                      {section.title}
                    </h4>
                  )}
                  <div className="text-sm text-slate-400 space-y-1">
                    {section.content.map((line, lineIndex) => {
                      // Handle markdown-style formatting
                      const formatted = line
                        .replace(/\*\*([^*]+)\*\*/g, '<strong class="text-white">$1</strong>')
                        .replace(/^- /, '• ')
                      return (
                        <p
                          key={lineIndex}
                          dangerouslySetInnerHTML={{ __html: formatted }}
                          className={line.startsWith('- ') || line.startsWith('• ') ? 'ml-2' : ''}
                        />
                      )
                    })}
                  </div>
                </div>
              ))}
            </div>

            {/* Weight Visualization */}
            <div className="mt-4 pt-4 border-t border-slate-600/50">
              <h4 className="text-sm font-medium text-slate-300 mb-3">Signal Weight Distribution</h4>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { name: 'Technical Analysis', weight: 30, color: 'bg-blue-500' },
                  { name: 'Sentiment', weight: 20, color: 'bg-purple-500' },
                  { name: 'Pattern Detection', weight: 15, color: 'bg-cyan-500' },
                  { name: 'News Analysis', weight: 15, color: 'bg-yellow-500' },
                  { name: 'Market Scanning', weight: 10, color: 'bg-green-500' },
                  { name: 'IPO Tracking', weight: 10, color: 'bg-red-500' },
                ].map((item) => (
                  <div key={item.name} className="flex items-center gap-2">
                    <div className={`w-2 h-2 rounded-full ${item.color}`} />
                    <span className="text-xs text-slate-400 flex-1">{item.name}</span>
                    <span className="text-xs text-slate-500">{item.weight}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Fundamentals Section */}
          <div className="p-4 border-t border-slate-700">
            <button
              onClick={() => setShowFundamentals(!showFundamentals)}
              className="flex items-center gap-2 text-sm text-slate-300 hover:text-white transition-colors"
            >
              <Building2 className="w-4 h-4 text-amber-400" />
              <span className="font-semibold">Stock Fundamentals</span>
              {showFundamentals ? (
                <ChevronUp className="w-4 h-4 ml-auto" />
              ) : (
                <ChevronDown className="w-4 h-4 ml-auto" />
              )}
            </button>

            {showFundamentals && (
              <div className="mt-4">
                {loadingFundamentals ? (
                  <div className="text-center py-4">
                    <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-amber-400 mx-auto"></div>
                    <p className="text-slate-400 text-sm mt-2">Loading fundamentals...</p>
                  </div>
                ) : fundamentals ? (
                  <div className="space-y-4">
                    {/* Company Overview */}
                    <div>
                      <h4 className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
                        <Info className="w-3 h-3 text-slate-500" />
                        {fundamentals.name}
                      </h4>
                      {fundamentals.sector && (
                        <p className="text-xs text-slate-500 mb-1">
                          {fundamentals.sector} • {fundamentals.industry}
                        </p>
                      )}
                      {fundamentals.description && (
                        <p className="text-xs text-slate-400 leading-relaxed">
                          {fundamentals.description}
                        </p>
                      )}
                      {fundamentals.website && (
                        <a
                          href={fundamentals.website}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 mt-1"
                        >
                          <ExternalLink className="w-3 h-3" />
                          Company Website
                        </a>
                      )}
                    </div>

                    {/* Key Metrics Grid */}
                    <div className="grid grid-cols-2 gap-3">
                      {/* Valuation */}
                      <div className="bg-slate-700/30 rounded-lg p-3">
                        <div className="flex items-center gap-1 mb-2">
                          <DollarSign className="w-3 h-3 text-green-400" />
                          <span className="text-xs font-medium text-slate-300">Valuation</span>
                        </div>
                        <div className="space-y-1.5">
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Market Cap</span>
                            <span className="text-slate-300">{formatLargeNumber(fundamentals.market_cap)}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">P/E Ratio</span>
                            <span className="text-slate-300">{fundamentals.pe_ratio?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Forward P/E</span>
                            <span className="text-slate-300">{fundamentals.forward_pe?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">EPS</span>
                            <span className="text-slate-300">{fundamentals.eps ? `$${fundamentals.eps.toFixed(2)}` : '-'}</span>
                          </div>
                        </div>
                      </div>

                      {/* Performance */}
                      <div className="bg-slate-700/30 rounded-lg p-3">
                        <div className="flex items-center gap-1 mb-2">
                          <PieChart className="w-3 h-3 text-purple-400" />
                          <span className="text-xs font-medium text-slate-300">Performance</span>
                        </div>
                        <div className="space-y-1.5">
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Revenue</span>
                            <span className="text-slate-300">{formatLargeNumber(fundamentals.revenue)}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Profit Margin</span>
                            <span className="text-slate-300">{formatPercent(fundamentals.profit_margin)}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">ROE</span>
                            <span className="text-slate-300">{formatPercent(fundamentals.return_on_equity)}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Dividend Yield</span>
                            <span className="text-slate-300">{formatPercent(fundamentals.dividend_yield)}</span>
                          </div>
                        </div>
                      </div>

                      {/* Price Range */}
                      <div className="bg-slate-700/30 rounded-lg p-3">
                        <div className="flex items-center gap-1 mb-2">
                          <BarChart3 className="w-3 h-3 text-blue-400" />
                          <span className="text-xs font-medium text-slate-300">52-Week Range</span>
                        </div>
                        <div className="space-y-1.5">
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">High</span>
                            <span className="text-green-400">${fundamentals.fifty_two_week_high?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Low</span>
                            <span className="text-red-400">${fundamentals.fifty_two_week_low?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Debt/Equity</span>
                            <span className="text-slate-300">{fundamentals.debt_to_equity?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Beta</span>
                            <span className="text-slate-300">{fundamentals.beta?.toFixed(2) || '-'}</span>
                          </div>
                        </div>
                      </div>

                      {/* Analyst Ratings */}
                      <div className="bg-slate-700/30 rounded-lg p-3">
                        <div className="flex items-center gap-1 mb-2">
                          <Target className="w-3 h-3 text-amber-400" />
                          <span className="text-xs font-medium text-slate-300">Analyst Ratings</span>
                        </div>
                        <div className="space-y-1.5">
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Target Price</span>
                            <span className="text-slate-300">${fundamentals.target_mean_price?.toFixed(2) || '-'}</span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500">Recommendation</span>
                            <span className={`capitalize ${
                              fundamentals.recommendation_key?.includes('buy') ? 'text-green-400' :
                              fundamentals.recommendation_key?.includes('sell') ? 'text-red-400' :
                              'text-slate-300'
                            }`}>
                              {fundamentals.recommendation_key?.replace('_', ' ') || '-'}
                            </span>
                          </div>
                          <div className="flex justify-between text-xs">
                            <span className="text-slate-500"># Analysts</span>
                            <span className="text-slate-300">{fundamentals.number_of_analyst_opinions || '-'}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-slate-400 text-sm">Failed to load fundamentals.</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
