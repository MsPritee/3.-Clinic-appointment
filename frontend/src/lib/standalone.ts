/**
 * Resolves the safe "standalone clinic website" context for a public booking URL.
 *
 * A standalone site links to:
 *   /c/<slug>?standalone=1&returnTo=<encoded clinic home URL>
 *
 * The return URL is only honoured when:
 *  - standalone mode is explicitly requested;
 *  - the URL origin is in VITE_STANDALONE_RETURN_ORIGINS;
 *  - the URL is HTTPS (HTTP is allowed only in local development);
 *  - it carries no credentials, query string or fragment.
 *
 * Never render platform navigation or follow an unvalidated return URL.
 */
export interface StandaloneContext {
  isStandalone: boolean
  returnUrl: string | null
}

const allowedOrigins = (): string[] =>
  (import.meta.env.VITE_STANDALONE_RETURN_ORIGINS ?? '')
    .split(',')
    .map((value) => value.trim().replace(/\/+$/, ''))
    .filter(Boolean)

export function resolveStandaloneContext(search: string): StandaloneContext {
  const params = new URLSearchParams(search)
  const isStandalone = params.get('standalone') === '1'
  const rawReturn = params.get('returnTo')
  const empty: StandaloneContext = { isStandalone, returnUrl: null }

  if (!isStandalone || !rawReturn) return empty

  try {
    const url = new URL(rawReturn)
    const httpAllowed = Boolean(import.meta.env.DEV) && url.protocol === 'http:'
    if (url.protocol !== 'https:' && !httpAllowed) return empty
    if (url.username || url.password || url.search || url.hash) return empty
    if (!allowedOrigins().includes(url.origin)) return empty

    const path = url.pathname.replace(/\/+$/, '')
    return { isStandalone, returnUrl: `${url.origin}${path || '/'}` }
  } catch {
    return empty
  }
}
