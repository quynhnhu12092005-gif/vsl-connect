import { refreshNotifications } from '../notifications/Notifications';
import { useAuthSession } from '../../context/ThemeContext';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { UserAvatar } from '../../components/common/UserAvatar';
import { Icon } from '../../components/ui/Icon';
import { ApiError, apiRequest, useAdminResource, type AuthSession } from '../../services/adminApi';

type Contact = { id: number; display_name: string; avatar_url: string | null };
type Contacts = { friends: Contact[]; incoming: Contact[]; outgoing: Contact[]; blocked: Contact[] };
type Message = { id: number; own: boolean; kind: 'text' | 'review'; body: string };
type MessagePage = { items: Message[]; has_more: boolean };

const button = 'rounded-xl border border-outline-variant px-3 py-2 text-label-md hover:bg-surface-container disabled:opacity-50';
const primary = 'rounded-xl bg-primary px-4 py-2 text-label-md text-on-primary disabled:opacity-50';
const panel = 'min-w-0 rounded-2xl border border-outline-variant bg-surface-container-lowest p-4 sm:p-5';

function ContactName({ contact }: { contact: Contact }) {
  return <span className="flex min-w-0 items-center gap-2">
    <UserAvatar name={contact.display_name} src={contact.avatar_url} className="h-8 w-8 shrink-0 text-xs" />
    <span className="break-words [overflow-wrap:anywhere]">{contact.display_name}</span>
  </span>;
}

function Conversation({ contact, session }: { contact: Contact; session: AuthSession }) {
  const path = `/friends/${contact.id}/messages`;
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [more, setMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [refreshError, setRefreshError] = useState('');
  const [unavailable, setUnavailable] = useState(false);
  const newest = useRef<number | null>(null);
  const conversation = useRef<HTMLDivElement>(null);
  const keepAtEnd = useRef(true);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        do {
          const first = newest.current === null;
          const query = first ? '' : `?after=${newest.current}`;
          const result = await apiRequest<MessagePage>(path + query, { signal: controller.signal });
          if (controller.signal.aborted) return;
          if (first) setMore(result.has_more);
          if (result.items.length) {
            newest.current = result.items[result.items.length - 1].id;
            setMessages(previous => [...previous, ...result.items]);
          } else if (first) newest.current = 0;
          if (first || !result.has_more) break;
        } while (!controller.signal.aborted);
        setRefreshError('');
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) {
          setMessages([]);
          setUnavailable(true);
          return;
        }
        setRefreshError('Chưa cập nhật được tin nhắn. Đang thử lại…');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
      if (!controller.signal.aborted) timer = setTimeout(() => void refresh(), 3500);
    }
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [path]);

  useEffect(() => {
    if (conversation.current && keepAtEnd.current) conversation.current.scrollTop = conversation.current.scrollHeight;
  }, [messages]);

  async function send(event: FormEvent, kind: Message['kind']) {
    event.preventDefault();
    if (busy || unavailable || (kind === 'text' && !draft.trim())) return;
    setBusy(true);
    setError('');
    try {
      await apiRequest<Message>(path, { method: 'POST', csrfToken: session.csrf_token,
        body: { kind, body: kind === 'text' ? draft : '' } });
      if (kind === 'text') setDraft('');
      keepAtEnd.current = true;
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Không gửi được tin nhắn.');
    } finally { setBusy(false); }
  }

  async function older() {
    if (busy || !messages.length) return;
    setBusy(true);
    setError('');
    keepAtEnd.current = false;
    try {
      const result = await apiRequest<MessagePage>(`${path}?before=${messages[0].id}`);
      setMessages(previous => [...result.items, ...previous]);
      setMore(result.has_more);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Không tải được tin nhắn cũ.');
    } finally { setBusy(false); }
  }

  if (unavailable) return <p className="text-body-sm" role="status">Cuộc trò chuyện không còn khả dụng.</p>;

  return <section id="friend-conversation" className={panel} aria-label={`Trò chuyện với ${contact.display_name}`}>
    <h2 className="mb-3 text-headline-sm"><ContactName contact={contact} /></h2>
    {more && <button type="button" className={button} disabled={busy} onClick={() => void older()}>Xem tin nhắn cũ hơn</button>}
    <div ref={conversation} className="mt-3 min-h-40 max-h-[45vh] overflow-auto rounded-xl bg-surface-container-low p-3"
      onScroll={() => {
        const box = conversation.current;
        if (box) keepAtEnd.current = box.scrollHeight - box.scrollTop - box.clientHeight < 24;
      }}>
      {loading ? <p role="status">Đang tải tin nhắn…</p> : !messages.length && !refreshError && <p>Hai bạn chưa có tin nhắn.</p>}
      <ul aria-label="Tin nhắn" className="flex flex-col gap-2 text-body-sm">
        {messages.map(message => <li key={message.id} className={`max-w-[88%] whitespace-pre-wrap break-words rounded-xl px-3 py-2 [overflow-wrap:anywhere] ${message.own ? 'self-end bg-secondary-container text-on-secondary-container' : 'self-start bg-surface-container-lowest'}`}>
          <span className="sr-only">{message.own ? 'Bạn gửi' : `${contact.display_name} gửi`}</span>
          {message.kind === 'review' ? <Link to="/on-tap" className="font-semibold underline underline-offset-2">Mở trang Ôn tập</Link> : message.body}
        </li>)}
      </ul>
    </div>
    {refreshError && <p role="status" className="mt-2 text-body-sm">{refreshError}</p>}
    {error && <p role="alert" className="mt-2 text-body-sm text-error">{error}</p>}
    <form className="mt-3 grid gap-2" onSubmit={event => void send(event, 'text')}>
      <label className="grid gap-1 text-label-md">Tin nhắn
        <textarea rows={2} maxLength={2000} value={draft} onChange={event => setDraft(event.target.value)}
          className="w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2 text-body-md" />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        <button type="submit" className={primary} disabled={busy || !draft.trim()}>Gửi tin nhắn</button>
        <button type="button" className={button} disabled={busy} onClick={event => void send(event, 'review')}>Gửi link ôn tập</button>
      </div>
    </form>
  </section>;
}

