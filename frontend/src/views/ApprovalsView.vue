<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api/client'
import RequestTable from '../components/RequestTable.vue'
import { useAuth } from '../composables/useAuth'

const { state } = useAuth()
const pending = ref([])
const ongoing = ref([])
const error = ref('')

onMounted(async () => {
  try {
    pending.value = await api.get('/leave-requests/approvals/')
    if (state.user.is_hr) ongoing.value = await api.get('/leave-requests/ongoing/')
  } catch (exc) {
    error.value = exc.message
  }
})
</script>

<template>
  <h1 class="h3 mb-3">Demandes à valider</h1>
  <div v-if="error" class="alert alert-danger">{{ error }}</div>
  <RequestTable :items="pending" show-requester empty-text="Aucune demande en attente de votre décision." />

  <template v-if="state.user.is_hr">
    <h2 class="h5 mt-5">Congés en cours</h2>
    <p class="text-muted small">En cas de retour anticipé, ouvrez le congé pour l'interrompre.</p>
    <RequestTable :items="ongoing" show-requester empty-text="Aucun congé en cours." />
  </template>
</template>
