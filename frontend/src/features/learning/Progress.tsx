import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest, useAdminResource } from '../../services/adminApi';

export type Progress = { completed_lesson_ids: number[]; total_lessons: number };

const actionClass = 'inline-flex min-h-11 items-center rounded-lg border border-outline px-3 py-2 text-sm font-semibold text-on-surface hover:bg-surface-elevated focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2';

export function SaveLoginLink({ destination, children, onContinue }: { destination: string; children: string; onContinue?: () => void }) {
  return <Link className={actionClass} to="/dang-nhap" onClick={() => {
    try {
      sessionStorage.setItem('vsl-learning-return', destination);
      sessionStorage.removeItem('vsl-room-return');
    } catch { /* Login is still available. */ }
    onContinue?.();
  }}>{children}</Link>;
}

export function takeLearningReturn() {
  try {
    const value = sessionStorage.getItem('vsl-learning-return');
    sessionStorage.removeItem('vsl-learning-return');
    return value && /^\/(?:on-tap|lo-trinh-hoc-tap(?:\/[\w%.-]+)?)(?:#(?:learning-progress|lesson-\d+-\d+))?$/.test(value)
      && !value.includes('..') ? value : null;
  } catch { return null; }
}

export function LessonCompletion({ lessonId, completed, csrf, onSaved }: {
  lessonId: number; completed: boolean; csrf: string; onSaved: () => void;
}) {
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');
  async function save() {
    setSaving(true);
    setError('');
    try {
      await apiRequest(`/learning/lessons/${lessonId}/completion`, { method: 'PUT', csrfToken: csrf });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể lưu tiến độ.');
    } finally { setSaving(false); }
  }
  return <div className="mt-3">
    {completed || saved ? <p role="status" className="text-sm font-semibold text-on-surface">Đã hoàn thành</p>
      : <button className={actionClass} type="button" disabled={saving} onClick={() => void save()}>
        {saving ? 'Đang lưu…' : 'Đánh dấu hoàn thành'}
      </button>}
    {error && <p role="alert" className="mt-2 text-sm text-error">{error}</p>}
  </div>;
}

export function ProgressSummary() {
  const { data, error, refresh } = useAdminResource<Progress>('/learning/progress');
  if (error) return <div><p role="alert">Không tải được tiến độ.</p><button className={actionClass} onClick={refresh}>Thử lại</button></div>;
  if (!data) return <p role="status">Đang tải tiến độ…</p>;
  return <div className="space-y-2">
    <p className="text-sm text-on-surface-variant">{data.completed_lesson_ids.length}/{data.total_lessons} bài học đã hoàn thành</p>
    <progress className="h-3 w-full accent-primary" aria-label="Tiến độ học tập"
      value={data.completed_lesson_ids.length} max={Math.max(1, data.total_lessons)} />
  </div>;
}
