import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// 开发期把同源 /api 代理到控制面；生产期由控制面托管静态产物，壳只认相对路径。
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": process.env.MINIHNS_WEB_ORIGIN ?? "http://127.0.0.1:19420",
    },
  },
});
