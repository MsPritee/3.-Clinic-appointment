import { ArrowLeft, Stethoscope } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-ink-50 px-4 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand-800 text-brand-200">
        <Stethoscope className="h-6 w-6" />
      </span>
      <p className="mt-6 font-mono text-xs font-semibold uppercase tracking-[0.2em] text-brand-700">404</p>
      <h1 className="mt-2 font-display text-2xl font-semibold text-ink-950">This page has moved on</h1>
      <p className="mt-2 max-w-sm text-sm text-ink-500">
        The page you are looking for does not exist. Head back to the clinic directory or your workspace.
      </p>
      <div className="mt-6 flex gap-2">
        <Link to="/" className="btn-secondary">
          <ArrowLeft className="h-4 w-4" /> Public site
        </Link>
        <Link to="/app" className="btn-primary">
          Open workspace
        </Link>
      </div>
    </div>
  )
}
