import { Component, type ErrorInfo, type ReactNode } from 'react'

interface State {
  error: Error | null
}

export class AppErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled application error', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen flex-col items-center justify-center bg-ink-50 px-4 text-center">
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.2em] text-red-600">Something broke</p>
          <h1 className="mt-2 font-display text-2xl font-semibold text-ink-950">The workspace hit an unexpected error</h1>
          <p className="mt-2 max-w-md text-sm text-ink-500">
            Refresh the page to try again. If the problem continues, sign out and back in.
          </p>
          <div className="mt-6 flex gap-2">
            <button type="button" className="btn-secondary" onClick={() => window.location.assign('/')}>
              Public site
            </button>
            <button type="button" className="btn-primary" onClick={() => window.location.reload()}>
              Reload
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
