import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import type { ToastItem } from '../types'

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[]
  onDismiss: (id: string) => void
}) {
  if (!toasts.length) return null
  return (
    <div className="toast-stack" role="region" aria-label="Notifications">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.tone}`} role="status">
          {toast.tone === 'success' && <CheckCircle2 size={15} />}
          {toast.tone === 'error' && <AlertCircle size={15} />}
          {toast.tone === 'info' && <Info size={15} />}
          <span>{toast.message}</span>
          <button
            type="button"
            className="toast-close"
            onClick={() => onDismiss(toast.id)}
            aria-label="Dismiss notification"
          >
            <X size={13} />
          </button>
        </div>
      ))}
    </div>
  )
}
