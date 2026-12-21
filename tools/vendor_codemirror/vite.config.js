import { defineConfig } from "vite";

// One IIFE file with the global `ArdorCM`, minified, no CSS, no sourcemap.
export default defineConfig({
  build: {
    lib: { entry: "entry.js", name: "ArdorCM", formats: ["iife"], fileName: () => "codemirror.js" },
    outDir: "dist",
    minify: true,
    sourcemap: false,
    emptyOutDir: true,
  },
});
