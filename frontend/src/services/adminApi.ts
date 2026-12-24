import { useCallback, useEffect, useState } from 'react';
import { clearCatalog } from './publicCatalog';
import { createSessionPresence, matchesOpenSession, openSessions } from './sessionPresence';

export type Role = 'learner' | 'admin';

export type AdminUser = {
  id: number;
  email: string;
  display_name: string;
  gender?: 'male' | 'female' | 'other' | 'prefer_not_to_say' | null;
  phone_number?: string | null;
  google_email?: string | null;
  password_enabled?: boolean;
  role: Role;
  is_google_linked?: boolean;
  avatar_url?: string | null;
  created_at: string;
};

export type AuthSession = { user: AdminUser; csrf_token: string; expires_in?: number | null };
export type SeasonalAppearance = { winter_enabled: boolean; revision: number };
export type RegistrationChallenge = {
  detail: string;
  email: string;
  csrf_token: string;
  expires_in: number;
  resend_after: number;
};
export type AdminOverview = { courses: number; lessons: number; signs: number; users: number };

export type AdminCourse = {
  id: number;
  slug: string;
  title: string;
  description: string;
  difficulty: string;
  is_published: boolean;
  created_at: string;
};

export type AdminLesson = {
  id: number;
  course_id: number;
  title: string;
  description: string;
  position: number;
  video_url: string | null;
  captions_url: string | null;
  is_published: boolean;
};

export type AdminSign = {
  id: number;
  label: string;
  topic: string;
  region: string;
  description: string;
  video_url: string | null;
  is_published: boolean;
};

export type AdminAuditLog = {
  id: number;
  actor_id: number;
  actor_name: string;
  action: 'created' | 'updated' | 'deleted';
  resource_type: string;
  resource_id: number;
  resource_label: string;
  created_at: string;
};

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

type RequestOptions = { method?: 'GET' | 'POST' | 'PUT' | 'DELETE'; body?: unknown; csrfToken?: string; signal?: AbortSignal; googleTabLogin?: boolean };
const SESSION_EVENT = 'vsl-session-changed';
const AUTH_CHANGE_KEY = 'vsl-connect-auth-change';
const TAB_SESSION_KEY = 'vsl-connect-tab-session';
const GOOGLE_RETURN_KEY = 'vsl-connect-google-return';
let tabSessionToken: string | null = null;
try { tabSessionToken = sessionStorage.getItem(TAB_SESSION_KEY); } catch { /* Storage can be blocked. */ }
let pendingSession: Promise<AuthSession> | undefined;
let sessionRevision = 0;
let sessionMutation: Promise<unknown> = Promise.resolve();
const updatePresence = createSessionPresence();
window.addEventListener('pagehide', () => updatePresence(null));

function setTabSession(token: string | null) {
  tabSessionToken = token;
  updatePresence(token);
  try {
    if (token) sessionStorage.setItem(TAB_SESSION_KEY, token);
    else sessionStorage.removeItem(TAB_SESSION_KEY);
  } catch { /* The session can still work while this document is open. */ }
}

function googleReturnState() {
  const { pathname, search, hash } = window.location;
  if (!['/', '/admin', '/dang-nhap'].includes(pathname) ||
      new URLSearchParams(search).get('google_success') !== '1') return null;
  const state = new URLSearchParams(hash.slice(1)).get('vsl_google_return');
  try { return state && state === sessionStorage.getItem(GOOGLE_RETURN_KEY) ? state : null; }
  catch { return null; }
}

export async function startGoogleLogin(mode: 'login' | 'admin') {
  const { url } = await apiRequest<{ url: string }>(`/auth/google/start?return_to=${mode}`, { googleTabLogin: true });
  const state = new URL(url).searchParams.get('state');
  if (!state) throw new Error('Không nhận được thông tin đăng nhập Google.');
  try { sessionStorage.setItem(GOOGLE_RETURN_KEY, state); }
  catch { throw new Error('Hãy cho phép lưu trữ phiên trong trình duyệt để đăng nhập bằng Google.'); }
  return url;
}

function withSessionMutation<T>(operation: () => Promise<T>): Promise<T> {
  const result = sessionMutation.then(() => navigator.locks
    ? navigator.locks.request('vsl-session-mutation', operation)
    : operation());
  sessionMutation = result.catch(() => undefined);
  return result;
}

function notifySessionChanged(session?: AuthSession | null) {
  if (session !== undefined) setTabSession(session?.csrf_token ?? null);
  pendingSession = undefined;
  sessionRevision++;
  window.dispatchEvent(new CustomEvent(SESSION_EVENT, { detail: { session } }));
  if (session !== undefined) {
    try { localStorage.setItem(AUTH_CHANGE_KEY, `${Date.now()}-${Math.random()}`); } catch { /* Same-tab notifications still work. */ }
  }
}

