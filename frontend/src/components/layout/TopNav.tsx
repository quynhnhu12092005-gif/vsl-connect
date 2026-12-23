import { NotificationBell } from '../../features/notifications/Notifications';
import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import vslLogo from '../../assets/vsl-connect-logo-nav.png';
import { ROOMS_PATH } from '../../features/rooms/roomApi';
import type { AdminUser } from '../../services/adminApi';
import { ThemeToggle } from '../common/ThemeToggle';
import { ThemePicker } from '../common/ThemePicker';
import { UserAvatar } from '../common/UserAvatar';
import { Icon } from '../ui/Icon';
import { ThemeIcon } from '../ui/ThemeIcon';
import './top-nav.css';

const navItems = [
  { label: 'Trang chủ', to: '/', icon: 'home', end: true },
  { label: 'Lộ trình', to: '/lo-trinh-hoc-tap', icon: 'account_tree' },
  { label: 'Từ điển', to: '/tu-dien-ky-hieu', icon: 'auto_stories' },
  { label: 'Luyện tập', to: '/luyen-tap', icon: 'play_lesson' },
  { label: 'Ôn tập', to: '/on-tap', icon: 'layers' },
  { label: 'Công cụ giao tiếp', to: '/giao-tiep', icon: 'forum', end: true },
  { label: 'Phòng gọi video', to: ROOMS_PATH, icon: 'videocam' },
];

export function TopNav({ user, checkingSession, sessionError, retrySession, inCall }: {
  user?: AdminUser;
  checkingSession: boolean;
  sessionError: string | null;
  retrySession: () => void;
  inCall: boolean;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const isAdmin = user?.role === 'admin';
  const displayName = user?.display_name || 'Học viên';
  const isLocal = ['localhost', '127.0.0.1'].includes(window.location.hostname.toLowerCase());
  const adminUrl = new URL(window.location.origin);
  adminUrl.hostname = '127.0.0.1';

  useEffect(() => setMenuOpen(false), [pathname]);

  return <header className="site-header" onKeyDown={event => {
    if (event.key !== 'Escape' || !menuOpen || !menuButton.current?.getClientRects().length) return;
    setMenuOpen(false);
    menuButton.current.focus();
  }}>
    <div className="site-header-inner">
      <Link to="/" aria-label="VSL Connect — Trang chủ" className="site-brand">
        <img src={vslLogo} alt="" width={40} height={40} />
        <span>VSL <strong>Connect</strong></span>
      </Link>

      <div className="site-header-actions">
        {isAdmin && (isLocal
          ? <a href={adminUrl.href} target={inCall ? '_blank' : undefined} rel="noopener" className="site-utility" aria-label="Quản trị" title="Quản trị"><Icon name="admin_panel_settings" /></a>
          : <Link to="/admin" target={inCall ? '_blank' : undefined} rel="noopener" className="site-utility" aria-label="Quản trị" title="Quản trị"><Icon name="admin_panel_settings" /></Link>)}
        <ThemePicker />
        <ThemeToggle />
        {user && <NotificationBell inCall={inCall} />}
        {user ? (
          <Link to="/tai-khoan" aria-label={`Tài khoản ${displayName}`} title={displayName} className="site-utility">
            <UserAvatar name={displayName} src={user.avatar_url} className="h-8 w-8 text-xs" />
          </Link>
        ) : checkingSession ? (
          <span className="site-utility" role="status" aria-label="Đang kết nối tài khoản"><Icon name="sync" /></span>
        ) : sessionError ? (
          <button type="button" className="site-utility" onClick={retrySession} aria-label="Thử kết nối lại tài khoản" title="Chưa kiểm tra được phiên. Nhấn để thử lại."><Icon name="refresh" /></button>
        ) : (
          <Link to="/dang-nhap" aria-label="Đăng nhập" className="site-utility site-login">
            <Icon name="login" /><span>Đăng nhập</span>
          </Link>
        )}
        <button ref={menuButton} type="button" className="site-utility site-menu-toggle"
          aria-label={menuOpen ? 'Đóng điều hướng' : 'Mở điều hướng'} aria-expanded={menuOpen}
          aria-controls="site-main-nav" onClick={() => setMenuOpen(open => !open)}>
          <Icon name={menuOpen ? 'close' : 'menu'} />
        </button>
      </div>

      <nav id="site-main-nav" aria-label="Điều hướng chính" className="site-main-nav" data-open={menuOpen}>
        {navItems.map(item => (
          <NavLink key={item.to} to={item.to} end={item.end} onClick={() => setMenuOpen(false)}>
            <ThemeIcon name={item.icon} /><span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  </header>;
}
