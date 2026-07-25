import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "TheBus",
        short_name: "TheBus",
        start_url: "/",
        display: "standalone",
        background_color: "#0b1f17",
        theme_color: "#0b1f17",
        icons: [
          { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any maskable" },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,ico}"],
      },
    }),
  ],
  server: { port: 5173 },
});
