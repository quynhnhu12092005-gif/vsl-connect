// A shared lock lives only while its document is open. Never put a CSRF
// token in a lock name, URL, message or persistent browser storage.
const prefix = 'vsl-open-session-';

async function lockName(token: string) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token));
  return prefix + Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
}

export async function openSessions(): Promise<string[]> {
  try {
    const snapshot = await navigator.locks?.query();
    return (snapshot?.held ?? []).flatMap(lock => lock.name?.startsWith(prefix) ? [lock.name] : []);
  } catch {
    return [];
  }
}

export async function matchesOpenSession(names: string[], token: string) {
  if (!names.length) return false;
  const name = await lockName(token);
  return names.includes(name) && (await openSessions()).includes(name);
}

export function createSessionPresence() {
  let active: string | null = null;
  let release: (() => void) | undefined;
  return function update(token: string | null) {
    if (active === token) return;
    release?.();
    active = token;
    if (!token) return;

    const lifetime = new Promise<void>(resolve => { release = resolve; });
    void lockName(token).then(name => {
      if (active === token) return navigator.locks.request(name, { mode: 'shared' }, () => lifetime);
    }).catch(() => {
      // Browsers without Web Locks retain the original per-tab behaviour.
      if (active === token) active = null;
    });
  };
}
