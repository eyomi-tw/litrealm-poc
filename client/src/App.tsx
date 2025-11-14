import { useState, useEffect } from 'react'

function App() {
  const [health, setHealth] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then(res => res.json())
      .then(data => {
        setHealth(data)
        setLoading(false)
      })
      .catch(err => {
        setError(err.message)
        setLoading(false)
      })
  }, [])

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-16">
        <div className="max-w-3xl mx-auto">
          <h1 className="text-5xl font-bold text-center text-indigo-900 mb-4">
            LitRealm
          </h1>
          <p className="text-xl text-center text-gray-700 mb-12">
            AI-Assisted LitRPG Co-Authoring Platform
          </p>

          <div className="bg-white rounded-lg shadow-lg p-8">
            <h2 className="text-2xl font-semibold text-gray-800 mb-4">
              System Status
            </h2>

            {loading && (
              <div className="text-gray-600">
                <p>Checking backend connection...</p>
              </div>
            )}

            {error && (
              <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                <p className="font-bold">Connection Error</p>
                <p>{error}</p>
                <p className="text-sm mt-2">Make sure the backend is running on http://localhost:8000</p>
              </div>
            )}

            {health && (
              <div className="bg-green-100 border border-green-400 text-green-700 px-4 py-3 rounded">
                <p className="font-bold">✓ Backend Connected</p>
                <div className="mt-2 text-sm">
                  <p>Status: {health.status}</p>
                  <p>Service: {health.service}</p>
                  <p>Version: {health.version}</p>
                </div>
              </div>
            )}

            <div className="mt-8 pt-8 border-t border-gray-200">
              <h3 className="text-lg font-semibold text-gray-800 mb-3">
                What's Next?
              </h3>
              <ul className="space-y-2 text-gray-700">
                <li>✓ Project infrastructure setup complete</li>
                <li>→ Next: Database models and migrations</li>
                <li>→ Then: Authentication system</li>
                <li>→ Then: Project and content management</li>
              </ul>
            </div>
          </div>

          <div className="mt-8 text-center text-gray-600">
            <p>Milestone 1.1: Project Infrastructure Setup</p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default App