function FriendWorkspace({ session }: { session: AuthSession }) {
  const { data, loading, error, refresh } = useAdminResource<Contacts>('/friends');
  const location = useLocation();
  const [selected, setSelected] = useState<number>();
  const previousKey = useRef(location.key);
  useEffect(() => {
    const friend = location.state?.friend;
    setSelected(typeof friend === 'number' ? friend : undefined);
    if (previousKey.current !== location.key && friend !== undefined) refresh();
    previousKey.current = location.key;
  }, [location.key, refresh]);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [actionError, setActionError] = useState('');
  const active = data?.friends.find(friend => friend.id === selected);
  useEffect(() => {
    if (active) document.getElementById("friend-conversation")?.scrollIntoView({ block: "nearest" });
  }, [active?.id]);

  useEffect(() => {
    // A refresh cancels the current request. Wait for it to settle first.
    if (loading) return;
    const whenVisible = () => { if (!document.hidden) refresh(); };
    const timer = window.setTimeout(whenVisible, 6000);
    document.addEventListener('visibilitychange', whenVisible);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', whenVisible);
    };
  }, [loading, refresh]);

  async function update(contact: Contact, action: 'accept' | 'decline' | 'cancel' | 'block' | 'unblock') {
    if (busy) return;
    if (action === 'block' && !window.confirm(`Chặn ${contact.display_name}? Hai bạn sẽ không thể gửi lời mời hoặc nhắn tin cho nhau.`)) return;
    setBusy(true);
    setActionError('');
    setNotice('');
    try {
      const isBlock = action === 'block' || action === 'unblock';
      await apiRequest<void>(`/friends/${contact.id}/${isBlock ? 'block' : 'decision'}`, {
        method: action === 'unblock' ? 'DELETE' : 'POST', csrfToken: session.csrf_token,
        body: isBlock ? undefined : { action },
      });
      refreshNotifications();
      if (action === 'block') setSelected(previous => previous === contact.id ? undefined : previous);
      setNotice({ accept: 'Đã kết bạn.', decline: 'Đã từ chối lời mời.', cancel: 'Đã hủy lời mời.',
        block: 'Đã chặn liên hệ.', unblock: 'Đã bỏ chặn liên hệ.' }[action]);
      refresh();
    } catch (failure) {
      setActionError(failure instanceof Error ? failure.message : 'Không thể cập nhật liên hệ.');
    } finally { setBusy(false); }
  }

  return <>
    {loading && !data && <p role="status">Đang tải danh sách bạn bè…</p>}
    {(actionError || error) && <p role="alert" className="text-body-sm text-error">{actionError || error}</p>}
    {notice && <p role="status" className="text-body-sm">{notice}</p>}
    {data && <div className="grid items-start gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
      <div className="grid gap-4">
        <section className={panel}>
          <h2 className="mb-3 text-headline-sm">Lời mời kết bạn</h2>
          {!data.incoming.length && !data.outgoing.length && <p className="text-body-sm">Chưa có lời mời.</p>}
          <ul className="grid gap-3">
            {data.incoming.map(person => <li key={person.id} className="grid gap-2">
              <ContactName contact={person} />
              <div className="flex flex-wrap gap-2">
                <button type="button" className={primary} disabled={busy} onClick={() => void update(person, 'accept')}>Chấp nhận</button>
                <button type="button" className={button} disabled={busy} onClick={() => void update(person, 'decline')}>Từ chối</button>
                <button type="button" className={button} disabled={busy} onClick={() => void update(person, 'block')}>Chặn</button>
              </div>
            </li>)}
            {data.outgoing.map(person => <li key={person.id} className="grid gap-2">
              <ContactName contact={person} />
              <small>Đang chờ phản hồi</small>
              <div className="flex flex-wrap gap-2">
                <button type="button" className={button} disabled={busy} onClick={() => void update(person, 'cancel')}>Hủy lời mời</button>
                <button type="button" className={button} disabled={busy} onClick={() => void update(person, 'block')}>Chặn</button>
              </div>
            </li>)}
          </ul>
        </section>
        <section className={panel}>
          <h2 className="mb-3 text-headline-sm">Danh sách bạn bè</h2>
          {!data.friends.length && <p className="text-body-sm">Bạn có thể gửi lời mời cho người cùng phòng gọi video.</p>}
          <ul className="grid gap-2">
            {data.friends.map(person => <li key={person.id} className="flex flex-wrap items-center gap-2">
              <button type="button" className={`${button} min-w-0 flex-1 text-left aria-pressed:bg-secondary-container aria-pressed:text-on-secondary-container`}
                aria-pressed={selected === person.id} onClick={() => setSelected(person.id)}><ContactName contact={person} /></button>
              <button type="button" className={button} aria-label={`Chặn ${person.display_name}`} disabled={busy} onClick={() => void update(person, 'block')}>Chặn</button>
            </li>)}
          </ul>
        </section>
        {data.blocked.length > 0 && <section className={panel}>
          <h2 className="mb-3 text-headline-sm">Đã chặn</h2>
          <ul className="grid gap-2">
            {data.blocked.map(person => <li key={person.id} className="flex flex-wrap items-center justify-between gap-2">
              <ContactName contact={person} /><button type="button" className={button} disabled={busy} onClick={() => void update(person, 'unblock')}>Bỏ chặn</button>
            </li>)}
          </ul>
        </section>}
      </div>
      {active ? <Conversation key={active.id} contact={active} session={session} /> :
        <section className={panel}><h2 className="mb-2 text-headline-sm">Tin nhắn riêng</h2><p className="text-body-sm">Chọn một người bạn để mở cuộc trò chuyện.</p></section>}
    </div>}
  </>;
}

export function FriendsPage() {
  const { data: session, loading, error, refresh } = useAuthSession();
  return <div className="mx-auto grid max-w-[1120px] gap-4 px-4 py-8 sm:px-6">
    <h1 className="flex items-center gap-2 text-headline-lg"><Icon name="group" />Bạn bè</h1>
    {session ? <FriendWorkspace key={session.user.id} session={session} /> : loading ?
      <p role="status">Đang kiểm tra tài khoản…</p> : error === 'Bạn cần đăng nhập để tiếp tục.' ?
      <Link to="/dang-nhap" className={`${primary} justify-self-start`}>Đăng nhập để mở mục Bạn bè</Link> :
      <div className="flex flex-wrap items-center gap-2"><Link to="/dang-nhap" className={primary}>Đăng nhập</Link>
        {error && <button type="button" onClick={refresh} className={button}>Kiểm tra lại phiên</button>}</div>}
  </div>;
}
