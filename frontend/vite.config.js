import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/auth': { target: 'http://localhost:8001', changeOrigin: true },
      '/crawl': {
        target: 'http://localhost:8001',
        changeOrigin: true,
        bypass: (req) => {
          if (req.url === '/crawl' || req.url === '/crawl/') {
            return req.url;
          }
        },
      },
      '/documents': { target: 'http://localhost:8001', changeOrigin: true },
      '/ask': { target: 'http://localhost:8001', changeOrigin: true },
      '/search': { target: 'http://localhost:8001', changeOrigin: true },
    },
  },
})
