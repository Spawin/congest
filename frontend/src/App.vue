<script setup>
import { useRouter } from 'vue-router'
import { useAuth } from './composables/useAuth'

const router = useRouter()
const { state, isApprover, logout } = useAuth()

async function signOut() {
  await logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <nav v-if="state.user" class="navbar navbar-expand navbar-dark bg-primary mb-4">
    <div class="container">
      <RouterLink class="navbar-brand" to="/">Congés</RouterLink>
      <ul class="navbar-nav me-auto">
        <li class="nav-item"><RouterLink class="nav-link" to="/">Mes congés</RouterLink></li>
        <li class="nav-item"><RouterLink class="nav-link" to="/requests/new">Nouvelle demande</RouterLink></li>
        <li v-if="isApprover" class="nav-item"><RouterLink class="nav-link" to="/approvals">À valider</RouterLink></li>
        <li v-if="isApprover" class="nav-item"><RouterLink class="nav-link" to="/planning">Planning</RouterLink></li>
        <li v-if="state.user.is_department_head" class="nav-item">
          <RouterLink class="nav-link" to="/delegations">Intérim</RouterLink>
        </li>
      </ul>
      <span class="navbar-text text-white me-3">
        {{ state.user.full_name }}
        <span v-if="state.user.is_hr" class="badge text-bg-light ms-1">RH</span>
        <span v-if="state.user.is_department_head" class="badge text-bg-light ms-1">Chef de service</span>
      </span>
      <button class="btn btn-outline-light btn-sm" @click="signOut">Déconnexion</button>
    </div>
  </nav>
  <main class="container pb-5">
    <RouterView />
  </main>
</template>
