import { useAuthSession } from '../../context/ThemeContext';
import { useState } from 'react';
import { SaveLoginLink } from '../learning/Progress';
import { apiRequest, useAdminResource, type AuthSession } from '../../services/adminApi';
import type { RoundResult } from './gameLogic';

type Result = Pick<RoundResult, 'mode' | 'score' | 'correct' | 'mistakes' | 'seconds'>;
type Pending = { id: string; result: Result };
const pendingKey = 'vsl-pending-review';
const names = { blocks: 'Khối hộp', match: 'Ghép thẻ', blast: 'Blast' };

function readPending(): Pending | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(pendingKey) ?? 'null');
    if (!value || typeof value.id !== 'string' || !value.result
      || !Object.prototype.hasOwnProperty.call(names, value.result.mode)
      || !['score', 'correct', 'mistakes', 'seconds'].every(key => Number.isSafeInteger(value.result[key]) && value.result[key] >= 0)) return null;
    return value;
  } catch { return null; }
}

export function ReviewResultSave({ result }: { result: RoundResult }) {
  const { data: session, loading } = useAuthSession();
  const [round] = useState<Pending>(() => ({
    id: crypto.randomUUID(),
    result: { mode: result.mode, score: result.score, correct: result.correct, mistakes: result.mistakes, seconds: Math.floor(result.seconds) },
  }));
  if (session) return <SaveResult key={session.user.id} round={round} session={session} />;
  if (loading) return null;
  return <div className="mt-4">
    <SaveLoginLink destination="/on-tap" onContinue={() => {
      try { sessionStorage.setItem(pendingKey, JSON.stringify(round)); } catch { /* Login remains available. */ }
    }}>Đăng nhập để lưu kết quả</SaveLoginLink>
  </div>;
}

function SaveResult({ round, session, onSaved }: { round: Pending; session: AuthSession; onSaved?: () => void }) {
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');
  async function save() {
    setSaving(true);
    setError('');
    try {
      await apiRequest(`/learning/review-results/${round.id}`, { method: 'PUT', csrfToken: session.csrf_token, body: round.result });
      setSaved(true);
      onSaved?.();
    } catch (err) { setError(err instanceof Error ? err.message : 'Không thể lưu kết quả.'); }
    finally { setSaving(false); }
  }
  return <div className="mt-3">
    {saved ? <p role="status">Đã lưu kết quả vào tài khoản.</p> :
      <button type="button" className="review-button" disabled={saving} onClick={() => void save()}>
        {saving ? 'Đang lưu…' : 'Lưu kết quả'}
      </button>}
    {error && <p role="alert" className="mt-2 text-error">{error}</p>}
  </div>;
}

export function ReviewHistory() {
  const { data: session } = useAuthSession();
  return session ? <AccountReviewHistory key={session.user.id} session={session} /> : null;
}

function AccountReviewHistory({ session }: { session: AuthSession }) {
  const [pending, setPending] = useState(readPending);
  const [notice, setNotice] = useState('');
  const { data, error, refresh } = useAdminResource<Result[]>('/learning/review-results');
  return <section className="review-session" aria-label="Kết quả đã lưu">
    <h2>Kết quả đã lưu</h2>
    {pending && <div className="space-y-2">
      <p>Lượt chơi vừa hoàn thành · {names[pending.result.mode]} · {pending.result.score} điểm</p>
      <SaveResult round={pending} session={session} onSaved={() => {
        try { sessionStorage.removeItem(pendingKey); } catch { /* Repeat saves are idempotent. */ }
        setPending(null);
        setNotice('Đã lưu kết quả vào tài khoản.');
        refresh();
      }} />
    </div>}
    {notice && <p role="status">{notice}</p>}
    {error ? <div><p role="alert">Không tải được kết quả đã lưu.</p><button className="review-button review-button--quiet" onClick={refresh}>Thử lại</button></div>
      : data ? data.length ? <ul className="space-y-2">
        {data.map((item, index) => <li key={index}>{names[item.mode]} · {item.score} điểm · {item.correct} đúng, {item.mistakes} sai hoặc bỏ lỡ</li>)}
      </ul> : <p>Chưa có lượt chơi nào được lưu.</p> : <p role="status">Đang tải kết quả…</p>}
  </section>;
}
