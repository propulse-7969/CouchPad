import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';

// Served from https://propulse-7969.github.io/CouchPad/, so every asset lives under /CouchPad/.
// The fonts come straight from the phone app (../static/fonts), so the two never drift apart.
export default defineConfig({
  base: '/CouchPad/',
  plugins: [react()],
  server: {fs: {allow: ['..']}},
});
