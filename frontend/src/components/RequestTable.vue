<script setup>
import StatusBadge from './StatusBadge.vue'
import { formatDays, formatPeriod } from '../format'

defineProps({
  items: { type: Array, required: true },
  showRequester: { type: Boolean, default: false },
  emptyText: { type: String, default: 'Aucune demande.' },
})
</script>

<template>
  <div class="table-responsive">
    <table class="table table-hover align-middle bg-white mb-0">
      <thead>
        <tr>
          <th v-if="showRequester">Agent</th>
          <th>Type</th>
          <th>Période</th>
          <th class="text-end">Jours</th>
          <th>Statut</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="!items.length">
          <td :colspan="showRequester ? 6 : 5" class="text-center text-muted py-4">{{ emptyText }}</td>
        </tr>
        <tr v-for="item in items" :key="item.id">
          <td v-if="showRequester">
            {{ item.requester.full_name }}
            <div class="small text-muted">{{ item.requester.department }}</div>
          </td>
          <td>{{ item.leave_type_display }}</td>
          <td>{{ formatPeriod(item) }}</td>
          <td class="text-end">{{ formatDays(item.days) }}</td>
          <td><StatusBadge :status="item.status" :label="item.status_display" /></td>
          <td class="text-end">
            <RouterLink class="btn btn-sm btn-outline-primary" :to="`/requests/${item.id}`">
              {{ item.actions.some((a) => a !== 'cancel') ? 'Examiner' : 'Détail' }}
            </RouterLink>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
