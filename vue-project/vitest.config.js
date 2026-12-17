import { defineConfig } from 'vitest/config';
import vue from '@vitejs/plugin-vue';
import { fileURLToPath } from 'node:url';
export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  css: { preprocessorOptions: { less: { additionalData: '@import "@/styles/variables.less"; @import "@/styles/mixins.less";' } } },
  test: {
    environment: 'jsdom', include: ['tests/**/*.spec.js'], restoreMocks: true,
    coverage: { provider: 'v8', include: ['src/**/*.{js,vue}'], exclude: ['src/main.js'], reporter: ['text', 'json-summary', 'lcov', 'html'] },
    reporters: ['default', 'junit'], outputFile: { junit: 'test-results/vue.xml' },
  },
});
