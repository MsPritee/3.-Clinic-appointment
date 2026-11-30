import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Banknote, FileText, Loader2, Printer, ReceiptText, RotateCcw, Search, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Badge, Drawer, EmptyState, ErrorState, Field, Modal, Pagination, SkeletonRows, StatusBadge } from '@/components/ui'
import { PaymentModal } from '@/components/PaymentModal'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { addDaysIso, formatDateTime, money, todayInZone } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type { Invoice, Payment, PaymentList } from '@/lib/types'

export default function BillingPage() {
  const { activeClinic } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const today = todayInZone(timezone)
  const [dateFrom, setDateFrom] = useState(addDaysIso(today, -29))
  const [dateTo, setDateTo] = useState(today)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [invoiceId, setInvoiceId] = useState<string | null>(null)

  const paymentsQuery = useQuery({
    queryKey: ['payments', base, dateFrom, dateTo, search, page],
    queryFn: () =>
      api.get<PaymentList>(`${base}/payments`, {
        params: {
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          search: search || undefined,
          page,
          page_size: 20,
        },
      }),
    enabled: Boolean(activeClinic),
  })

  const payments = paymentsQuery.data?.items ?? []
  const currency = paymentsQuery.data?.currency ?? activeClinic?.currency ?? 'INR'

  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Finance</p>
        <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Billing & payments</h2>
        <p className="mt-1 text-sm text-ink-500">Desk payments, receipts and refunds for your clinic.</p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="card-pad">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-ink-500">Net collected</p>
            <Wallet className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="mt-1 font-display text-2xl font-semibold text-ink-950">
            {money(paymentsQuery.data?.collected_minor ?? 0, currency)}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-400">For the selected period</p>
        </div>
        <div className="card-pad">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-ink-500">Refunded</p>
            <RotateCcw className="h-4 w-4 text-red-400" />
          </div>
          <p className="mt-1 font-display text-2xl font-semibold text-ink-950">
            {money(paymentsQuery.data?.refunded_minor ?? 0, currency)}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-400">Cash and digital refunds</p>
        </div>
        <div className="card-pad">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-ink-500">Payments</p>
            <ReceiptText className="h-4 w-4 text-brand-500" />
          </div>
          <p className="mt-1 font-display text-2xl font-semibold text-ink-950">{paymentsQuery.data?.total ?? 0}</p>
          <p className="mt-0.5 text-[11px] text-ink-400">Receipts in this view</p>
        </div>
      </div>

      <div className="card">
        <div className="flex flex-wrap items-end gap-2 border-b border-ink-100 p-4">
          <Field label="From" className="w-auto">
            <input
              type="date"
              className="input w-auto"
              value={dateFrom}
              max={dateTo}
              onChange={(event) => {
                setDateFrom(event.target.value)
                setPage(1)
              }}
            />
          </Field>
          <Field label="To" className="w-auto">
            <input
              type="date"
              className="input w-auto"
              value={dateTo}
              min={dateFrom}
              onChange={(event) => {
                setDateTo(event.target.value)
                setPage(1)
              }}
            />
          </Field>
          <Field label="Search" className="min-w-[220px] flex-1">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-ink-400" />
              <input
                className="input pl-8"
                placeholder="Patient, receipt or reference"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(1)
                }}
              />
            </div>
          </Field>
        </div>

        {paymentsQuery.isLoading && <SkeletonRows rows={6} cols={6} />}
        {paymentsQuery.error && <ErrorState message="Could not load payments." onRetry={() => paymentsQuery.refetch()} />}
        {!paymentsQuery.isLoading && !paymentsQuery.error && payments.length === 0 && (
          <EmptyState
            icon={<Banknote className="h-5 w-5" />}
            title="No payments in this period"
            description="Record a payment from an appointment or invoice to see it here."
          />
        )}

        {payments.length > 0 && (
          <>
            <div className="table-wrap border-0">
              <table className="min-w-full">
                <thead className="bg-ink-50/60">
                  <tr>
                    <th className="th">Receipt</th>
                    <th className="th">Patient</th>
                    <th className="th">Amount</th>
                    <th className="th">Method</th>
                    <th className="th">Status</th>
                    <th className="th">Paid at</th>
                    <th className="th">Recorded by</th>
                    <th className="th" />
                  </tr>
                </thead>
                <tbody>
                  {payments.map((payment) => (
                    <tr key={payment.id} className="transition hover:bg-brand-50/30">
                      <td className="td">
                        <p className="font-mono text-xs font-semibold text-ink-800">{payment.receipt_number}</p>
                        {payment.invoice_number && <p className="text-[11px] text-ink-400">{payment.invoice_number}</p>}
                      </td>
                      <td className="td">{payment.patient_name ?? '—'}</td>
                      <td className="td font-semibold text-ink-900">{money(payment.amount_minor, payment.currency)}</td>
                      <td className="td uppercase">{payment.method}</td>
                      <td className="td">
                        <StatusBadge status={payment.status} />
                      </td>
                      <td className="td text-xs text-ink-500">{formatDateTime(payment.paid_at, timezone)}</td>
                      <td className="td text-xs text-ink-500">{payment.recorded_by_name ?? 'System'}</td>
                      <td className="td text-right">
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          disabled={!payment.invoice_id}
                          onClick={() => payment.invoice_id && setInvoiceId(payment.invoice_id)}
                        >
                          Invoice
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={20} total={paymentsQuery.data?.total ?? 0} onPage={setPage} />
          </>
        )}
      </div>

      <InvoiceDrawer base={base} invoiceId={invoiceId} onClose={() => setInvoiceId(null)} timezone={timezone} currency={currency} />
    </div>
  )
}

function InvoiceDrawer({
  base,
  invoiceId,
  onClose,
  timezone,
  currency,
}: {
  base: string
  invoiceId: string | null
  onClose: () => void
  timezone: string
  currency: string
}) {
  const queryClient = useQueryClient()
  const [payOpen, setPayOpen] = useState(false)
  const [refundPayment, setRefundPayment] = useState<Payment | null>(null)

  const invoiceQuery = useQuery({
    queryKey: ['invoice', base, invoiceId],
    queryFn: () => api.get<Invoice>(`${base}/invoices/${invoiceId}`),
    enabled: Boolean(invoiceId),
  })

  const invoice = invoiceQuery.data

  const onUpdated = (updated: Invoice) => {
    queryClient.setQueryData(['invoice', base, invoiceId], updated)
    queryClient.invalidateQueries({ queryKey: ['payments'] })
  }

  return (
    <>
      <Drawer
        open={Boolean(invoiceId)}
        onClose={onClose}
        title={invoice ? `Invoice ${invoice.invoice_number}` : 'Invoice'}
        footer={
          invoice && (
            <div className="flex flex-wrap justify-between gap-2 no-print">
              <button type="button" className="btn-secondary btn-sm" onClick={() => window.print()}>
                <Printer className="h-3.5 w-3.5" /> Print
              </button>
              <div className="flex gap-2">
                {invoice.balance_minor > 0 && invoice.status !== 'void' && (
                  <button type="button" className="btn-primary btn-sm" onClick={() => setPayOpen(true)}>
                    <Banknote className="h-3.5 w-3.5" /> Record payment
                  </button>
                )}
              </div>
            </div>
          )
        }
      >
        {invoiceQuery.isLoading && <div className="skeleton h-64 w-full" />}
        {invoiceQuery.error && <ErrorState message="Could not load this invoice." onRetry={() => invoiceQuery.refetch()} />}
        {invoice && (
          <div id="invoice-print" className="print-area space-y-5">
            <div className="flex items-start justify-between">
              <div>
                <p className="font-display text-xl font-semibold text-ink-950">{invoice.invoice_number}</p>
                <p className="text-xs text-ink-500">Issued {formatDateTime(invoice.issued_at, timezone)}</p>
              </div>
              <StatusBadge status={invoice.status} />
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-xl border border-ink-200 bg-ink-50/60 p-4 text-center">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-ink-400">Total</p>
                <p className="mt-0.5 text-sm font-semibold text-ink-900">{money(invoice.total_minor, invoice.currency)}</p>
              </div>
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-ink-400">Paid</p>
                <p className="mt-0.5 text-sm font-semibold text-emerald-700">{money(invoice.paid_minor, invoice.currency)}</p>
              </div>
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-ink-400">Balance</p>
                <p className="mt-0.5 text-sm font-semibold text-red-600">{money(invoice.balance_minor, invoice.currency)}</p>
              </div>
            </div>

            <section>
              <h3 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-ink-400">
                <FileText className="h-3 w-3" /> Items
              </h3>
              <div className="divide-y divide-ink-100 rounded-lg border border-ink-200">
                {invoice.items.map((item) => (
                  <div key={item.id} className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm">
                    <div>
                      <p className="font-medium text-ink-800">{item.description}</p>
                      <p className="text-[11px] text-ink-400">
                        {item.quantity} × {money(item.unit_price_minor, invoice.currency)}
                      </p>
                    </div>
                    <p className="font-semibold text-ink-900">{money(item.line_total_minor, invoice.currency)}</p>
                  </div>
                ))}
              </div>
            </section>

            <section>
              <h3 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-ink-400">
                <ReceiptText className="h-3 w-3" /> Payments
              </h3>
              {invoice.payments.length === 0 && (
                <p className="rounded-lg bg-ink-50 px-3 py-4 text-center text-xs text-ink-400">No payments recorded yet.</p>
              )}
              <div className="space-y-2">
                {invoice.payments.map((payment) => {
                  const refundable = payment.amount_minor - payment.refunded_minor
                  return (
                    <div key={payment.id} className="flex items-center justify-between gap-3 rounded-lg border border-ink-200 px-3 py-2.5">
                      <div>
                        <p className="text-sm font-medium text-ink-800">
                          {money(payment.amount_minor, invoice.currency)}{' '}
                          <span className="text-[11px] font-normal uppercase text-ink-400">{payment.method}</span>
                        </p>
                        <p className="text-[11px] text-ink-400">
                          {payment.receipt_number} · {formatDateTime(payment.paid_at, timezone)}
                        </p>
                        {payment.refunded_minor > 0 && (
                          <Badge tone="red" className="mt-1">
                            {money(payment.refunded_minor, invoice.currency)} refunded
                          </Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 no-print">
                        <StatusBadge status={payment.status} />
                        {refundable > 0 && invoice.status !== 'void' && (
                          <button
                            type="button"
                            className="btn-ghost btn-sm px-2 text-red-500"
                            title="Refund payment"
                            onClick={() => setRefundPayment(payment)}
                          >
                            <RotateCcw className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>

            <p className="text-center text-[10px] text-ink-400">
              {currency} · Generated by ClinicFlow. This is a payment record, not a tax invoice.
            </p>
          </div>
        )}
      </Drawer>

      <PaymentModal open={payOpen} onClose={() => setPayOpen(false)} base={base} invoice={invoice ?? null} onPaid={onUpdated} />

      <RefundModal
        base={base}
        payment={refundPayment}
        currency={currency}
        onClose={() => setRefundPayment(null)}
        onRefunded={(updated) => {
          onUpdated(updated)
          setRefundPayment(null)
        }}
      />
    </>
  )
}

function RefundModal({
  base,
  payment,
  currency,
  onClose,
  onRefunded,
}: {
  base: string
  payment: Payment | null
  currency: string
  onClose: () => void
  onRefunded: (invoice: Invoice) => void
}) {
  const { toast } = useToast()
  const [amount, setAmount] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const refundable = payment ? payment.amount_minor - payment.refunded_minor : 0

  const mutation = useMutation({
    mutationFn: () =>
      api.post<Invoice>(`${base}/payments/${payment?.id}/refunds`, {
        amount_minor: Math.round(Number(amount || 0) * 100),
        reason: reason.trim() || null,
      }),
    onSuccess: (invoice) => {
      toast({ title: 'Refund recorded', description: `${money(invoice.refunded_minor, invoice.currency)} refunded in total.`, tone: 'success' })
      setAmount('')
      setReason('')
      onRefunded(invoice)
    },
    onError: (err) => setError(errorMessage(err)),
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    const value = Math.round(Number(amount || 0) * 100)
    if (value <= 0) return setError('Enter a refund amount greater than zero.')
    if (value > refundable) return setError(`You can refund up to ${money(refundable, currency)}.`)
    mutation.mutate()
  }

  return (
    <Modal
      open={Boolean(payment)}
      onClose={onClose}
      title="Refund payment"
      description={payment ? `${payment.receipt_number} · refundable ${money(refundable, currency)}` : undefined}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="refund-form" className="btn-danger" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Refund
          </button>
        </>
      }
    >
      <form id="refund-form" onSubmit={submit} className="space-y-3">
        <Field label={`Amount (${currency})`}>
          <input
            type="number"
            min="0.01"
            step="0.01"
            className="input"
            placeholder={(refundable / 100).toFixed(2)}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            autoFocus
          />
        </Field>
        <Field label="Reason">
          <textarea
            className="input min-h-[70px]"
            placeholder="Optional note for the audit trail"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </Field>
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          Refunds are recorded against the original payment and cannot be undone.
        </p>
      </form>
    </Modal>
  )
}
