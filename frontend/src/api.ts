function getSessionToken(): string | null {
  if (typeof window === 'undefined') return null;
  try {
    let token = localStorage.getItem('rai_session_token') || sessionStorage.getItem('rai_session_token');
    // 1. Prefer token in current URL query params
    if (window.location && window.location.search) {
      const params = new URLSearchParams(window.location.search);
      const urlToken = params.get('token') || params.get('session_token');
      if (urlToken && !urlToken.startsWith('guest_')) {
        token = urlToken;
        try {
          localStorage.setItem('rai_session_token', urlToken);
          sessionStorage.setItem('rai_session_token', urlToken);
        } catch {}
      }
    }
    // 2. Fallback to readable cookie if storage is empty
    if (!token && typeof document !== 'undefined' && document.cookie) {
      const m = document.cookie.match(/(?:^|;\s*)(?:rai_session_token|rai_discord_session|rai_session|session_id)=([^;]+)/);
      if (m && m[1] && !m[1].startsWith('guest_')) {
        token = decodeURIComponent(m[1]);
        try {
          localStorage.setItem('rai_session_token', token);
          sessionStorage.setItem('rai_session_token', token);
        } catch {}
      }
    }
    return token && !token.startsWith('guest_') ? token : null;
  } catch {
    return null;
  }
}

export function getStoredUserId(): string | null {
  if (typeof window === 'undefined') return null;
  try {
    return localStorage.getItem('rai_user_id') || sessionStorage.getItem('rai_user_id') || null;
  } catch {
    return null;
  }
}

export function setStoredSession(token?: string | null, userId?: string | number | null): void {
  if (typeof window === 'undefined') return;
  try {
    if (token && !token.startsWith('guest_')) {
      localStorage.setItem('rai_session_token', token);
      sessionStorage.setItem('rai_session_token', token);
      if (typeof document !== 'undefined') {
        document.cookie = `rai_session_token=${encodeURIComponent(token)}; path=/; max-age=604800; SameSite=Lax`;
      }
    }
    if (userId) {
      const uidStr = String(userId);
      localStorage.setItem('rai_user_id', uidStr);
      sessionStorage.setItem('rai_user_id', uidStr);
      if (typeof document !== 'undefined') {
        document.cookie = `rai_user_id=${encodeURIComponent(uidStr)}; path=/; max-age=604800; SameSite=Lax`;
      }
    }
  } catch {}
}

function buildApiUrl(url: string, token: string | null): string {
  if (!token || !url.startsWith('/api/') || url.includes('token=')) {
    return url;
  }
  const delim = url.includes('?') ? '&' : '?';
  return `${url}${delim}token=${encodeURIComponent(token)}`;
}

export const api = {
  get: async (url: string) => {
    try {
      const token = getSessionToken();
      const userId = getStoredUserId();
      const headers: Record<string, string> = { Accept: 'application/json' };
      if (token) {
        headers['X-Session-Token'] = token;
        headers['Authorization'] = `Bearer ${token}`;
      }
      if (userId) {
        headers['X-Discord-User-Id'] = userId;
      }
      const fetchUrl = buildApiUrl(url, token);
      const res = await fetch(fetchUrl, { headers, credentials: 'include' });
      const raw = await res.json().catch(() => ({}));
      const data =
        raw && typeof raw === 'object' && raw.data && typeof raw.data === 'object' && !Array.isArray(raw.data)
          ? { ...raw.data, ...raw }
          : raw;
      return { data, status: res.status, ok: res.ok };
    } catch (e: any) {
      return { data: { error: e?.message || 'Network error' }, status: 500, ok: false };
    }
  },
  post: async (url: string, body?: any) => {
    try {
      const token = getSessionToken();
      const userId = getStoredUserId() || (body && typeof body === 'object' ? (body.owner_id || body.user_id) : null);
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      };
      if (token) {
        headers['X-Session-Token'] = token;
        headers['Authorization'] = `Bearer ${token}`;
      }
      if (userId) {
        headers['X-Discord-User-Id'] = String(userId);
      }
      const fetchUrl = buildApiUrl(url, token);
      const res = await fetch(fetchUrl, {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify(body || {}),
      });
      const raw = await res.json().catch(() => ({}));
      const data =
        raw && typeof raw === 'object' && raw.data && typeof raw.data === 'object' && !Array.isArray(raw.data)
          ? { ...raw.data, ...raw }
          : raw;
      return { data, status: res.status, ok: res.ok };
    } catch (e: any) {
      return { data: { error: e?.message || 'Network error' }, status: 500, ok: false };
    }
  },
};
