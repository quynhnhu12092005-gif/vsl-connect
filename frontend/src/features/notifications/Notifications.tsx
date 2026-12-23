import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck, MessageCircle, Settings, UserCheck, UserPlus, Video, X } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { apiRequest, type AuthSession } from '../../services/adminApi';
import { useAuthSession } from '../../context/ThemeContext';
import { roomPath } from '../rooms/roomApi';
import './notifications.css';

const types = {
  room: ['Phòng công khai của bạn bè', 'đã tạo phòng công khai', Video],
  request: ['Lời mời kết bạn', 'đã gửi lời mời kết bạn', UserPlus],
  accepted: ['Lời mời được chấp nhận', 'đã chấp nhận lời mời kết bạn', UserCheck],
  message: ['Tin nhắn riêng', 'đã gửi tin nhắn cho bạn', MessageCircle],
} as const;
type Kind = keyof typeof types;
type Options = Record<Kind, boolean>;
type Item = {
  id: number; kind: Kind; name: string; actor_id: number; created_at: string; is_read: boolean;
  room: null | { code: string; title: string; count: number; capacity: number; locked: boolean };
};
type Feed = { items: Item[]; settings: Options };
const path = '/notifications';
const changed = 'vsl-notifications-changed';
const preferencesSaved = 'vsl-notification-settings';
export function refreshNotifications() { window.dispatchEvent(new Event(changed)); }

function Preferences({ session, initial }: { session: AuthSession; initial: Options }) {
  const [settings, setSettings] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  useEffect(() => {
    function sync(event: Event) {
      const saved = (event as CustomEvent<{ user: number; settings: Options }>).detail;
      if (saved.user === session.user.id) setSettings(saved.settings);
    }
    window.addEventListener(preferencesSaved, sync);
    return () => window.removeEventListener(preferencesSaved, sync);
  }, [session.user.id]);
  async function toggle(kind: Kind) {
    if (busy) return;
    setBusy(true);
    setError(false);
    try {
      const saved = await apiRequest<Options>(path + '/settings', {
        method: 'PUT', csrfToken: session.csrf_token, body: { [kind]: !settings[kind] },
      });
      window.dispatchEvent(new CustomEvent(preferencesSaved, { detail: { user: session.user.id, settings: saved } }));
      refreshNotifications();
    } catch { setError(true); }
    finally { setBusy(false); }
  }
  return <fieldset aria-busy={busy} className="vsl-prefs">
    <legend className="sr-only">Loại thông báo</legend>
    {(Object.keys(types) as Kind[]).map(k => <label key={k}>
      {types[k][0]}<input type="checkbox" role="switch" aria-disabled={busy} checked={settings[k]} onChange={() => void toggle(k)} />
    </label>)}
    <small>Tắt một loại sẽ xóa thông báo loại đó khỏi danh sách, vẫn giữ tin nhắn và lời mời.</small>
    {error && <p role="alert">Chưa lưu được. Hãy thử lại.</p>}
  </fieldset>;
}

export function NotificationSettings({ session }: { session: AuthSession }) {
  const [data, setData] = useState<Options>();
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    apiRequest<Feed>(path, { signal: controller.signal }).then(feed => {
      if (!controller.signal.aborted) setData(feed.settings);
    }).catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [attempt, session.user.id]);
  return <section className="account-card">
    <h2 className="flex items-center gap-2"><Bell size={19} />Thông báo</h2>
    {data ? <Preferences initial={data} session={session} /> : error ?
      <button onClick={() => setAttempt(v => v + 1)}>Tải lại cài đặt thông báo</button> : <p>Đang tải…</p>}
  </section>;
}

export function NotificationBell({ inCall = false }: { inCall?: boolean }) {
  const { data } = useAuthSession();
  return data ? <Inbox key={data.user.id} session={data} inCall={inCall} /> : null;
}

