import { ArrowRight, LogOut, ShieldAlert } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '@/lib/auth-context'

export default function NoAccessPage() {
  const { logout, isPlatformAdmin, user } = useAuth()
  const navigate = useNavigate()

  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-ink-50 px-4 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
        <ShieldAlert className="h-6 w-6" />
      </span>
      <h1 className="mt-5 font-display text-2xl font-semibold text-ink-950">No workspace access yet</h1>
      <p className="mt-2 max-w-md text-sm leading-6 text-ink-500">
        {user?.full_name ? `You are signed in as ${user.email}, but ` : ''}
        this account is not linked to an active clinic. Ask a clinic administrator to invite you, or sign in with a
        different account.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-2">
        <Link to="/" className="btn-secondary">
          Browse clinics <ArrowRight className="h-4 w-4" />
        </Link>
        {isPlatformAdmin && (
          <Link to="/platform" className="btn-primary">
            Platform console
          </Link>
        )}
        <button type="button" className="btn-ghost" onClick={signOut}>
          <LogOut className="h-4 w-4" /> Sign out
        </button>
      </div>
    </div>
  )
}
