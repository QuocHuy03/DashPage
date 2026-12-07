import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, import.meta.dirname, "")
  // Cong backend doi duoc bang API_PROXY trong .env.local — may nao dang chiem
  // 8000 thi doi mot dong cau hinh, khong sua code.
  const apiTarget = env.API_PROXY || "http://127.0.0.1:8000"

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: { "@": path.resolve(import.meta.dirname, "./src") },
    },
    server: {
      port: 5173,
      proxy: {
        "/api": { target: apiTarget, changeOrigin: true },
      },
    },
    preview: {
      port: 4173,
      // Preview cung can proxy: smoke test chay tren ban build, khong phai dev server.
      proxy: {
        "/api": { target: apiTarget, changeOrigin: true },
      },
    },
    build: {
      target: "es2022",
      sourcemap: false,
      chunkSizeWarningLimit: 900,
      rollupOptions: {
        output: {
          // Vite 8 dung Rolldown: chia chunk bang codeSplitting, khong phai manualChunks.
          // Tach vendor ra de doi 1 man khong lam invalidate cache cua ca thu vien.
          codeSplitting: {
            groups: [
              {
                name: "vendor-react",
                test: /[\\/]node_modules[\\/](react|react-dom|react-router|scheduler)[\\/]/,
              },
              {
                name: "vendor-chart",
                test: /[\\/]node_modules[\\/](recharts|d3-|internmap|decimal\.js-light|victory-)/,
              },
              {
                name: "vendor-data",
                test: /[\\/]node_modules[\\/]@tanstack[\\/]/,
              },
              {
                name: "vendor-ui",
                test: /[\\/]node_modules[\\/](radix-ui|@radix-ui|cmdk|lucide-react|sonner|next-themes)[\\/]/,
              },
              {
                name: "vendor-form",
                test: /[\\/]node_modules[\\/](react-hook-form|zod|@hookform)[\\/]/,
              },
            ],
          },
        },
      },
    },
  }
})
