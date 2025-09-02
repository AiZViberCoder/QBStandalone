/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_API_TIMEOUT: string
  readonly VITE_ENABLE_MOCK_API: string
  readonly VITE_MOCK_DELAY: string
  readonly VITE_LLM_SERVICE_URL: string
  readonly VITE_LLM_API_KEY: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}