import { useState, useEffect } from 'react'
import {
  CheckCircle, XCircle, Clock, AlertCircle, ChevronDown, ChevronUp,
  Activity, Zap, Radio, FileText, TrendingUp, BarChart2, Newspaper,
  Calendar, Brain
} from 'lucide-react'

interface AgentEvent {
  event_type: string
  payload_preview?: string
  payload?: Record<string, unknown>
  timestamp: string
}

interface AgentDetails {
  name: string
  status: string
  last_run: string | null
  run_count: number
  error_count: number
  success_rate: number
  subscriptions: string[]
  recent_events: AgentEvent[]
  description: string
  responsibilities: string[]
}

interface Agent {
  name: string
  status: string
  last_run: string | null
  run_count: number
  error_count: number
  subscriptions?: string[]
}

interface AgentStatusResponse {
  agents: Agent[]
  event_bus_queue_size: number
  is_running: boolean
}

const agentIcons: Record<string, React.ComponentType<{ className?: string }>> = {
  market_scanner: TrendingUp,
  technical_analyst: BarChart2,
  sentiment_analyst: Newspaper,
  ipo_tracker: Calendar,
  chief_strategist: Brain,
}

export default function AgentStatus() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [expandedAgent, setExpandedAgent] = useState<string | null>(null)
  const [agentDetails, setAgentDetails] = useState<Record<string, AgentDetails>>({})
  const [loadingDetails, setLoadingDetails] = useState<string | null>(null)
  const [eventBusInfo, setEventBusInfo] = useState({ queue_size: 0, is_running: false })

  useEffect(() => {
    async function fetchStatus() {
      try {
        const response = await fetch('/api/agents/status')
        if (response.ok) {
          const data: AgentStatusResponse = await response.json()
          setAgents(data.agents || [])
          setEventBusInfo({
            queue_size: data.event_bus_queue_size,
            is_running: data.is_running,
          })
        }
      } catch (error) {
        console.error('Failed to fetch agent status:', error)
      } finally {
        setLoading(false)
      }
    }

    fetchStatus()
    const interval = setInterval(fetchStatus, 10000)
    return () => clearInterval(interval)
  }, [])

  const fetchAgentDetails = async (agentName: string) => {
    if (agentDetails[agentName]) return // Already fetched

    setLoadingDetails(agentName)
    try {
      const response = await fetch(`/api/agents/${agentName}/details`)
      if (response.ok) {
        const data: AgentDetails = await response.json()
        setAgentDetails(prev => ({ ...prev, [agentName]: data }))
      }
    } catch (error) {
      console.error(`Failed to fetch details for ${agentName}:`, error)
    } finally {
      setLoadingDetails(null)
    }
  }

  const toggleAgent = (agentName: string) => {
    if (expandedAgent === agentName) {
      setExpandedAgent(null)
    } else {
      setExpandedAgent(agentName)
      fetchAgentDetails(agentName)
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'running':
        return <CheckCircle className="w-4 h-4 text-green-500" />
      case 'stopped':
        return <XCircle className="w-4 h-4 text-red-500" />
      case 'starting':
        return <Clock className="w-4 h-4 text-yellow-500 animate-pulse" />
      case 'error':
        return <AlertCircle className="w-4 h-4 text-red-500" />
      default:
        return <Clock className="w-4 h-4 text-slate-500" />
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'running':
        return 'text-green-400'
      case 'stopped':
        return 'text-red-400'
      case 'starting':
        return 'text-yellow-400'
      case 'error':
        return 'text-red-400'
      default:
        return 'text-slate-400'
    }
  }

  const formatAgentName = (name: string) => {
    return name
      .split('_')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ')
  }

  const formatTime = (timestamp: string | null) => {
    if (!timestamp) return 'Never'
    const date = new Date(timestamp)
    return date.toLocaleTimeString()
  }

  const formatEventType = (eventType: string) => {
    return eventType
      .split('_')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ')
  }

  const getEventTypeColor = (eventType: string) => {
    if (eventType.includes('signal') || eventType.includes('update')) return 'text-blue-400 bg-blue-500/10'
    if (eventType.includes('error')) return 'text-red-400 bg-red-500/10'
    if (eventType.includes('detected') || eventType.includes('new')) return 'text-green-400 bg-green-500/10'
    return 'text-slate-400 bg-slate-500/10'
  }

  if (loading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="animate-pulse flex items-center justify-between py-3 px-3 bg-slate-700/50 rounded">
            <div className="h-4 bg-slate-600 rounded w-32"></div>
            <div className="h-4 bg-slate-600 rounded w-16"></div>
          </div>
        ))}
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {/* Event Bus Status */}
      <div className="flex items-center justify-between px-3 py-2 bg-slate-700/30 rounded text-xs text-slate-400 mb-3">
        <div className="flex items-center gap-2">
          <Radio className={`w-3 h-3 ${eventBusInfo.is_running ? 'text-green-400' : 'text-red-400'}`} />
          <span>Event Bus: {eventBusInfo.is_running ? 'Running' : 'Stopped'}</span>
        </div>
        <span>Queue: {eventBusInfo.queue_size}</span>
      </div>

      {agents.map((agent) => {
        const isExpanded = expandedAgent === agent.name
        const details = agentDetails[agent.name]
        const AgentIcon = agentIcons[agent.name] || Activity

        return (
          <div
            key={agent.name}
            className="bg-slate-700/50 rounded overflow-hidden transition-all duration-200"
          >
            {/* Agent Header - Clickable */}
            <button
              onClick={() => toggleAgent(agent.name)}
              className="w-full flex items-center justify-between py-3 px-3 hover:bg-slate-700/70 transition-colors"
            >
              <div className="flex items-center gap-3">
                {getStatusIcon(agent.status)}
                <AgentIcon className="w-4 h-4 text-slate-400" />
                <span className="text-white text-sm font-medium">
                  {formatAgentName(agent.name)}
                </span>
              </div>
              <div className="flex items-center gap-3">
                <div className="text-right text-xs">
                  <span className="text-slate-400">Runs: {agent.run_count}</span>
                  {agent.error_count > 0 && (
                    <span className="text-red-400 ml-2">Errors: {agent.error_count}</span>
                  )}
                </div>
                {isExpanded ? (
                  <ChevronUp className="w-4 h-4 text-slate-400" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-slate-400" />
                )}
              </div>
            </button>

            {/* Expanded Content */}
            {isExpanded && (
              <div className="border-t border-slate-600/50 bg-slate-800/50">
                {loadingDetails === agent.name ? (
                  <div className="p-4 text-center">
                    <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-400 mx-auto"></div>
                    <p className="text-slate-400 text-sm mt-2">Loading details...</p>
                  </div>
                ) : details ? (
                  <div className="p-4 space-y-4">
                    {/* Description */}
                    <div>
                      <p className="text-sm text-slate-300">{details.description}</p>
                    </div>

                    {/* Stats Grid */}
                    <div className="grid grid-cols-4 gap-3">
                      <div className="bg-slate-700/50 rounded p-2 text-center">
                        <div className="text-lg font-bold text-white">{details.run_count}</div>
                        <div className="text-xs text-slate-400">Total Runs</div>
                      </div>
                      <div className="bg-slate-700/50 rounded p-2 text-center">
                        <div className="text-lg font-bold text-red-400">{details.error_count}</div>
                        <div className="text-xs text-slate-400">Errors</div>
                      </div>
                      <div className="bg-slate-700/50 rounded p-2 text-center">
                        <div className={`text-lg font-bold ${details.success_rate >= 90 ? 'text-green-400' : details.success_rate >= 70 ? 'text-yellow-400' : 'text-red-400'}`}>
                          {details.success_rate}%
                        </div>
                        <div className="text-xs text-slate-400">Success Rate</div>
                      </div>
                      <div className="bg-slate-700/50 rounded p-2 text-center">
                        <div className={`text-lg font-bold ${getStatusColor(details.status)}`}>
                          {details.status.charAt(0).toUpperCase() + details.status.slice(1)}
                        </div>
                        <div className="text-xs text-slate-400">Status</div>
                      </div>
                    </div>

                    {/* Last Run */}
                    <div className="flex items-center gap-2 text-sm">
                      <Clock className="w-4 h-4 text-slate-500" />
                      <span className="text-slate-400">Last Run:</span>
                      <span className="text-white">{formatTime(details.last_run)}</span>
                    </div>

                    {/* Responsibilities */}
                    <div>
                      <h4 className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
                        <Zap className="w-4 h-4 text-yellow-400" />
                        Responsibilities
                      </h4>
                      <ul className="space-y-1">
                        {details.responsibilities.map((resp, idx) => (
                          <li key={idx} className="text-xs text-slate-400 flex items-start gap-2">
                            <span className="text-slate-500 mt-0.5">•</span>
                            {resp}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Subscriptions */}
                    {details.subscriptions.length > 0 && (
                      <div>
                        <h4 className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
                          <Radio className="w-4 h-4 text-blue-400" />
                          Subscribed Events
                        </h4>
                        <div className="flex flex-wrap gap-1">
                          {details.subscriptions.map((sub, idx) => (
                            <span
                              key={idx}
                              className="text-xs bg-blue-500/10 text-blue-400 px-2 py-0.5 rounded"
                            >
                              {formatEventType(sub)}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Recent Events */}
                    {details.recent_events.length > 0 && (
                      <div>
                        <h4 className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
                          <FileText className="w-4 h-4 text-purple-400" />
                          Recent Activity
                        </h4>
                        <div className="space-y-2 max-h-48 overflow-y-auto">
                          {details.recent_events.map((event, idx) => (
                            <div
                              key={idx}
                              className="bg-slate-700/30 rounded p-2 text-xs"
                            >
                              <div className="flex items-center justify-between mb-1">
                                <span className={`px-1.5 py-0.5 rounded ${getEventTypeColor(event.event_type)}`}>
                                  {formatEventType(event.event_type)}
                                </span>
                                <span className="text-slate-500">
                                  {new Date(event.timestamp).toLocaleTimeString()}
                                </span>
                              </div>
                              {event.payload_preview && (
                                <p className="text-slate-400 truncate mt-1">
                                  {event.payload_preview}
                                </p>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-4 text-center text-slate-400 text-sm">
                    Failed to load details
                  </div>
                )}
              </div>
            )}
          </div>
        )
      })}

      {agents.length === 0 && (
        <div className="text-center text-slate-400 py-4">
          No agents registered
        </div>
      )}
    </div>
  )
}
