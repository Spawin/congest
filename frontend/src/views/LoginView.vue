<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth'

const route = useRoute()
const router = useRouter()
const { login } = useAuth()

const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await login(username.value, password.value)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/'
    router.push(next)
  } catch (exc) {
    error.value = exc.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="row justify-content-center mt-5">
    <div class="col-md-5 col-lg-4">
      <div class="card shadow-sm">
        <div class="card-body p-4">
          <h1 class="h4 mb-4 text-center">Gestion des congés</h1>
          <form @submit.prevent="submit">
            <div class="mb-3">
              <label class="form-label" for="username">Identifiant</label>
              <input id="username" v-model="username" class="form-control" autocomplete="username" required />
            </div>
            <div class="mb-3">
              <label class="form-label" for="password">Mot de passe</label>
              <input
                id="password"
                v-model="password"
                type="password"
                class="form-control"
                autocomplete="current-password"
                required
              />
            </div>
            <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
            <button class="btn btn-primary w-100" :disabled="loading">Se connecter</button>
          </form>
        </div>
      </div>
      <p class="text-muted small text-center mt-3">Les comptes de test sont listés dans le README.</p>
    </div>
  </div>
</template>
