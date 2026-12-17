<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api/client'
import { useAuth } from '../composables/useAuth'
import { formatDate } from '../format'

const { state } = useAuth()
const delegations = ref([])
const members = ref([])
const form = reactive({ delegate_id: '', start_date: '', end_date: '' })
const error = ref('')
const saving = ref(false)

async function load() {
  const departmentId = state.user.department.id
  const [list, people] = await Promise.all([
    api.get('/delegations/'),
    api.get(`/departments/${departmentId}/members/`),
  ])
  delegations.value = list
  members.value = people.filter((person) => person.id !== state.user.id)
}

onMounted(() => load().catch((exc) => (error.value = exc.message)))

async function create() {
  error.value = ''
  saving.value = true
  try {
    await api.post('/delegations/', form)
    Object.assign(form, { delegate_id: '', start_date: '', end_date: '' })
    await load()
  } catch (exc) {
    error.value = exc.message
  } finally {
    saving.value = false
  }
}

async function end(delegation) {
  if (!window.confirm(`Mettre fin à l'intérim de ${delegation.delegate.full_name} ?`)) return
  try {
    await api.delete(`/delegations/${delegation.id}/`)
    await load()
  } catch (exc) {
    error.value = exc.message
  }
}
</script>

<template>
  <h1 class="h3 mb-3">Intérim pendant mon absence</h1>
  <p class="text-muted">
    L'intérimaire valide les demandes du service à votre place sur la période choisie. Vous gardez vos droits de
    validation, et personne ne valide jamais sa propre demande.
  </p>
  <div v-if="error" class="alert alert-danger">{{ error }}</div>

  <div class="card mb-4">
    <div class="card-body">
      <form class="row g-3 align-items-end" @submit.prevent="create">
        <div class="col-md-4">
          <label class="form-label" for="delegate">Intérimaire</label>
          <select id="delegate" v-model.number="form.delegate_id" class="form-select" required>
            <option value="" disabled>Choisir un agent du service</option>
            <option v-for="person in members" :key="person.id" :value="person.id">{{ person.full_name }}</option>
          </select>
        </div>
        <div class="col-md-3">
          <label class="form-label" for="start">Du</label>
          <input id="start" v-model="form.start_date" type="date" class="form-control" required />
        </div>
        <div class="col-md-3">
          <label class="form-label" for="end">Au</label>
          <input id="end" v-model="form.end_date" type="date" class="form-control" :min="form.start_date" required />
        </div>
        <div class="col-md-2">
          <button class="btn btn-primary w-100" :disabled="saving">Désigner</button>
        </div>
      </form>
    </div>
  </div>

  <table class="table bg-white">
    <thead>
      <tr><th>Intérimaire</th><th>Période</th><th></th></tr>
    </thead>
    <tbody>
      <tr v-if="!delegations.length">
        <td colspan="3" class="text-center text-muted py-4">Aucun intérim.</td>
      </tr>
      <tr v-for="delegation in delegations" :key="delegation.id">
        <td>{{ delegation.delegate.full_name }}</td>
        <td>{{ formatDate(delegation.start_date) }} → {{ formatDate(delegation.end_date) }}</td>
        <td class="text-end">
          <button class="btn btn-sm btn-outline-danger" @click="end(delegation)">Terminer</button>
        </td>
      </tr>
    </tbody>
  </table>
</template>
