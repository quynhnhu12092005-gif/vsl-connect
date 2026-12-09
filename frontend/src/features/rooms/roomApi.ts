import { apiRequest, type AuthSession } from '../../services/adminApi';

export type RoomSummary = {
  code: string; title: string; visibility: 'public' | 'private';
  participant_count: number; max_participants: number; created_at: string; is_locked: boolean;
};
export type Participant = {
  id: string; display_name: string; avatar_url: string | null; is_creator: boolean;
  camera_on: boolean; microphone_on: boolean; hand_raised: boolean; is_host: boolean; microphone_locked: boolean;
};
export type ModerationAction = 'mute' | 'allow_microphone' | 'kick';
export type SignalKind = 'offer' | 'answer' | 'ice' | 'restart';
export type AdmissionStatus = 'pending' | 'approved' | 'denied';
export type AdmissionRequest = { id: string; display_name: string };
export type RoomSignal = { id: number; sender_id: string; kind: SignalKind; data: RTCSessionDescriptionInit | RTCIceCandidateInit };
export type RoomState = {
  room: RoomSummary; self_id: string; participants: Participant[];
  admissions?: AdmissionRequest[];
  signals: RoomSignal[]; cursor: number; lease_seconds: number; poll_interval_ms: number;
};
export type MediaFlags = { camera_on: boolean; microphone_on: boolean; hand_raised: boolean };
export type IceConfiguration = { ice_servers: RTCIceServer[]; relay_configured: boolean; expires_in: number };

export const listRooms = (signal?: AbortSignal) => apiRequest<RoomSummary[]>('/rooms', { signal });
export const roomIce = () => apiRequest<IceConfiguration>('/rooms/ice');
export const createRoom = (title: string, visibility: 'public' | 'private', clientId: string, session: AuthSession) =>
  apiRequest<RoomState>('/rooms', { method: 'POST', csrfToken: session.csrf_token, body: { title, visibility, client_id: clientId } });
export const joinRoom = (code: string, clientId: string, session: AuthSession) =>
  apiRequest<RoomState | { admission: 'pending' }>('/rooms/join', { method: 'POST', csrfToken: session.csrf_token, body: { code, client_id: clientId } });
export const getAdmission = (code: string, clientId: string, signal: AbortSignal) =>
  apiRequest<{ admission: AdmissionStatus }>(`/rooms/${code}/admission?client_id=${clientId}`, { signal });
export const cancelAdmission = (code: string, clientId: string, session: AuthSession) =>
  apiRequest<void>(`/rooms/${code}/admission/cancel`, { method: 'POST', csrfToken: session.csrf_token, body: { client_id: clientId } });
export const decideAdmission = (code: string, clientId: string, session: AuthSession, targetId: string, action: 'approve' | 'deny') =>
  apiRequest<void>(`/rooms/${code}/admission/decide`, { method: 'POST', csrfToken: session.csrf_token,
    body: { client_id: clientId, target_id: targetId, action } });
export const syncRoom = (code: string, clientId: string, session: AuthSession, after: number, flags: MediaFlags, signal?: AbortSignal) =>
  apiRequest<RoomState>(`/rooms/${code}/sync`, { method: 'POST', csrfToken: session.csrf_token, signal, body: { client_id: clientId, after, ...flags } });
export const sendRoomSignal = (code: string, clientId: string, session: AuthSession, recipientId: string, kind: SignalKind, data: object) =>
  apiRequest<{ accepted: boolean }>(`/rooms/${code}/signals`, { method: 'POST', csrfToken: session.csrf_token,
    body: { client_id: clientId, recipient_id: recipientId, kind, data } });
export const setRoomLock = (code: string, clientId: string, session: AuthSession, locked: boolean) =>
  apiRequest<{ locked: boolean }>(`/rooms/${code}/lock`, { method: 'POST', csrfToken: session.csrf_token,
    body: { client_id: clientId, locked } });
export const moderateRoom = (code: string, clientId: string, session: AuthSession, targetId: string, action: ModerationAction) =>
  apiRequest<{ accepted: boolean }>(`/rooms/${code}/moderate`, { method: 'POST', csrfToken: session.csrf_token,
    body: { client_id: clientId, target_id: targetId, action } });

export function leaveRoom(code: string, clientId: string, session: AuthSession, beacon = false) {
  const body = JSON.stringify({ client_id: clientId, csrf_token: session.csrf_token });
  const url = `/api/v1/rooms/${code}/leave`;
  if (beacon && navigator.sendBeacon?.(url, new Blob([body], { type: 'application/json' }))) return Promise.resolve();
  return fetch(url, { method: 'POST', credentials: 'same-origin', keepalive: true,
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf_token }, body }).then(() => undefined);
}

export function readRoomCode(value: string): string | null {
  let code = value.trim();
  if (/^https?:\/\//i.test(code)) {
    try {
      const path = new URL(code).pathname;
      const match = /^\/(?:phong-goi-video|giao-tiep\/phong)\/([A-Z2-9-]+)\/?$/i.exec(path);
      if (!match) return null;
      code = match[1];
    } catch { return null; }
  }
  code = code.replace(/[\s-]/g, '').toUpperCase();
  return /^[A-HJ-NP-Z2-9]{10}$/.test(code) ? code : null;
}

export const ROOMS_PATH = '/phong-goi-video';
export const roomPath = (code: string) => `${ROOMS_PATH}/${code}`;
export const roomInvite = (code: string) => `${window.location.origin}${roomPath(code)}`;

export function roomClientId(code: string): string {
  const key = `vsl-room-client:${code}`;
  try {
    const previous = sessionStorage.getItem(key);
    if (previous && /^[a-f0-9-]{36}$/.test(previous)) return previous;
    const id = crypto.randomUUID();
    sessionStorage.setItem(key, id);
    return id;
  } catch { return crypto.randomUUID(); }
}

export function rememberRoomClient(code: string, clientId: string) {
  try { sessionStorage.setItem(`vsl-room-client:${code}`, clientId); } catch { /* joining still works */ }
}

export function rememberRoomReturn(code?: string) {
  try {
    sessionStorage.setItem('vsl-room-return', code ? roomPath(code) : ROOMS_PATH);
    sessionStorage.removeItem('vsl-learning-return');
  } catch { /* user can reopen invite */ }
}

export function takeRoomReturn(): string | null {
  try {
    const value = sessionStorage.getItem('vsl-room-return');
    sessionStorage.removeItem('vsl-room-return');
    if (!value) return null;
    if (value === '/giao-tiep' || value === '/giao-tiep/phong' || value === ROOMS_PATH) return ROOMS_PATH;
    const code = /^\/(?:phong-goi-video|giao-tiep\/phong)\/([A-HJ-NP-Z2-9]{10})$/.exec(value)?.[1];
    return code ? roomPath(code) : null;
  } catch { return null; }
}
