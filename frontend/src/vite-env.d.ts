/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  /** "true" turns on the UI-only login, settings and admin screens (fake data). */
  readonly VITE_PORTAL_MOCK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
