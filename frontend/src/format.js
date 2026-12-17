export const DAY_PARTS = [
  { value: 'morning', label: 'Matin' },
  { value: 'afternoon', label: 'Après-midi' },
]

export const LEAVE_TYPES = [
  { value: 'annual', label: 'Congé annuel' },
  { value: 'exceptional', label: 'Permission exceptionnelle' },
]

export const STATUS_CLASSES = {
  pending_head: 'text-bg-warning',
  pending_hr: 'text-bg-info',
  approved: 'text-bg-success',
  rejected: 'text-bg-danger',
  cancelled: 'text-bg-secondary',
  interrupted: 'text-bg-dark',
}

export const TRANSITION_LABELS = {
  submit: 'Soumission',
  approve_as_head: 'Validation du chef de service',
  approve_as_hr: 'Accord final RH',
  reject: 'Refus',
  cancel: 'Annulation',
  interrupt: 'Interruption',
}

export function formatDate(iso) {
  if (!iso) return ''
  const [year, month, day] = iso.slice(0, 10).split('-')
  return `${day}/${month}/${year}`
}

export function formatDateTime(iso) {
  return new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
}

export function formatDays(days) {
  return `${String(days).replace('.', ',')} j`
}

export function formatPeriod(item) {
  const start = `${formatDate(item.start_date)}${item.start_part === 'afternoon' ? ' (après-midi)' : ''}`
  const end = `${formatDate(item.end_date)}${item.end_part === 'morning' ? ' (matin)' : ''}`
  return item.start_date === item.end_date && item.start_part === item.end_part
    ? `${formatDate(item.start_date)} (${item.start_part === 'morning' ? 'matin' : 'après-midi'})`
    : `${start} → ${end}`
}

export function toIsoDate(date) {
  const pad = (value) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
