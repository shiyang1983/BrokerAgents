import Dashboard from './components/Dashboard'
import { useWebSocket } from './hooks/useWebSocket'

function App() {
  const { isConnected, events } = useWebSocket()

  return (
    <div className="min-h-screen bg-slate-900">
      <header className="bg-slate-800 border-b border-slate-700 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-white">Broker Agents</h1>
            <span className="text-sm text-slate-400">Multi-Agent Trading Analysis</span>
          </div>
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`}></span>
            <span className="text-sm text-slate-400">
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
        </div>
      </header>
      <main>
        <Dashboard events={events} />
      </main>
    </div>
  )
}

export default App