export async function apiRequest<T>(path: string, { method = 'GET', body, csrfToken, signal, googleTabLogin }: RequestOptions = {}): Promise<T> {
  const requestRevision = sessionRevision;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (csrfToken) headers['X-CSRF-Token'] = csrfToken;
  if (googleTabLogin) headers['X-VSL-Tab-Login'] = '1';
  const canSendCookies = tabSessionToken || path === '/auth/me' || path === '/auth/login' ||
    path === '/auth/register' || path.startsWith('/auth/register/') || path.startsWith('/auth/google/');
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: canSendCookies ? 'same-origin' : 'omit',
    ...(path === '/auth/me' ? { cache: 'no-store' as const } : {}),
    signal,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.ok && method !== 'GET' && path.startsWith('/admin/')) clearCatalog();
  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => null) as { detail?: unknown } | null;
  if (response.status === 401 && requestRevision === sessionRevision && path !== '/auth/me' && path !== '/auth/login') notifySessionChanged(null);
  if (!response.ok) throw new ApiError(response.status, typeof payload?.detail === 'string' ? payload.detail : 'Dữ liệu chưa hợp lệ hoặc không thể hoàn tất yêu cầu.');
  return payload as T;
}

async function restoreSession(): Promise<AuthSession> {
  const expectedToken = tabSessionToken;
  const googleState = googleReturnState();
  const revision = sessionRevision;
  const peers = !expectedToken && !googleState && !new URLSearchParams(window.location.search).has('google_success')
    ? await openSessions() : [];
  if (!expectedToken && !googleState && !peers.length) throw new ApiError(401, 'Bạn cần đăng nhập trong tab này.');
  for (let attempt = 0; ; attempt++) {
    try {
      if (revision !== sessionRevision) throw new DOMException('Aborted', 'AbortError');
      const session = await apiRequest<AuthSession>('/auth/me', { signal: AbortSignal.timeout(12_000) });
      if (!session?.user || !session.csrf_token) throw new Error('Không nhận được thông tin phiên.');
      const inherited = peers.length > 0 && await matchesOpenSession(peers, session.csrf_token);
      if (revision !== sessionRevision) throw new DOMException('Aborted', 'AbortError');
      if (googleState) {
        sessionStorage.removeItem(GOOGLE_RETURN_KEY);
        window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
      } else if (!inherited && session.csrf_token !== expectedToken) {
        throw new ApiError(401, 'Phiên của tab này không còn hợp lệ.');
      }
      setTabSession(session.csrf_token);
      return session;
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error;
      if (error instanceof ApiError && error.status === 401 && revision === sessionRevision) setTabSession(null);
      const retryable = !(error instanceof ApiError) || error.status === 429 || error.status >= 500;
      if (!retryable || attempt >= 2) throw error;
      await new Promise(resolve => setTimeout(resolve, 350 * (attempt + 1)));
    }
  }
}

export function getSession(signal?: AbortSignal): Promise<AuthSession> {
  const revision = sessionRevision;
  if (!pendingSession) {
    const request = restoreSession().finally(() => {
      if (pendingSession === request) pendingSession = undefined;
    });
    pendingSession = request;
  }
  function ensureCurrent() {
    if (signal?.aborted || revision !== sessionRevision) throw new DOMException('Aborted', 'AbortError');
  }
  return pendingSession.then(session => {
    ensureCurrent();
    return session;
  }, error => {
    ensureCurrent();
    throw error;
  });
}
export async function login(email: string, password: string) {
  const session = await withSessionMutation(() => apiRequest<AuthSession>('/auth/login', { method: 'POST', body: { email, password } }));
  notifySessionChanged(session);
  return session;
}
export const register = (display_name: string, email: string, password: string) => apiRequest<RegistrationChallenge>('/auth/register', { method: 'POST', body: { display_name, email, password } });
export const getRegistrationPending = (signal?: AbortSignal) => apiRequest<RegistrationChallenge>('/auth/register/pending', { signal });
export const resendRegistrationCode = (csrfToken: string) => apiRequest<RegistrationChallenge>('/auth/register/resend', { method: 'POST', csrfToken });
export const cancelRegistration = (csrfToken: string) => apiRequest<{ detail: string }>('/auth/register/cancel', { method: 'POST', csrfToken });
export async function verifyRegistration(code: string, csrfToken: string) {
  const session = await withSessionMutation(() => apiRequest<AuthSession>('/auth/register/verify', { method: 'POST', body: { code }, csrfToken }));
  notifySessionChanged(session);
  return session;
}
export async function logout(csrfToken: string) {
  await withSessionMutation(() => apiRequest<void>('/auth/logout', { method: 'POST', csrfToken }));
  notifySessionChanged(null);
}
export const renewSessionActivity = (csrfToken: string) => withSessionMutation(() =>
  apiRequest<{ expires_in: number }>('/auth/activity', { method: 'POST', csrfToken, signal: AbortSignal.timeout(12_000) }));

