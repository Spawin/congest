import { computed, reactive } from 'vue'
import { api } from '../api/client'

const state = reactive({ user: null, loaded: false })

const isApprover = computed(() => !!state.user && (state.user.is_hr || state.user.managed_department_ids.length > 0))

async function load() {
  const data = await api.get('/auth/me/')
  state.user = data.authenticated ? data.user : null
  state.loaded = true
}

async function login(username, password) {
  const data = await api.post('/auth/login/', { username, password })
  state.user = data.user
}

async function logout() {
  await api.post('/auth/logout/')
  state.user = null
  await api.get('/auth/me/') // nouveau cookie CSRF pour la prochaine connexion
}

export function useAuth() {
  return { state, isApprover, load, login, logout }
}
