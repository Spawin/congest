import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backend = process.env.BACKEND_URL || 'http://localhost:8000'

// https://vite.dev/config/
// export default defineConfig({
//   devtools: {
//     // Remove this `apply` property to enable devtools for build as well
//     apply: 'serve',
//   },
//   plugins: [vue()],
// })

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: { '/api': backend, '/admin': backend, '/static': backend },
  },
})