export async function checkSessionExpiry() {
  try { return await getSession(); }
  catch (error) {
    if (error instanceof ApiError && error.status === 401) notifySessionChanged(null);
    throw error;
  }
}
export async function uploadAvatar(image: Blob, csrfToken: string, signal?: AbortSignal): Promise<AdminUser> {
  const response = await fetch('/api/v1/profile/avatar', { method: 'PUT', credentials: 'same-origin', headers: { 'Content-Type': image.type, 'X-CSRF-Token': csrfToken }, body: image, signal });
  const payload = await response.json().catch(() => null);
  if (response.status === 401) notifySessionChanged(null);
  if (!response.ok) throw new ApiError(response.status, typeof payload?.detail === 'string' ? payload.detail : 'Không thể lưu ảnh đại diện. Vui lòng thử lại.');
  notifySessionChanged();
  return payload as AdminUser;
}
export async function removeAvatar(csrfToken: string): Promise<AdminUser> {
  const user = await apiRequest<AdminUser>('/profile/avatar', { method: 'DELETE', csrfToken });
  notifySessionChanged();
  return user;
}
export const unlinkGoogle = (csrfToken: string, currentPassword: string) => apiRequest<{ detail: string }>('/auth/google/unlink', { method: 'POST', csrfToken, body: { current_password: currentPassword } });
export async function saveProfile(body: { display_name: string; gender: AdminUser['gender']; phone_number: string | null }, csrfToken: string) {
  const user = await apiRequest<AdminUser>('/profile', { method: 'PUT', body, csrfToken });
  notifySessionChanged();
  return user;
}
export async function changePassword(body: { current_password?: string; new_password: string; code?: string }, csrfToken: string) {
  const session = await withSessionMutation(() => apiRequest<AuthSession>('/profile/password', { method: 'POST', body, csrfToken }));
  notifySessionChanged(session);
  return session;
}
export async function verifyGoogle(body: { code: string; google_code?: string }, csrfToken: string) {
  const session = await withSessionMutation(() => apiRequest<AuthSession>('/auth/google/verify', { method: 'POST', body, csrfToken }));
  notifySessionChanged(session);
  return session;
}

type ResourceState<T> = { data: T | null; loading: boolean; error: string | null; refresh: () => void; setData: (data: T | null) => void };

export function useAdminResource<T>(path: string, enabled = true): ResourceState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const refresh = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    if (!enabled || path !== '/auth/me') return;
    function onSessionChange(event: Event) {
      const session = (event as CustomEvent<{ session?: AuthSession | null }>).detail?.session;
      if (session === undefined) return refresh();
      setData(session as T | null);
      setLoading(false);
      setError(null);
    }
    function onAuthStorage(event: StorageEvent) {
      if (event.key !== AUTH_CHANGE_KEY) return;
      updatePresence(null);
      pendingSession = undefined;
      sessionRevision++;
      setData(null);
      setLoading(true);
      refresh();
    }
    function onResume(event: Event) {
      if (event.type === 'pageshow' && !(event as PageTransitionEvent).persisted) return;
      if (document.visibilityState === 'visible') refresh();
    }
    window.addEventListener(SESSION_EVENT, onSessionChange);
    window.addEventListener('storage', onAuthStorage);
    window.addEventListener('pageshow', onResume);
    window.addEventListener('online', onResume);
    document.addEventListener('visibilitychange', onResume);
    return () => {
      window.removeEventListener(SESSION_EVENT, onSessionChange);
      window.removeEventListener('storage', onAuthStorage);
      window.removeEventListener('pageshow', onResume);
      window.removeEventListener('online', onResume);
      document.removeEventListener('visibilitychange', onResume);
    };
  }, [enabled, path, refresh]);

  useEffect(() => {
    if (!enabled) {
      setData(null);
      setLoading(false);
      setError(null);
      return;
    }
    const controller = new AbortController();
    if (path !== '/auth/me') setLoading(true);
    setError(null);
    const request = path === '/auth/me' ? getSession(controller.signal) as Promise<T> : apiRequest<T>(path, { signal: controller.signal });
    request
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((requestError: unknown) => {
        if (controller.signal.aborted || (requestError instanceof DOMException && requestError.name === 'AbortError')) return;
        if (path === '/auth/me' && requestError instanceof ApiError && requestError.status === 401) {
          setData(null);
          setError(null);
        } else {
          setError(requestError instanceof Error ? requestError.message : 'Không thể tải dữ liệu.');
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [attempt, enabled, path]);

  return { data, loading, error, refresh, setData };
}

export function usePagedAdminResource<T>(path: string) {
  const [offset, setOffset] = useState(0);
  const pageSize = 50;
  const resource = useAdminResource<T[]>(`${path}?limit=${pageSize}&offset=${offset}`);
  return { ...resource, offset, setOffset, pageSize };
}

export function useAdminCourses() {
  const [data, setData] = useState<AdminCourse[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let cancelled = false;
    async function loadCourses() {
      const courses: AdminCourse[] = [];
      for (let offset = 0; ; offset += 100) {
        const page = await apiRequest<AdminCourse[]>(`/admin/courses?limit=100&offset=${offset}`);
        courses.push(...page);
        if (page.length < 100) break;
      }
      return courses;
    }
    setError(null);
    loadCourses().then((courses) => { if (!cancelled) setData(courses); })
      .catch((error: unknown) => { if (!cancelled) setError(error instanceof Error ? error.message : 'Không thể tải khóa học.'); });
    return () => { cancelled = true; };
  }, [attempt]);
  return { data, error, retry: () => setAttempt((value) => value + 1) };
}
