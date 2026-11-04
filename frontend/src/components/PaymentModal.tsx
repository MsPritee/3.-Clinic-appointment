import { useMutation } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'
import { money } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type { Invoice, InvoiceMini } from '@/lib/types'
import { Modal } from '@/components/ui'

export function PaymentModal({
  open,
  onClose,
  base,
  invoice,
  onPaid,
}: {
  open: boolean
  onClose: () => void
  base: string
  invoice: Invoice | InvoiceMini | null
  onPaid?: (invoice: Invoice) => void
}) {
  const { toast } = useToast()
  const balance = invoice?.balance_minor ?? 0
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState('cash')
  const [reference, setReference] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      api.post<Invoice>(`${base}/invoices/${invoice?.id}/payments`, {
        amount_minor: Math.round(Number(amount || 0) * 100),
        method,
        reference: reference.trim() || null,
      }),
    onSuccess: (result) => {
      toast({ title: 'Payment recorded', description: `${result.invoice_number} is now ${result.status}.`, tone: 'success' })
      onPaid?.(result)
      setAmount('')
      setReference('')
      onClose()
    },
    onError: (err) => setError(errorMessage(err)),
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    const value = Number(amount)
    if (!value || value <= 0) return setError('Enter a payment amount greater than zero.')
    if (value * 100 > balance) return setError(`The maximum outstanding balance is ${money(balance, invoice?.currency ?? 'INR')}.`)
    mutation.mutate()
  }

  if (!invoice) return null

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Record payment"
      description={`${invoice.invoice_number} · balance ${money(invoice.balance_minor, invoice.currency)}`}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="payment-form" className="btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Record payment
          </button>
        </>
      }
    >
      <form id="payment-form" onSubmit={submit} className="space-y-4">
        <div>
          <label className="label" htmlFor="payment-amount">
            Amount ({invoice.currency})
          </label>
          <div className="relative">
            <input
              id="payment-amount"
              type="number"
              min="0.01"
              step="0.01"
              className="input pr-16"
              placeholder={(balance / 100).toFixed(2)}
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              autoFocus
            />
            <button
              type="button"
              className="absolute inset-y-0 right-2 my-auto h-7 rounded-md px-2 text-[11px] font-semibold text-brand-700 hover:bg-brand-50"
              onClick={() => setAmount((balance / 100).toFixed(2))}
            >
              Full balance
            </button>
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="payment-method">
              Method
            </label>
            <select id="payment-method" className="select" value={method} onChange={(event) => setMethod(event.target.value)}>
              <option value="cash">Cash</option>
              <option value="upi">UPI</option>
              <option value="card">Card</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="payment-reference">
              Reference <span className="normal-case text-ink-400">(optional)</span>
            </label>
            <input
              id="payment-reference"
              className="input"
              placeholder="Txn / receipt ref"
              value={reference}
              onChange={(event) => setReference(event.target.value)}
            />
          </div>
        </div>
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          This records a payment at the desk. It does not charge a card or start a live gateway.
        </p>
      </form>
    </Modal>
  )
}
