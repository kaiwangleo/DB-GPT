/**
 * Resolve the API origin for browser requests.
 *
 * A local Next.js dev server is often opened through the machine's LAN IP,
 * while the development environment is configured with 127.0.0.1. Keeping
 * those two hosts different makes an HttpOnly SameSite cookie unavailable to
 * the browser even when CORS allows the request. When the configured origin is
 * loopback, use the page host for browser requests so the session remains
 * same-site. Explicit non-loopback API origins are left untouched.
 */
const LOOPBACK_HOSTS = new Set(['localhost', '127.0.0.1', '::1']);

function isLoopbackHost(hostname: string) {
  return LOOPBACK_HOSTS.has(hostname.replace(/^\[|\]$/g, '').toLowerCase());
}

export function getApiBaseUrl() {
  const configured = process.env.API_BASE_URL ?? '';
  if (typeof window === 'undefined' || !configured) {
    return configured;
  }

  try {
    const apiUrl = new URL(configured, window.location.origin);
    if (!isLoopbackHost(apiUrl.hostname)) return configured;
    // Keep the API and the page on the same host when a development page is
    // opened as localhost, 127.0.0.1, or a LAN address. A host-only session
    // cookie set by the API is otherwise unavailable to the subsequent
    // protected-page requests, which looks like a successful login followed by
    // an immediate return to the login screen.
    if (window.location.hostname) {
      apiUrl.hostname = window.location.hostname;
      return apiUrl.origin;
    }
    return configured;
  } catch {
    // Preserve the configured value if it is not a valid absolute URL. Axios
    // can still handle relative values and will report any real request error.
    return configured;
  }
}
