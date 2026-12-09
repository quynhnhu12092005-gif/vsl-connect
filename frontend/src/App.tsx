import { Navigate, Route, Routes, useLocation, useParams } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { HomePage } from './pages/HomePage';
import { LearningPathPage } from './pages/LearningPathPage';
import { CoursePage } from './pages/CoursePage';
import { DictionaryPage } from './pages/DictionaryPage';
import { LessonPage } from './pages/LessonPage';
import { ReviewPage } from './pages/ReviewPage';
import { CommunicationPage } from './pages/CommunicationPage';
import { RoomsPage } from './pages/RoomsPage';
import { MeetingRoomPage } from './features/rooms/MeetingRoomPage';
import { FriendsPage } from './features/friends/FriendsPage';
import { readRoomCode, roomPath, ROOMS_PATH } from './features/rooms/roomApi';
import { AdminPage } from './pages/AdminPage';
import { LoginPage } from './pages/LoginPage';
import { useEffect } from 'react';

function AdminRedirect() {
  useEffect(() => {
    const url = new URL(window.location.href);
    url.hostname = '127.0.0.1';
    url.pathname = '/';
    window.location.replace(url.href);
  }, []);
  return <p>Đang chuyển đến trang quản trị...</p>;
}

function LegacyRoomRedirect() {
  const { code } = useParams();
  const { search, hash, state } = useLocation();
  const roomCode = code ? readRoomCode(code) : null;
  return <Navigate to={{ pathname: roomCode ? roomPath(roomCode) : ROOMS_PATH, search, hash }} state={state} replace />;
}

export default function App() {
  const hostname = window.location.hostname.toLowerCase();
  if (hostname === 'admin.localhost') return <AdminRedirect />;
  if (hostname === '127.0.0.1') {
    return (
      <div className="admin-app min-h-screen">
        <Routes>
          <Route path="/" element={<AdminPage />} />
          <Route path="*" element={<Navigate to={{ pathname: '/', search: window.location.search }} replace />} />
        </Routes>
      </div>
    );
  }
  return (
    <Routes>
      <Route path="admin" element={hostname === 'localhost' ? <AdminRedirect /> : <AdminPage />} />
      <Route element={<AppShell />}>
        <Route index element={<HomePage />} />
        <Route path="lo-trinh-hoc-tap" element={<LearningPathPage />} />
        <Route path="lo-trinh-hoc-tap/:slug" element={<CoursePage />} />
        <Route path="tu-dien-ky-hieu" element={<DictionaryPage />} />
        <Route path="luyen-tap" element={<LessonPage />} />
        <Route path="on-tap" element={<ReviewPage />} />
        <Route path="giao-tiep" element={<CommunicationPage />} />
        <Route path={ROOMS_PATH} element={<RoomsPage />} />
        <Route path={`${ROOMS_PATH}/:code`} element={<MeetingRoomPage />} />
        <Route path="giao-tiep/phong" element={<LegacyRoomRedirect />} />
        <Route path="giao-tiep/phong/:code" element={<LegacyRoomRedirect />} />
        <Route path="dang-nhap" element={<LoginPage />} />
        <Route path="ban-be" element={<FriendsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
