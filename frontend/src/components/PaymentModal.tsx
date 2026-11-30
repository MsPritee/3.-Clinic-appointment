import { useMutation } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'
import { money } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type { Invoice, InvoiceMini, PaymentRecorded, Receipt } from '@/lib/types'
import { Modal } from '@/components/ui'

export function PaymentModal({
  open,
  onClose,
  base,
  invoice,
  onPaid,
  onReceipt,
}: {
  open: boolean
  onClose: () => void
  base: string
  invoice: Invoice | InvoiceMini | null
  onPaid?: (invoice: Invoice) => void
  onReceipt?: (receipt: Receipt) => void
}) {
  const { toast } = useToast()
  const balance = invoice?.balance_minor ?? 0
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState('cash')
  const [reference, setReference] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [idempotencyKey, setIdempotencyKey] = useState('')

  useEffect(() => {
    if (open) {
      setAmount(balance > 0 ? (balance / 100).toFixed(2) : '')
      setMethod('cash')
      setReference('')
      setError(null)
      setIdempotencyKey(
        typeof crypto !== 'undefined' && 'randomUUID' in crypto
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      )
    }
  }, [open, invoice?.id, balance])

  const mutation = useMutation({
    mutationFn: async () => {
      const updated = await api.post<PaymentRecorded>(
        `${base}/invoices/${invoice?.id}/payments`,
        {
          amount_minor: Math.round(Number(amount || 0) * 100),
          method,
          reference: reference.trim() || null,
        },
        { headers: { 'Idempotency-Key': idempotencyKey } },
      )
      const payment = updated.payment ?? null
      const paymentId = payment?.id ?? updated.payment_id ?? updated.payments.at(-1)?.id
      let receipt: Receipt | null = null
      if (paymentId) {
        try {
          receipt = await api.get<Receipt>(`${base}/payments/${paymentId}/receipt`)
        } catch {
          receipt = null
        }
      }
      return { updated, payment, receipt }
    },
    onSuccess: ({ updated, payment, receipt }) => {
      toast({
        title: 'Payment recorded',
        description: `Receipt ${payment?.receipt_number ?? updated.payments.at(-1)?.receipt_number ?? 'issued'}. Invoice ${updated.status.replace('_', ' ')}.`,
        tone: 'success',
      })
      setError(null)
      onPaid?.(updated)
      if (receipt) onReceipt?.(receipt)
      onClose()
    },
    onError: (err) => setError(errorMessage(err)),
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    if (mutation.isPending) return
    setError(null)
    const value = Number(amount)
    const amountMinor = Math.round(value * 100)
    if (!amountMinor || amountMinor <= 0) return setError('Enter a payment amount greater than zero.')
    if (amountMinor > balance)
      return setError(`The maximum outstanding balance is ${money(balance, invoice?.currency ?? 'INR')}.`)
    mutation.mutate()
  }

  if (!invoice) return null

  const canCollect = balance > 0

  return (
    <Modal
      open={open}
      onClose={mutation.isPending ? () => {} : onClose}
      title="Record payment"
      description={`${invoice.invoice_number} · balance ${money(invoice.balance_minor, invoice.currency)}`}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </button>
          <button type="submit" form="payment-form" className="btn-primary" disabled={mutation.isPending || !canCollect}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            {mutation.isPending ? 'Recording…' : 'Record payment'}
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
              className="input pr-24"
              placeholder={(balance / 100).toFixed(2)}
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              disabled={mutation.isPending || !canCollect}
              autoFocus
            />
            <button
              type="button"
              className="absolute inset-y-0 right-2 my-auto h-7 rounded-md px-2 text-[11px] font-semibold text-brand-700 hover:bg-brand-50 disabled:opacity-50"
              onClick={() => setAmount((balance / 100).toFixed(2))}
              disabled={mutation.isPending || !canCollect}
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
            <select
              id="payment-method"
              className="select"
              value={method}
              onChange={(event) => setMethod(event.target.value)}
              disabled={mutation.isPending}
            >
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
              disabled={mutation.isPending}
            />
          </div>
        </div>
        {!canCollect && (
          <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            This invoice has no outstanding balance.
          </p>
        )}
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          This records a desk payment in the system. It does not charge a card or start a live gateway.
        </p>
      </form>
    </Modal>
  )
}
