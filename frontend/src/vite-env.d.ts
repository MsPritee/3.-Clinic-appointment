/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Empty = use the Vite dev proxy at http://localhost:8000 */
  readonly VITE_API_URL?: string
  /** Comma-separated origins allowed as standalone-clinic return URLs */
  readonly VITE_STANDALONE_RETURN_ORIGINS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
