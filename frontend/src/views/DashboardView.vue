<script setup>
import { onMounted, ref, watch } from 'vue'
import { api } from '../api/client'
import RequestTable from '../components/RequestTable.vue'
import { formatDate, formatDays } from '../format'

const currentYear = new Date().getFullYear()
const year = ref(currentYear)
const balance = ref(null)
const requests = ref([])
const error = ref('')

async function loadBalance() {
  balance.value = await api.get('/balance/', { year: year.value })
}

onMounted(async () => {
  try {
    const [, list] = await Promise.all([loadBalance(), api.get('/leave-requests/')])
    requests.value = list
  } catch (exc) {
    error.value = exc.message
  }
})

watch(year, () => loadBalance().catch((exc) => (error.value = exc.message)))
</script>

<template>
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h1 class="h3 mb-0">Mes congés</h1>
    <div class="d-flex gap-2">
      <select v-model.number="year" class="form-select" aria-label="Année">
        <option v-for="y in [currentYear - 1, currentYear, currentYear + 1]" :key="y" :value="y">{{ y }}</option>
      </select>
      <RouterLink class="btn btn-primary text-nowrap" to="/requests/new">Nouvelle demande</RouterLink>
    </div>
  </div>

  <div v-if="error" class="alert alert-danger">{{ error }}</div>

  <div v-if="balance" class="row g-3 mb-4">
    <div class="col-md-3">
      <div class="card h-100">
        <div class="card-body">
          <div class="text-muted small">Jours reportés disponibles</div>
          <div class="fs-3 fw-semibold">{{ formatDays(balance.carried_over_available) }}</div>
          <div class="small" :class="balance.carried_over_expired ? 'text-danger' : 'text-muted'">
            <template v-if="balance.carried_over_expired">Report expiré le {{ formatDate(balance.carried_over_deadline) }}</template>
            <template v-else>
              sur {{ formatDays(balance.carried_over) }}, valables jusqu'au {{ formatDate(balance.carried_over_deadline) }}
            </template>
          </div>
        </div>
      </div>
    </div>
    <div class="col-md-3">
      <div class="card h-100 border-primary">
        <div class="card-body">
          <div class="text-muted small">Congé annuel disponible</div>
          <div class="fs-3 fw-semibold text-primary">{{ formatDays(balance.annual_available) }}</div>
          <div class="small text-muted">sur {{ formatDays(balance.annual) }}</div>
        </div>
      </div>
    </div>
    <div class="col-md-3">
      <div class="card h-100">
        <div class="card-body">
          <div class="text-muted small">Permission exceptionnelle</div>
          <div class="fs-3 fw-semibold">{{ formatDays(balance.exceptional_available) }}</div>
          <div class="small text-muted">sur {{ formatDays(balance.exceptional_limit) }} par an</div>
        </div>
      </div>
    </div>
    <div class="col-md-3">
      <div class="card h-100">
        <div class="card-body">
          <div class="text-muted small">En attente de validation</div>
          <div class="fs-3 fw-semibold">{{ formatDays(balance.pending) }}</div>
          <div class="small text-muted">déjà réservés sur les soldes</div>
        </div>
      </div>
    </div>
  </div>

  <h2 class="h5">Historique de mes demandes</h2>
  <RequestTable :items="requests" empty-text="Vous n'avez encore déposé aucune demande." />
</template>
