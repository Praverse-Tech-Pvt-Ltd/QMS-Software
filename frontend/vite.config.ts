import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react({
      babel: {
        plugins: [['babel-plugin-react-compiler']],
      },
    }),
  ],
  server: {
    // Optional: set VITE_API_BASE_URL=/api (e.g. in .env.development.local) to call the
    // API same-origin through this proxy. Lets the dev server run on any port without
    // adding it to the backend's CORS allow-list.
    proxy: { '/api': { target: 'http://localhost:8000', changeOrigin: false } },
  },
})
