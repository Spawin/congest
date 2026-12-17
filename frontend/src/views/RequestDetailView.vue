<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../api/client'
import StatusBadge from '../components/StatusBadge.vue'
import { DAY_PARTS, TRANSITION_LABELS, formatDate, formatDateTime, formatDays, formatPeriod } from '../format'

const props = defineProps({ id: { type: String, required: true } })

const item = ref(null)
const error = ref('')
const feedback = ref('')
const busy = ref(false)
const form = reactive({ comment: '', reason: '', end_date: '', end_part: 'afternoon' })

const can = computed(() => new Set(item.value?.actions || []))

async function load() {
  item.value = await api.get(`/leave-requests/${props.id}/`)
}

onMounted(() => load().catch((exc) => (error.value = exc.message)))

async function run(action, body, message) {
  error.value = ''
  feedback.value = ''
  busy.value = true
  try {
    item.value = await api.post(`/leave-requests/${props.id}/${action}/`, body)
    feedback.value = message
    form.comment = ''
    form.reason = ''
  } catch (exc) {
    error.value = exc.message
  } finally {
    busy.value = false
  }
}

const approve = () => run('approve', { comment: form.comment }, 'Demande validée.')
const reject = () => run('reject', { reason: form.reason }, 'Demande refusée.')
const cancel = () => {
  if (window.confirm('Annuler cette demande ? Les jours seront restitués.')) {
    run('cancel', { reason: form.reason }, 'Demande annulée.')
  }
}
const interrupt = () =>
  run('interrupt', { end_date: form.end_date, end_part: form.end_part, reason: form.reason }, 'Congé interrompu.')
</script>

<template>
  <RouterLink to="/" class="small">← Retour</RouterLink>
  <div v-if="error" class="alert alert-danger mt-3">{{ error }}</div>
  <div v-if="feedback" class="alert alert-success mt-3">{{ feedback }}</div>

  <div v-if="item" class="row g-4 mt-1">
    <div class="col-lg-7">
      <div class="card mb-4">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-start mb-3">
            <div>
              <h1 class="h4 mb-1">{{ item.leave_type_display }}</h1>
              <div class="text-muted">{{ item.requester.full_name }} · {{ item.requester.department }}</div>
            </div>
            <StatusBadge :status="item.status" :label="item.status_display" />
          </div>
          <dl class="row mb-0">
            <dt class="col-sm-4">Période</dt>
            <dd class="col-sm-8">{{ formatPeriod(item) }}</dd>
            <dt class="col-sm-4">Jours décomptés</dt>
            <dd class="col-sm-8">{{ formatDays(item.days) }}</dd>
            <template v-if="item.planned_end_date">
              <dt class="col-sm-4">Fin prévue</dt>
              <dd class="col-sm-8">
                {{ formatDate(item.planned_end_date) }} ({{ formatDays(item.planned_half_days / 2) }} prévus)
              </dd>
            </template>
            <template v-if="item.comment">
              <dt class="col-sm-4">Commentaire</dt>
              <dd class="col-sm-8">{{ item.comment }}</dd>
            </template>
          </dl>
        </div>
      </div>

      <div v-if="can.size" class="card border-primary">
        <div class="card-header bg-primary text-white">Actions</div>
        <div class="card-body">
          <template v-if="can.has('approve')">
            <label class="form-label" for="comment">Commentaire de validation (facultatif)</label>
            <textarea id="comment" v-model="form.comment" class="form-control mb-3" rows="2"></textarea>
          </template>

          <template v-if="can.has('interrupt')">
            <label class="form-label">Dernier jour réellement pris</label>
            <div class="input-group mb-3">
              <input v-model="form.end_date" type="date" class="form-control" :min="item.start_date" :max="item.end_date" />
              <select v-model="form.end_part" class="form-select">
                <option v-for="part in DAY_PARTS" :key="part.value" :value="part.value">
                  jusqu'{{ part.value === 'morning' ? 'au matin' : 'au soir' }}
                </option>
              </select>
            </div>
          </template>

          <label class="form-label" for="reason">
            Motif {{ can.has('reject') || can.has('interrupt') ? '(obligatoire pour un refus ou une interruption)' : '(facultatif)' }}
          </label>
          <textarea id="reason" v-model="form.reason" class="form-control mb-3" rows="2"></textarea>

          <div class="d-flex flex-wrap gap-2">
            <button v-if="can.has('approve')" class="btn btn-success" :disabled="busy" @click="approve">Valider</button>
            <button v-if="can.has('reject')" class="btn btn-danger" :disabled="busy || !form.reason.trim()" @click="reject">
              Refuser
            </button>
            <button v-if="can.has('cancel')" class="btn btn-outline-secondary" :disabled="busy" @click="cancel">
              Annuler ma demande
            </button>
            <button
              v-if="can.has('interrupt')"
              class="btn btn-warning"
              :disabled="busy || !form.end_date || !form.reason.trim()"
              @click="interrupt"
            >
              Interrompre le congé
            </button>
          </div>
        </div>
      </div>
    </div>

    <div class="col-lg-5">
      <div class="card">
        <div class="card-header">Historique</div>
        <ul class="list-unstyled mb-0">
          <li v-for="entry in item.history" :key="entry.id" class="history-item p-3">
            <div class="d-flex justify-content-between">
              <strong>{{ TRANSITION_LABELS[entry.transition] || entry.transition }}</strong>
              <span class="small text-muted">{{ formatDateTime(entry.timestamp) }}</span>
            </div>
            <div class="small">par {{ entry.by || 'système' }} → {{ entry.state_display }}</div>
            <div v-if="entry.description" class="small fst-italic mt-1">« {{ entry.description }} »</div>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
