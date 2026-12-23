import React from 'react'
import ReactDOM from 'react-dom/client'

if (import.meta.env.VITE_APP_MODE === 'workspace') {
  void import('./workspace-main')
} else {
  void Promise.all([import('./App'), import('./index.css')]).then(([{ default: App }]) => {
    ReactDOM.createRoot(document.getElementById('root')!).render(
      <React.StrictMode><App /></React.StrictMode>,
    )
  })
}
