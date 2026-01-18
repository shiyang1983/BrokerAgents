import { useState, useEffect } from 'react'
import {
  Wallet, TrendingUp, DollarSign, BarChart3,
  ArrowUpCircle, ArrowDownCircle, RefreshCw, History, PieChart, AlertCircle
} from 'lucide-react'

interface Position {
  id: number
  symbol: string
  quantity: number
  average_cost: number
  current_price: number
  market_value: number
  unrealized_profit_loss: number
  unrealized_profit_loss_percent: number
}

interface Transaction {
  id: number
  symbol: string
  transaction_type: string
  quantity: number
  price: number
  total_amount: number
  prediction_direction?: string
  prediction_confidence?: number
  trade_reason?: string
  realized_profit_loss?: number
  realized_profit_loss_percent?: number
  created_at: string
}

interface Account {
  id: number
  name: string
  initial_balance: number
  cash_balance: number
  total_value: number
  total_profit_loss: number
  total_profit_loss_percent: number
  winning_trades: number
  losing_trades: number
  total_trades: number
}

interface Portfolio {
  account: Account
  positions: Position[]
  position_count: number
  total_invested: number
  total_market_value: number
}

export default function TradingPanel() {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<'portfolio' | 'trade' | 'history'>('portfolio')

  // Trade form state
  const [tradeSymbol, setTradeSymbol] = useState('')
  const [tradeQuantity, setTradeQuantity] = useState('')
  const [tradeReason, setTradeReason] = useState('')
  const [tradeError, setTradeError] = useState('')
  const [tradeSuccess, setTradeSuccess] = useState('')
  const [isTrading, setIsTrading] = useState(false)

  const fetchPortfolio = async () => {
    try {
      const response = await fetch('/api/trading/portfolio')
      if (response.ok) {
        const data = await response.json()
        setPortfolio(data)
      }
    } catch (error) {
      console.error('Failed to fetch portfolio:', error)
    } finally {
      setLoading(false)
    }
  }

  const fetchTransactions = async () => {
    try {
      const response = await fetch('/api/trading/transactions?limit=20')
      if (response.ok) {
        const data = await response.json()
        setTransactions(data)
      }
    } catch (error) {
      console.error('Failed to fetch transactions:', error)
    }
  }

  useEffect(() => {
    fetchPortfolio()
    fetchTransactions()
    const interval = setInterval(() => {
      fetchPortfolio()
      fetchTransactions()
    }, 30000)
    return () => clearInterval(interval)
  }, [])

  const executeTrade = async (type: 'buy' | 'sell') => {
    setTradeError('')
    setTradeSuccess('')

    if (!tradeSymbol || !tradeQuantity) {
      setTradeError('Please enter symbol and quantity')
      return
    }

    const quantity = parseInt(tradeQuantity)
    if (isNaN(quantity) || quantity <= 0) {
      setTradeError('Invalid quantity')
      return
    }

    setIsTrading(true)

    try {
      const response = await fetch('/api/trading/trade', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          symbol: tradeSymbol.toUpperCase(),
          transaction_type: type,
          quantity: quantity,
          trade_reason: tradeReason || `Manual ${type} order`,
        }),
      })

      const result = await response.json()

      if (response.ok && result.success) {
        setTradeSuccess(`${type.toUpperCase()} order executed: ${quantity} shares of ${tradeSymbol.toUpperCase()} at $${result.price.toFixed(2)}`)
        setTradeSymbol('')
        setTradeQuantity('')
        setTradeReason('')
        fetchPortfolio()
        fetchTransactions()
      } else {
        setTradeError(result.detail || result.error || 'Trade failed')
      }
    } catch (error) {
      setTradeError('Failed to execute trade')
    } finally {
      setIsTrading(false)
    }
  }

  const resetAccount = async () => {
    if (!confirm('Are you sure you want to reset your account? All positions and history will be cleared.')) {
      return
    }

    try {
      const response = await fetch('/api/trading/reset', { method: 'POST' })
      if (response.ok) {
        fetchPortfolio()
        fetchTransactions()
        setTradeSuccess('Account reset successfully')
      }
    } catch (error) {
      setTradeError('Failed to reset account')
    }
  }

  if (loading) {
    return (
      <div className="bg-slate-800 rounded-lg p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-slate-700 rounded w-1/3"></div>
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
          <Wallet className="w-6 h-6 text-green-400" />
          Paper Trading
        </h2>
        <div className="flex items-center gap-2">
          <button
            onClick={() => { fetchPortfolio(); fetchTransactions(); }}
            className="p-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded"
            title="Refresh"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          <button
            onClick={resetAccount}
            className="px-3 py-1 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10 rounded"
          >
            Reset Account
          </button>
        </div>
      </div>

      {/* Account Summary */}
      {portfolio && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-slate-700/50 rounded-lg p-4">
            <div className="flex items-center gap-2 text-slate-400 text-sm mb-1">
              <DollarSign className="w-4 h-4" />
              Total Value
            </div>
            <div className="text-2xl font-bold text-white">
              ${portfolio.account.total_value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className={`text-sm ${portfolio.account.total_profit_loss >= 0 ? 'text-green-400' : 'text-red-400'}`}>
              {portfolio.account.total_profit_loss >= 0 ? '+' : ''}
              ${portfolio.account.total_profit_loss.toFixed(2)} ({portfolio.account.total_profit_loss_percent.toFixed(2)}%)
            </div>
          </div>

          <div className="bg-slate-700/50 rounded-lg p-4">
            <div className="flex items-center gap-2 text-slate-400 text-sm mb-1">
              <Wallet className="w-4 h-4" />
              Cash Available
            </div>
            <div className="text-2xl font-bold text-white">
              ${portfolio.account.cash_balance.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-sm text-slate-500">
              of ${portfolio.account.initial_balance.toLocaleString()}
            </div>
          </div>

          <div className="bg-slate-700/50 rounded-lg p-4">
            <div className="flex items-center gap-2 text-slate-400 text-sm mb-1">
              <BarChart3 className="w-4 h-4" />
              Win Rate
            </div>
            <div className="text-2xl font-bold text-white">
              {portfolio.account.total_trades > 0
                ? ((portfolio.account.winning_trades / portfolio.account.total_trades) * 100).toFixed(1)
                : 0}%
            </div>
            <div className="text-sm text-slate-500">
              {portfolio.account.winning_trades}W / {portfolio.account.losing_trades}L
            </div>
          </div>

          <div className="bg-slate-700/50 rounded-lg p-4">
            <div className="flex items-center gap-2 text-slate-400 text-sm mb-1">
              <PieChart className="w-4 h-4" />
              Positions
            </div>
            <div className="text-2xl font-bold text-white">
              {portfolio.position_count}
            </div>
            <div className="text-sm text-slate-500">
              ${portfolio.total_market_value.toFixed(2)} invested
            </div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2 mb-4 border-b border-slate-700 pb-2">
        {(['portfolio', 'trade', 'history'] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 rounded-t text-sm font-medium transition-colors ${
              activeTab === tab
                ? 'bg-slate-700 text-white'
                : 'text-slate-400 hover:text-white hover:bg-slate-700/50'
            }`}
          >
            {tab === 'portfolio' && <PieChart className="w-4 h-4 inline mr-2" />}
            {tab === 'trade' && <DollarSign className="w-4 h-4 inline mr-2" />}
            {tab === 'history' && <History className="w-4 h-4 inline mr-2" />}
            {tab.charAt(0).toUpperCase() + tab.slice(1)}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'portfolio' && portfolio && (
        <div className="space-y-3">
          {portfolio.positions.length > 0 ? (
            portfolio.positions.map((position) => (
              <div
                key={position.id}
                className="flex items-center justify-between p-3 bg-slate-700/50 rounded-lg"
              >
                <div>
                  <div className="font-bold text-white">{position.symbol}</div>
                  <div className="text-sm text-slate-400">
                    {position.quantity} shares @ ${position.average_cost.toFixed(2)}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-white">${position.market_value.toFixed(2)}</div>
                  <div className={`text-sm ${position.unrealized_profit_loss >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {position.unrealized_profit_loss >= 0 ? '+' : ''}
                    ${position.unrealized_profit_loss.toFixed(2)} ({position.unrealized_profit_loss_percent.toFixed(2)}%)
                  </div>
                </div>
                <button
                  onClick={() => {
                    setTradeSymbol(position.symbol)
                    setTradeQuantity(position.quantity.toString())
                    setActiveTab('trade')
                  }}
                  className="ml-4 px-3 py-1 text-xs bg-red-500/20 text-red-400 rounded hover:bg-red-500/30"
                >
                  Sell
                </button>
              </div>
            ))
          ) : (
            <div className="text-center text-slate-400 py-8">
              No positions. Start trading to build your portfolio!
            </div>
          )}
        </div>
      )}

      {activeTab === 'trade' && (
        <div className="space-y-4">
          {tradeError && (
            <div className="flex items-center gap-2 p-3 bg-red-500/20 text-red-400 rounded">
              <AlertCircle className="w-4 h-4" />
              {tradeError}
            </div>
          )}
          {tradeSuccess && (
            <div className="flex items-center gap-2 p-3 bg-green-500/20 text-green-400 rounded">
              <TrendingUp className="w-4 h-4" />
              {tradeSuccess}
            </div>
          )}

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-slate-400 mb-1">Symbol</label>
              <input
                type="text"
                value={tradeSymbol}
                onChange={(e) => setTradeSymbol(e.target.value.toUpperCase())}
                placeholder="e.g., AAPL"
                className="w-full px-3 py-2 bg-slate-700 text-white rounded border border-slate-600 focus:border-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Quantity</label>
              <input
                type="number"
                value={tradeQuantity}
                onChange={(e) => setTradeQuantity(e.target.value)}
                placeholder="e.g., 10"
                min="1"
                className="w-full px-3 py-2 bg-slate-700 text-white rounded border border-slate-600 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm text-slate-400 mb-1">Reason (optional)</label>
            <input
              type="text"
              value={tradeReason}
              onChange={(e) => setTradeReason(e.target.value)}
              placeholder="e.g., Following prediction signal"
              className="w-full px-3 py-2 bg-slate-700 text-white rounded border border-slate-600 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="flex gap-4">
            <button
              onClick={() => executeTrade('buy')}
              disabled={isTrading}
              className="flex-1 flex items-center justify-center gap-2 px-4 py-3 bg-green-600 hover:bg-green-700 text-white rounded font-medium disabled:opacity-50"
            >
              <ArrowUpCircle className="w-5 h-5" />
              Buy
            </button>
            <button
              onClick={() => executeTrade('sell')}
              disabled={isTrading}
              className="flex-1 flex items-center justify-center gap-2 px-4 py-3 bg-red-600 hover:bg-red-700 text-white rounded font-medium disabled:opacity-50"
            >
              <ArrowDownCircle className="w-5 h-5" />
              Sell
            </button>
          </div>

          <div className="text-sm text-slate-500 text-center">
            Cash Available: ${portfolio?.account.cash_balance.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
        </div>
      )}

      {activeTab === 'history' && (
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {transactions.length > 0 ? (
            transactions.map((tx) => (
              <div
                key={tx.id}
                className="flex items-center justify-between p-3 bg-slate-700/50 rounded-lg"
              >
                <div className="flex items-center gap-3">
                  {tx.transaction_type === 'buy' ? (
                    <ArrowUpCircle className="w-5 h-5 text-green-400" />
                  ) : (
                    <ArrowDownCircle className="w-5 h-5 text-red-400" />
                  )}
                  <div>
                    <div className="font-medium text-white">
                      {tx.transaction_type.toUpperCase()} {tx.quantity} {tx.symbol}
                    </div>
                    <div className="text-xs text-slate-400">
                      @ ${tx.price.toFixed(2)} = ${tx.total_amount.toFixed(2)}
                    </div>
                    {tx.trade_reason && (
                      <div className="text-xs text-slate-500 mt-1">{tx.trade_reason}</div>
                    )}
                  </div>
                </div>
                <div className="text-right">
                  {tx.realized_profit_loss !== null && tx.realized_profit_loss !== undefined && (
                    <div className={`font-medium ${tx.realized_profit_loss >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                      {tx.realized_profit_loss >= 0 ? '+' : ''}${tx.realized_profit_loss.toFixed(2)}
                    </div>
                  )}
                  <div className="text-xs text-slate-500">
                    {new Date(tx.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="text-center text-slate-400 py-8">
              No transactions yet. Start trading!
            </div>
          )}
        </div>
      )}
    </div>
  )
}
