import { createRouter, createWebHistory } from 'vue-router'
import { setUnauthenticatedHandler } from './api/client'
import { useAuth } from './composables/useAuth'

const routes = [
  { path: '/login', name: 'login', component: () => import('./views/LoginView.vue'), meta: { public: true } },
  { path: '/', name: 'dashboard', component: () => import('./views/DashboardView.vue') },
  { path: '/requests/new', name: 'new-request', component: () => import('./views/NewRequestView.vue') },
  { path: '/requests/:id', name: 'request-detail', component: () => import('./views/RequestDetailView.vue'), props: true },
  { path: '/approvals', name: 'approvals', component: () => import('./views/ApprovalsView.vue'), meta: { approver: true } },
  { path: '/planning', name: 'planning', component: () => import('./views/PlanningView.vue'), meta: { approver: true } },
  { path: '/delegations', name: 'delegations', component: () => import('./views/DelegationsView.vue'), meta: { head: true } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach(async (to) => {
  const { state, isApprover, load } = useAuth()
  if (!state.loaded) await load()
  if (to.meta.public) return state.user && to.name === 'login' ? { name: 'dashboard' } : true
  if (!state.user) return { name: 'login', query: { next: to.fullPath } }
  // Simple confort d'affichage : le backend refuse de toute façon les actions non autorisées.
  if (to.meta.approver && !isApprover.value) return { name: 'dashboard' }
  if (to.meta.head && !state.user.is_department_head) return { name: 'dashboard' }
  return true
})

setUnauthenticatedHandler(() => {
  const { state } = useAuth()
  state.user = null
  router.push({ name: 'login' })
})

export default router
