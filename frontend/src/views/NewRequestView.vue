<script setup>
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { DAY_PARTS, LEAVE_TYPES, formatDays } from '../format'

const router = useRouter()
const form = reactive({
  leave_type: 'annual',
  start_date: '',
  start_part: 'morning',
  end_date: '',
  end_part: 'afternoon',
  comment: '',
})
const preview = ref(null)
const previewError = ref('')
const error = ref('')
const saving = ref(false)

let previewTimer
watch(
  () => [form.start_date, form.start_part, form.end_date, form.end_part],
  () => {
    clearTimeout(previewTimer)
    preview.value = null
    previewError.value = ''
    if (!form.start_date || !form.end_date) return
    previewTimer = setTimeout(async () => {
      try {
        const { start_date, start_part, end_date, end_part } = form
        preview.value = await api.get('/leave-requests/preview/', { start_date, start_part, end_date, end_part })
      } catch (exc) {
        previewError.value = exc.message
      }
    }, 250)
  },
)

watch(
  () => form.start_date,
  (value) => {
    if (value && (!form.end_date || form.end_date < value)) form.end_date = value
  },
)

async function submit() {
  error.value = ''
  saving.value = true
  try {
    const created = await api.post('/leave-requests/', form)
    router.push(`/requests/${created.id}`)
  } catch (exc) {
    error.value = exc.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <h1 class="h3 mb-3">Nouvelle demande</h1>
  <div class="card">
    <div class="card-body">
      <form @submit.prevent="submit">
        <div class="mb-3">
          <label class="form-label">Type</label>
          <div>
            <div v-for="type in LEAVE_TYPES" :key="type.value" class="form-check form-check-inline">
              <input
                :id="type.value"
                v-model="form.leave_type"
                class="form-check-input"
                type="radio"
                :value="type.value"
              />
              <label class="form-check-label" :for="type.value">{{ type.label }}</label>
            </div>
          </div>
          <div class="form-text">
            <template v-if="form.leave_type === 'annual'">
              À déposer au moins 5 jours ouvrés avant le début. Les jours reportés sont utilisés en premier jusqu'au 31 mars.
            </template>
            <template v-else>
              Événements familiaux. Non déduite du congé annuel, limitée à 10 jours par an, peut être demandée le jour même.
            </template>
          </div>
        </div>

        <div class="row g-3 mb-3">
          <div class="col-md-6">
            <label class="form-label" for="start_date">Premier jour d'absence</label>
            <div class="input-group">
              <input id="start_date" v-model="form.start_date" type="date" class="form-control" required />
              <select v-model="form.start_part" class="form-select" aria-label="Début">
                <option v-for="part in DAY_PARTS" :key="part.value" :value="part.value">
                  dès le {{ part.label.toLowerCase() }}
                </option>
              </select>
            </div>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="end_date">Dernier jour d'absence</label>
            <div class="input-group">
              <input id="end_date" v-model="form.end_date" type="date" class="form-control" :min="form.start_date" required />
              <select v-model="form.end_part" class="form-select" aria-label="Fin">
                <option value="morning">jusqu'au matin inclus</option>
                <option value="afternoon">jusqu'au soir</option>
              </select>
            </div>
          </div>
        </div>

        <div class="mb-3">
          <span v-if="preview" class="badge text-bg-primary fs-6">
            {{ formatDays(preview.days) }} ouvrés décomptés
          </span>
          <span v-else-if="previewError" class="text-danger small">{{ previewError }}</span>
        </div>

        <div class="mb-3">
          <label class="form-label" for="comment">Commentaire (facultatif)</label>
          <textarea id="comment" v-model="form.comment" class="form-control" rows="2" maxlength="1000"></textarea>
        </div>

        <div v-if="error" class="alert alert-danger">{{ error }}</div>
        <div class="d-flex gap-2">
          <button class="btn btn-primary" :disabled="saving">Soumettre la demande</button>
          <RouterLink class="btn btn-outline-secondary" to="/">Annuler</RouterLink>
        </div>
      </form>
    </div>
  </div>
</template>