function Inbox({ session, inCall }: { session: AuthSession; inCall: boolean }) {
  const [feed, setFeed] = useState<Feed>();
  const [open, setOpen] = useState(false);
  const [settings, setSettings] = useState(false);
  const [error, setError] = useState(false);
  const [saving, setSaving] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const bell = useRef<HTMLButtonElement>(null);
  const pending = useRef<AbortController>();
  const navigate = useNavigate();
  const location = useLocation();
  const load = useCallback(async () => {
    if (document.hidden) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    try {
      const result = await apiRequest<Feed>(path, { signal: controller.signal });
      if (!controller.signal.aborted) { setFeed(result); setError(false); }
    } catch { if (!controller.signal.aborted) setError(true); }
    finally { if (pending.current === controller) pending.current = undefined; }
  }, []);
  useEffect(() => {
    void load();
    window.addEventListener(changed, load);
    document.addEventListener('visibilitychange', load);
    return () => {
      pending.current?.abort();
      window.removeEventListener(changed, load);
      document.removeEventListener('visibilitychange', load);
    };
  }, [load]);
  useEffect(() => {
    const refreshIfIdle = () => { if (!pending.current) void load(); };
    if (open) refreshIfIdle();
    const timer = window.setInterval(refreshIfIdle, open ? 10000 : 30000);
    return () => window.clearInterval(timer);
  }, [load, open]);
  useEffect(() => { setOpen(false); }, [location.key]);
  useEffect(() => {
    if (!open) return;
    function outside(e: Event) {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    }
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape') { setOpen(false); bell.current?.focus(); }
    }
    document.addEventListener('keydown', escape);
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    return () => {
      document.removeEventListener('keydown', escape);
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
    };
  }, [open]);
  const items = feed?.items ?? [];
  const unread = items.filter(item => !item.is_read).map(item => item.id);
  async function mark(ids: number[]) {
    if (!ids.length) return;
    setSaving(true);
    try {
      await apiRequest<void>(path + '/read', { method: 'POST', csrfToken: session.csrf_token, body: { ids } });
      pending.current?.abort();
      setFeed(old => old && ({ ...old, items: old.items.map(i => ids.includes(i.id) ? { ...i, is_read: true } : i) }));
    } catch { setError(true); }
    finally { setSaving(false); }
  }
  function visit(item: Item) {
    if (!item.is_read) void mark([item.id]);
    setOpen(false);
    if (item.room) navigate(roomPath(item.room.code));
    else navigate('/ban-be', { state: { friend: item.kind === 'request' ? null : item.actor_id } });
  }
  return <div className="vsl-bell" ref={box}>
    <button type="button" className="site-utility relative" ref={bell} aria-controls="vsl-inbox" aria-expanded={open}
      aria-label={`Thông báo, ${unread.length} chưa đọc`} onClick={() => { setSettings(false); setOpen(!open); }}>
      <Bell size={20} aria-hidden="true" />
      {unread.length > 0 && <span className="vsl-count">{unread.length}</span>}
    </button>
    <span role="status" className="sr-only">{unread.length ? `Bạn có ${unread.length} thông báo chưa đọc` : ''}</span>
    {open && <section id="vsl-inbox" aria-label="Thông báo">
      <div className="vsl-inbox-head">
        <h2>{settings ? 'Cài đặt thông báo' : 'Thông báo'}</h2>
        {!settings && !!unread.length && <button disabled={saving} onClick={() => void mark(unread)} aria-label="Đánh dấu tất cả đã đọc" title="Đánh dấu tất cả đã đọc"><CheckCheck size={20} /></button>}
        <button aria-label={settings ? 'Đóng cài đặt' : 'Cài đặt thông báo'} onClick={() => setSettings(!settings)}>{settings ? <X size={20} /> : <Settings size={19} />}</button>
      </div>
      {error && <p role="alert" className="p-3">Chưa cập nhật được. <button className="underline" onClick={() => void load()}>Thử lại</button></p>}
      {!feed ? !error && <p className="p-5">Đang tải…</p> : settings ?
        <Preferences session={session} initial={feed.settings} /> :
        !items.length ? <p className="p-6 text-center">Bạn chưa có thông báo.</p> :
        <ul>{items.map(item => {
          const [, text, Symbol] = types[item.kind];
          const room = item.room;
          const reason = room && (room.locked ? 'Phòng đã khóa' : room.count >= room.capacity ? 'Phòng đã đầy' : inCall ? 'Bạn đang trong cuộc gọi' : '');
          return <li key={item.id}>
            <button className="vsl-notice" data-unread={!item.is_read} disabled={!!reason} onClick={() => visit(item)}>
              <span className="vsl-notice-icon"><Symbol size={18} /></span>
              <span className="min-w-0"><strong>{item.name}</strong> {text}
                {room && <span className="block mt-1">{room.title} · {room.count}/{room.capacity} người</span>}
                <small>{new Date(item.created_at).toLocaleString('vi-VN', { hour:'2-digit', minute:'2-digit', day:'2-digit', month:'2-digit' })}
                  {!item.is_read && ' · Chưa đọc'}</small>
                <b>{reason || (room ? 'Tham gia ngay' : item.kind === 'request' ? 'Xem lời mời' : 'Mở tin nhắn')}</b>
              </span>
            </button>
          </li>;
        })}</ul>}
    </section>}
  </div>;
}
