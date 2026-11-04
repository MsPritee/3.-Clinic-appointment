import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowRight, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/layout/AuthShell'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'

const schema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Enter your password'),
})

type FormValues = z.infer<typeof schema>

const demoAccounts = [
  { label: 'Clinic owner', email: 'owner@sunrise.demo' },
  { label: 'Receptionist', email: 'reception@sunrise.demo' },
  { label: 'Doctor', email: 'dr.rao@sunrise.demo' },
  { label: 'Patient', email: 'patient@sunrise.demo' },
  { label: 'Platform admin', email: 'platform@clinicflow.dev' },
]

export default function LoginPage() {
  const { login, status } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  if (status === 'authenticated') return <Navigate to="/app" replace />

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    try {
      await login(values.email, values.password)
      const from = (location.state as { from?: string } | null)?.from
      navigate(from && from.startsWith('/') ? from : '/app', { replace: true })
    } catch (err) {
      setError(errorMessage(err, 'Could not sign in. Check your details and try again.'))
    }
  })

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to your clinic workspace."
      footer={
        <>
          New to ClinicFlow?{' '}
          <Link to="/register" className="link">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <div>
          <label className="label" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            className="input"
            placeholder="you@clinic.com"
            {...register('email')}
          />
          {errors.email && <p className="mt-1 text-xs font-medium text-red-600">{errors.email.message}</p>}
        </div>
        <div>
          <div className="flex items-center justify-between">
            <label className="label" htmlFor="password">
              Password
            </label>
            <Link to="/forgot-password" className="mb-1.5 text-xs font-semibold text-brand-700 hover:underline">
              Forgot password?
            </Link>
          </div>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            className="input"
            placeholder="••••••••"
            {...register('password')}
          />
          {errors.password && <p className="mt-1 text-xs font-medium text-red-600">{errors.password.message}</p>}
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
        )}

        <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          Sign in
          {!isSubmitting && <ArrowRight className="h-4 w-4" />}
        </button>
      </form>

      <div className="mt-7">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-400">Demo workspace</p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {demoAccounts.map((account) => (
            <button
              key={account.email}
              type="button"
              className="rounded-md border border-ink-200 bg-white px-2 py-1 text-[11px] font-medium text-ink-600 transition hover:border-brand-300 hover:text-brand-800"
              onClick={() => {
                setValue('email', account.email)
                setValue('password', 'DemoPass123!')
              }}
            >
              {account.label}
            </button>
          ))}
        </div>
        <p className="mt-2 text-[11px] text-ink-400">Password for all demo accounts: DemoPass123!</p>
      </div>
    </AuthShell>
  )
}
