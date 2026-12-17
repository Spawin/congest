<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api/client'
import { formatDate, toIsoDate } from '../format'

const departments = ref([])
const departmentId = ref(null)
const month = ref(new Date(new Date().getFullYear(), new Date().getMonth(), 1))
const planning = ref(null)
const error = ref('')

const monthLabel = computed(() => month.value.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' }))
// Même règle que le backend : au plus la moitié de l'effectif absente, au moins une absence tolérée.
const absenceLimit = computed(() => Math.max(1, Math.floor((planning.value?.members.length || 0) / 2)))

function partsCovered(absence, day) {
  if (day < absence.start_date || day > absence.end_date) return null
  const morning = !(day === absence.start_date && absence.start_part === 'afternoon')
  const afternoon = !(day === absence.end_date && absence.end_part === 'morning')
  return { morning, afternoon }
}

function cell(member, day) {
  for (const absence of member.absences) {
    const parts = partsCovered(absence, day)
    if (parts) {
      const label = parts.morning && parts.afternoon ? '' : parts.morning ? 'M' : 'AM'
      return { status: absence.status, label, title: `${absence.status_display} (${formatDate(absence.start_date)} → ${formatDate(absence.end_date)})` }
    }
  }
  return null
}

function absentCount(day) {
  return planning.value.members.filter((member) => {
    const c = cell(member, day)
    return c && c.status !== 'pending_head'
  }).length
}

async function loadPlanning() {
  if (!departmentId.value) return
  error.value = ''
  const start = month.value
  const end = new Date(start.getFullYear(), start.getMonth() + 1, 0)
  try {
    planning.value = await api.get(`/departments/${departmentId.value}/planning/`, {
      start: toIsoDate(start),
      end: toIsoDate(end),
    })
  } catch (exc) {
    error.value = exc.message
  }
}

function shiftMonth(delta) {
  month.value = new Date(month.value.getFullYear(), month.value.getMonth() + delta, 1)
}

onMounted(async () => {
  try {
    departments.value = await api.get('/departments/')
    departmentId.value = departments.value[0]?.id ?? null
  } catch (exc) {
    error.value = exc.message
  }
})

watch([departmentId, month], loadPlanning)
</script>

<template>
  <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
    <h1 class="h3 mb-0">Planning des absences</h1>
    <div class="d-flex gap-2 align-items-center">
      <select v-model.number="departmentId" class="form-select" aria-label="Service">
        <option v-for="dept in departments" :key="dept.id" :value="dept.id">{{ dept.name }}</option>
      </select>
      <button class="btn btn-outline-secondary" aria-label="Mois précédent" @click="shiftMonth(-1)">‹</button>
      <span class="text-nowrap text-capitalize fw-semibold">{{ monthLabel }}</span>
      <button class="btn btn-outline-secondary" aria-label="Mois suivant" @click="shiftMonth(1)">›</button>
    </div>
  </div>

  <div v-if="error" class="alert alert-danger">{{ error }}</div>

  <div class="mb-3 small d-flex flex-wrap gap-3">
    <span><span class="badge cell-approved">&nbsp;</span> Validé</span>
    <span><span class="badge cell-pending_hr">&nbsp;</span> Validé par le chef, en attente RH</span>
    <span><span class="badge cell-pending_head border">&nbsp;</span> En attente du chef (non compté)</span>
    <span>M = matin seulement · AM = après-midi seulement</span>
  </div>

  <div v-if="planning" class="table-responsive">
    <table class="table table-bordered bg-white planning-table">
      <thead>
        <tr>
          <th class="member">Agent</th>
          <th v-for="day in planning.working_days" :key="day">{{ day.slice(8) }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="member in planning.members" :key="member.id">
          <td class="member">{{ member.full_name }}</td>
          <td
            v-for="day in planning.working_days"
            :key="day"
            :class="cell(member, day) ? `cell-${cell(member, day).status === 'interrupted' ? 'approved' : cell(member, day).status}` : ''"
            :title="cell(member, day)?.title"
          >
            {{ cell(member, day)?.label }}
          </td>
        </tr>
      </tbody>
      <tfoot>
        <tr>
          <th class="member">Absents (max {{ absenceLimit }})</th>
          <td
            v-for="day in planning.working_days"
            :key="day"
            :class="{ 'cell-over-limit': absentCount(day) > absenceLimit }"
          >
            {{ absentCount(day) || '' }}
          </td>
        </tr>
      </tfoot>
    </table>
  </div>
</template>
