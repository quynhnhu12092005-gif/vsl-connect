import { useAuthSession } from '../../context/ThemeContext';
import { useCallback, useState } from 'react';
import { Link, Outlet, useLocation, useMatch } from 'react-router-dom';
import { AnimatedBackdrop } from '../common/AnimatedBackdrop';
import { useTheme } from '../../context/ThemeContext';
import { type AuthSession } from '../../services/adminApi';
import { MeetingRoomPage } from '../../features/rooms/MeetingRoomPage';
import { readRoomCode, roomPath, ROOMS_PATH } from '../../features/rooms/roomApi';
import { Footer } from './Footer';
import { TopNav } from './TopNav';
import './themed-shell.css';

export type SiteSession = {
  session: AuthSession | null;
  loading: boolean;
  sessionError: string | null;
  retrySession: () => void;
  setSession: (session: AuthSession | null) => void;
};

export function AppShell() {
  const { pathname } = useLocation();
  const match = useMatch(`${ROOMS_PATH}/:code`);
  const requestedRoom = match ? readRoomCode(match.params.code ?? '') : null;
  const [activeRoom, setActiveRoom] = useState<string | null>(null);
  const [roomEnd, setRoomEnd] = useState<{ code: string; reason: string } | null>(null);
  const onRoomJoined = useCallback((code: string) => {
    setRoomEnd(null);
    setActiveRoom(code);
  }, []);
  const onRoomEnded = useCallback((code: string, reason: string) => {
    setActiveRoom(null);
    if (reason) setRoomEnd({ code, reason });
  }, []);
  const displayedRoom = activeRoom ?? requestedRoom;
  const minimized = !!activeRoom && activeRoom !== requestedRoom;
  const { siteTheme } = useTheme();
  const { data: session, loading, error: sessionError, refresh: retrySession, setData: setSession } = useAuthSession();
  return (
    <div className={`site-shell ${pathname === '/' && siteTheme !== 'default' ? 'site-shell--compact-home' : ''} flex min-h-screen flex-col bg-surface-app text-body-md text-on-surface`}>
      {siteTheme !== 'default' && pathname !== '/luyen-tap' && <AnimatedBackdrop />}
      <a href="#main-content" className="sr-only z-[70] rounded-lg bg-brand-500 px-4 py-2 font-semibold text-surface-app focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Bỏ qua điều hướng, đến nội dung</a>
      <TopNav user={session?.user} checkingSession={loading} sessionError={sessionError} retrySession={retrySession} inCall={activeRoom !== null} />
      <main id="main-content" className="flex-1">
        <Outlet context={{ session, loading, sessionError, retrySession, setSession } satisfies SiteSession} />
        {activeRoom && requestedRoom && minimized && (
          <div className="room-page">
            <p role="status">Bạn đang ở trong một phòng khác. Hãy rời phòng hiện tại để mở phòng này.</p>
            <Link className="room-back" to={roomPath(activeRoom)}>Quay lại cuộc gọi</Link>
          </div>
        )}
        {roomEnd && roomEnd.code !== requestedRoom && (
          <div className="room-ended-notice" role="status">{roomEnd.reason}{' '}
            <button type="button" onClick={() => setRoomEnd(null)}>Đóng</button>
          </div>
        )}
        {(displayedRoom || match) && <MeetingRoomPage key={displayedRoom ?? 'invalid'} code={displayedRoom}
          minimized={minimized} onJoined={onRoomJoined} onEnded={onRoomEnded} />}
      </main>
      <Footer />
    </div>
  );
}
