import { zodResolver } from '@hookform/resolvers/zod'
import { Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/layout/AuthShell'
import { useAuth } from '@/lib/auth-context'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'
import { useToast } from '@/lib/toast'
import type { AuthResponse } from '@/lib/types'

const schema = z
  .object({
    full_name: z.string().min(2, 'Enter your full name'),
    email: z.string().email('Enter a valid email address'),
    phone: z.string().optional(),
    password: z.string().min(8, 'Use at least 8 characters'),
    confirm: z.string(),
    clinic_slug: z.string().optional(),
  })
  .refine((values) => values.password === values.confirm, {
    path: ['confirm'],
    message: 'Passwords do not match',
  })

type FormValues = z.infer<typeof schema>

export default function RegisterPage() {
  const { status, login } = useAuth()
  const navigate = useNavigate()
  const { toast } = useToast()
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  if (status === 'authenticated') return <Navigate to="/app" replace />

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    try {
      await api.post<AuthResponse>(
        '/auth/register',
        {
          full_name: values.full_name,
          email: values.email,
          password: values.password,
          phone: values.phone || null,
          clinic_slug: values.clinic_slug || null,
        },
        { skipAuth: true, skipRefresh: true },
      )
      await login(values.email, values.password)
      toast({
        title: 'Account created',
        description: values.clinic_slug
          ? 'You are now linked to the clinic as a patient.'
          : 'Welcome to ClinicFlow.',
        tone: 'success',
      })
      navigate('/app')
    } catch (err) {
      setError(errorMessage(err, 'Could not create your account.'))
    }
  })

  return (
    <AuthShell
      title="Create your account"
      subtitle="Book visits online, or connect to your clinic workspace."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="link">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-3.5" noValidate>
        <div>
          <label className="label" htmlFor="full_name">
            Full name
          </label>
          <input id="full_name" className="input" placeholder="Ananya Sharma" {...register('full_name')} />
          {errors.full_name && <p className="mt-1 text-xs font-medium text-red-600">{errors.full_name.message}</p>}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="email">
              Email
            </label>
            <input id="email" type="email" className="input" placeholder="you@email.com" {...register('email')} />
            {errors.email && <p className="mt-1 text-xs font-medium text-red-600">{errors.email.message}</p>}
          </div>
          <div>
            <label className="label" htmlFor="phone">
              Phone <span className="normal-case text-ink-400">(optional)</span>
            </label>
            <input id="phone" className="input" placeholder="+91 98…" {...register('phone')} />
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="password">
              Password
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
        </div>
        <div>
          <label className="label" htmlFor="clinic_slug">
            Clinic code <span className="normal-case text-ink-400">(optional)</span>
          </label>
          <input
            id="clinic_slug"
            className="input"
            placeholder="e.g. sunrise"
            {...register('clinic_slug')}
          />
          <p className="mt-1 text-[11px] text-ink-400">
            Use a clinic’s public code to link your patient profile to them.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
        )}

        <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          Create account
        </button>
      </form>
    </AuthShell>
  )
}
