import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowLeft, Loader2, MailCheck } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/layout/AuthShell'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'

const schema = z.object({ email: z.string().email('Enter a valid email address') })
type FormValues = z.infer<typeof schema>

export default function ForgotPasswordPage() {
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    try {
      await api.post('/auth/forgot-password', values, { skipAuth: true })
      setSent(true)
    } catch (err) {
      setError(errorMessage(err))
    }
  })

  return (
    <AuthShell
      title="Reset your password"
      subtitle="We will email you a secure link that expires in 30 minutes."
      footer={
        <Link to="/login" className="link inline-flex items-center gap-1.5">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to sign in
        </Link>
      }
    >
      {sent ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          <MailCheck className="mb-2 h-6 w-6" />
          If an account exists for that email, a reset link is on its way. In local development, check
          <code className="mx-1 rounded bg-white/70 px-1">backend/var/dev_mail</code>.
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <div>
            <label className="label" htmlFor="email">
              Account email
            </label>
            <input id="email" type="email" className="input" placeholder="you@clinic.com" {...register('email')} />
            {errors.email && <p className="mt-1 text-xs font-medium text-red-600">{errors.email.message}</p>}
          </div>
          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
          )}
          <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Send reset link
          </button>
        </form>
      )}
    </AuthShell>
  )
}
