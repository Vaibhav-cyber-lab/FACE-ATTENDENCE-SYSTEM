const API_BASE = import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:5000' : 'https://face-attendance-backend-omega.vercel.app');
let csrfToken: string | null = null;

async function getCsrfToken() {
  if (csrfToken) return csrfToken;
  const response = await fetch(`${API_BASE}/api/auth/csrf`, { credentials: 'include' });
  const payload = await response.json();
  if (!response.ok || !payload.csrfToken) throw new Error(payload.message || 'Unable to initialize secure session');
  csrfToken = payload.csrfToken as string;
  return csrfToken;
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) headers.set('X-CSRFToken', await getCsrfToken());
  const response = await fetch(`${API_BASE}${path}`, { ...options, method, headers, credentials: 'include' });
  const contentType = response.headers.get('content-type') || '';
  if (!response.ok) {
    const payload = contentType.includes('application/json') ? await response.json() : { message: await response.text() };
    if (response.status === 400 && /csrf/i.test(payload.message || '')) csrfToken = null;
    throw new Error(payload.message || `Request failed (${response.status})`);
  }
  if (contentType.includes('text/csv')) return (await response.text()) as T;
  return response.json() as Promise<T>;
}

export function apiBase() { return API_BASE; }
