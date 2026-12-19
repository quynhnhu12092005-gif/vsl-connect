import { useEffect } from 'react';
import { ApiError, checkSessionExpiry, renewSessionActivity, type AuthSession } from '../services/adminApi';

const IDLE_SECONDS = 30 * 60;
const RENEW_INTERVAL = 30_000;
export const ROOM_ACTIVITY_EVENT = 'vsl-room-activity';

export function useSessionActivity(session: AuthSession | null) {
  const csrfToken = session?.csrf_token;
  const expiresIn = session?.expires_in ?? IDLE_SECONDS;

  useEffect(() => {
    if (!csrfToken) return;
    const token = csrfToken;
    let disposed = false;
    let renewing = false;
    let lastRenewed = -Infinity;
    let pendingActivity = false;
    let renewalTimer: ReturnType<typeof setTimeout> | undefined;
    let expiryTimer: ReturnType<typeof setTimeout> | undefined;

    function watchExpiry(seconds: number) {
      if (disposed) return;
      clearTimeout(expiryTimer);
      expiryTimer = setTimeout(() => void verifyExpiry(), Math.max(1000, seconds * 1000 + 1000));
    }

    async function verifyExpiry() {
      if (disposed) return;
      if (renewing) { watchExpiry(1); return; }
      try {
        const current = await checkSessionExpiry();
        if (current.csrf_token === token) watchExpiry(current.expires_in ?? IDLE_SECONDS);
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 401)) watchExpiry(15);
      }
    }

    async function renew() {
      if (disposed || renewing || !pendingActivity) return;
      renewing = true;
      pendingActivity = false;
      lastRenewed = Date.now();
      try {
        const current = await renewSessionActivity(token);
        if (!disposed) watchExpiry(current.expires_in);
      } catch {
        // An expired session cannot be revived; the API client handles 401.
        // A later interaction or the expiry check can retry a network failure.
      } finally {
        renewing = false;
        if (pendingActivity && !disposed) scheduleRenewal();
      }
    }

    function scheduleRenewal() {
      if (disposed || renewing || renewalTimer !== undefined) return;
      renewalTimer = setTimeout(() => {
        renewalTimer = undefined;
        void renew();
      }, Math.max(0, RENEW_INTERVAL - (Date.now() - lastRenewed)));
    }

    function recordActivity() {
      pendingActivity = true;
      scheduleRenewal();
    }

    function onInteraction(event: Event) {
      if (event.isTrusted && document.visibilityState === 'visible') recordActivity();
    }

    function onVideoProgress(event: Event) {
      const video = event.target;
      if (video instanceof HTMLVideoElement && !video.paused && !video.ended && document.visibilityState === 'visible') recordActivity();
    }

    const events = ['pointerdown', 'keydown', 'wheel', 'input', 'touchstart'];
    for (const event of events) document.addEventListener(event, onInteraction, { capture: true, passive: true });
    document.addEventListener('timeupdate', onVideoProgress, true);
    window.addEventListener(ROOM_ACTIVITY_EVENT, recordActivity);
    watchExpiry(expiresIn);

    return () => {
      disposed = true;
      clearTimeout(renewalTimer);
      clearTimeout(expiryTimer);
      for (const event of events) document.removeEventListener(event, onInteraction, true);
      document.removeEventListener('timeupdate', onVideoProgress, true);
      window.removeEventListener(ROOM_ACTIVITY_EVENT, recordActivity);
    };
  }, [csrfToken, expiresIn]);
}
