import { zodResolver } from '@hookform/resolvers/zod'
import { CheckCircle2, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/layout/AuthShell'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'

const schema = z
  .object({
    password: z.string().min(8, 'Use at least 8 characters'),
    confirm: z.string(),
  })
  .refine((values) => values.password === values.confirm, {
    path: ['confirm'],
    message: 'Passwords do not match',
  })
type FormValues = z.infer<typeof schema>

export default function ResetPasswordPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    try {
      await api.post('/auth/reset-password', { token, password: values.password }, { skipAuth: true })
      setDone(true)
    } catch (err) {
      setError(errorMessage(err, 'This reset link may have expired.'))
    }
  })

  return (
    <AuthShell
      title="Choose a new password"
      subtitle="Use at least 8 characters and keep it unique to ClinicFlow."
    >
      {!token ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          This link is missing its reset token. Request a new email from the{' '}
          <Link to="/forgot-password" className="font-semibold underline">
            forgot password
          </Link>{' '}
          page.
        </div>
      ) : done ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          <CheckCircle2 className="mb-2 h-6 w-6" />
          Your password has been updated.{' '}
          <Link to="/login" className="font-semibold underline">
            Sign in
          </Link>{' '}
          with your new password.
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <div>
            <label className="label" htmlFor="password">
              New password
            </label>
            <input id="password" type="password" className="input" {...register('password')} />
            {errors.password && <p className="mt-1 text-xs font-medium text-red-600">{errors.password.message}</p>}
          </div>
          <div>
            <label className="label" htmlFor="confirm">
              Confirm password
            </label>
            <input id="confirm" type="password" className="input" {...register('confirm')} />
            {errors.confirm && <p className="mt-1 text-xs font-medium text-red-600">{errors.confirm.message}</p>}
          </div>
          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
          )}
          <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Update password
          </button>
        </form>
      )}
    </AuthShell>
  )
}
