import { createRoot } from 'react-dom/client'

import { App } from './app/App'
import { AppErrorBoundary } from './components/ui/AppErrorBoundary'
import './styles/index.css'
import './styles/primitives.css'

const container = document.getElementById('root')
if (!container) throw new Error('Root element not found')

createRoot(container).render(
  <AppErrorBoundary>
    <App />
  </AppErrorBoundary>,
)
