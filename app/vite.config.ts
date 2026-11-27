import { defineConfig } from "vite";

// Relative base so the built app also works when packaged into an .ehpk
// and served from a non-root path by the Even App.
export default defineConfig({
  base: "./",
  server: { port: 5173 },
  preview: { port: 4173 },
});
