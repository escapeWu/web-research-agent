import { ChatContainer } from './components/Chat/ChatContainer'
import { AgentStatus } from './components/Status/AgentStatus'
import { WorkflowHeader, StageStepper } from './components/Workflow'

function App() {
  return (
    <div className="min-h-screen bg-dark-bg flex flex-col">
      {/* Workflow Header */}
      <WorkflowHeader />

      {/* Stage Progress */}
      <StageStepper />

      {/* Header */}
      <header className="border-b border-dark-border px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-primary-600 rounded-lg flex items-center justify-center">
              <span className="text-xl">🔬</span>
            </div>
            <div>
              <h1 className="text-xl font-bold text-dark-text">Research Agent</h1>
              <p className="text-sm text-dark-muted">Multi-agent research with real-time updates</p>
            </div>
          </div>
          <AgentStatus />
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 overflow-hidden">
        <ChatContainer />
      </main>
    </div>
  )
}

export default App
