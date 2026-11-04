import { CheckCircle2, Loader2, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AuthShell } from '@/components/layout/AuthShell'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'

export default function VerifyEmailPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [state, setState] = useState<'loading' | 'done' | 'error'>('loading')
  const [message, setMessage] = useState('')

  useEffect(() => {
    if (!token) {
      setState('error')
      setMessage('This verification link is missing its token.')
      return
    }
    api
      .post<{ message: string }>('/auth/verify-email', { token }, { skipAuth: true })
      .then((response) => {
        setMessage(response.message)
        setState('done')
      })
      .catch((error) => {
        setMessage(errorMessage(error, 'This verification link is invalid or expired.'))
        setState('error')
      })
  }, [token])

  return (
    <AuthShell title="Email verification" subtitle="Confirming your address with ClinicFlow.">
      <div className="flex flex-col items-center gap-3 rounded-xl border border-ink-200 bg-white p-6 text-center">
        {state === 'loading' && <Loader2 className="h-8 w-8 animate-spin text-brand-600" />}
        {state === 'done' && <CheckCircle2 className="h-8 w-8 text-emerald-600" />}
        {state === 'error' && <XCircle className="h-8 w-8 text-red-600" />}
        <p className="text-sm text-ink-600">
          {state === 'loading' ? 'Verifying your email…' : message}
        </p>
        <Link to="/login" className="link text-sm">
          Continue to sign in
        </Link>
      </div>
    </AuthShell>
  )
}
