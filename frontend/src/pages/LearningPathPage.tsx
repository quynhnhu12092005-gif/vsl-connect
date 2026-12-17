import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { EmptyState, LoadState } from '../components/ui/EmptyState';
import { Icon } from '../components/ui/Icon';
import { ThemeIcon } from '../components/ui/ThemeIcon';
import { Pagination } from '../components/ui/Pagination';
import { collectSuggestions, SearchAutocomplete } from '../components/ui/SearchAutocomplete';
import { type Course, useApi, useDebouncedSearch } from '../services/api';
import { useAdminResource, type AuthSession } from '../services/adminApi';
import { ProgressSummary, SaveLoginLink } from '../features/learning/Progress';
import './learning.css';

const PAGE_SIZE = 20;
const firstPage = `/api/v1/courses?limit=${PAGE_SIZE}&offset=0`;

const courseIcons = ['school', 'forum', 'menu_book', 'layers', 'videocam', 'handshake'];
const sideNavigation = [
  { icon: 'home', label: 'Tổng quan', target: 'learning-overview' },
  { icon: 'school', label: 'Khóa học', target: 'course-list' },
  { icon: 'bar_chart', label: 'Tiến độ', target: 'learning-progress' },
];

function scrollToSection(target: string) {
  document.getElementById(target)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

export function LearningPathPage() {
  const navigate = useNavigate();
  const { data: session, loading: checkingSession } = useAdminResource<AuthSession>('/auth/me');
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState('');
  const [difficulty, setDifficulty] = useState('');
  const query = useDebouncedSearch(search);
  const isFirstPage = !query && !difficulty && offset === 0;
  const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
  if (query) params.set('q', query);
  if (difficulty) params.set('difficulty', difficulty);
  const initial = useApi<Course[]>(firstPage);
  const results = useApi<Course[]>(isFirstPage ? null : `/api/v1/courses?${params}`);
  const { data: courses, loading, error, retry } = isFirstPage ? initial : results;
  const levels = useMemo(() => [...new Set((initial.data ?? []).map(course => course.difficulty).filter(Boolean))], [initial.data]);
  const visibleCourses = courses ?? [];
  const availableCourses = (initial.data ?? []).filter(course => !difficulty || course.difficulty === difficulty);
  const suggestions = collectSuggestions(search, availableCourses, query === search.trim() ? visibleCourses : [],
    course => `${course.title} ${course.description} ${course.difficulty}`)
    .map(course => ({ id: course.slug, label: course.title, detail: course.difficulty }));

  return (
    <div id="learning-overview" className="learning-page overflow-hidden bg-surface-card pb-14 dark:bg-slate-950 sm:pb-18">
      <section className="feature-page-banner relative overflow-hidden border-b border-emerald-100 bg-gradient-to-r from-emerald-50 via-white to-teal-50 dark:border-emerald-400/10 dark:from-emerald-950/45 dark:via-slate-950 dark:to-teal-950/35">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -right-20 bottom-[-7rem] h-52 w-[46rem] rounded-[50%] bg-emerald-200/70 blur-2xl dark:bg-emerald-400/10" />
          <div className="absolute right-[15%] top-[-12rem] h-64 w-64 rounded-full bg-teal-100/80 blur-3xl dark:bg-teal-400/5" />
        </div>
        <div className="feature-banner-content feature-banner-heading relative mx-auto flex min-h-[132px] max-w-[1440px] items-center gap-5 px-5 py-8 sm:px-8 lg:px-12 xl:px-16">
          <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700 shadow-[0_10px_20px_-17px_rgba(5,150,105,0.75)] dark:bg-emerald-400/10 dark:text-emerald-300"><ThemeIcon name="assignment_turned_in" className="text-[32px]" /></span>
          <div><p className="text-xs font-bold uppercase tracking-[0.12em] text-emerald-700 dark:text-emerald-300">Học tập có định hướng</p><h1 className="mt-1.5 text-3xl font-semibold tracking-[0.01em] text-slate-950 dark:text-white sm:text-4xl">Lộ trình học tập</h1></div>
        </div>
      </section>

      <div className="feature-workspace mx-auto grid max-w-[1440px] gap-8 px-5 py-8 sm:px-8 lg:grid-cols-[242px_minmax(0,1fr)] lg:px-12 lg:py-10 xl:px-16">
        <aside className="lg:sticky lg:top-24 lg:h-fit">
          <nav aria-label="Điều hướng lộ trình" className="grid grid-cols-3 gap-2 border-b border-slate-200 pb-4 dark:border-slate-800 lg:block lg:rounded-xl lg:border lg:border-slate-200 lg:bg-surface-card lg:p-3 lg:shadow-[0_14px_28px_-24px_rgba(15,23,42,0.5)] dark:lg:border-slate-800 dark:lg:bg-slate-900">
            {sideNavigation.map((item, index) => <button key={item.target} type="button" aria-label={item.label} onClick={() => scrollToSection(item.target)} className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 lg:mb-1 lg:w-full lg:justify-start ${index === 0 ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-400/10 dark:text-emerald-300' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-950 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white'}`}><Icon name={item.icon} className="text-[20px]" /><span className="hidden sm:inline lg:inline">{item.label}</span></button>)}
          </nav>
        </aside>

        <main className="min-w-0">
          <section id="course-list" className="scroll-mt-28" aria-labelledby="course-list-title">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div><p className="text-sm font-bold text-emerald-700 dark:text-emerald-300">Học theo từng bước</p><h2 id="course-list-title" className="mt-1 text-3xl font-semibold tracking-[0.01em] text-slate-950 dark:text-white">Danh sách khóa học</h2></div>
              <div className="learning-filters flex w-full gap-2 sm:w-auto">
                <SearchAutocomplete
                  value={search}
                  onChange={(value) => { setSearch(value); setOffset(0); }}
                  onSelect={({ id }) => navigate(`/lo-trinh-hoc-tap/${encodeURIComponent(id)}`)}
                  suggestions={suggestions}
                  label="Tìm khóa học"
                  placeholder="Tìm khóa học..."
                  className="learning-search flex min-h-11 min-w-0 flex-1 items-center gap-2 rounded-xl border border-outline-variant bg-surface-card px-3 shadow-sm focus-within:ring-2 focus-within:ring-primary dark:bg-slate-900 sm:w-72"
                  inputClassName="min-w-0 flex-1 bg-transparent text-sm text-on-surface focus:outline-none"
                  leading={<Icon name="search" className="text-[20px] text-on-surface-variant" />}
                />
                <label className="relative inline-flex min-h-11 items-center rounded-xl border border-slate-200 bg-surface-card text-slate-600 shadow-sm dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"><Icon name="filter_list" className="pointer-events-none ml-3 text-[20px]" /><select aria-label="Lọc theo trình độ" value={difficulty} onChange={(event) => { setDifficulty(event.target.value); setOffset(0); }} className="h-full max-w-28 appearance-none bg-transparent py-2 pl-2 pr-8 text-sm font-semibold focus:outline-none"><option value="">Tất cả</option>{levels.map((level) => <option key={level} value={level}>{level}</option>)}</select><Icon name="keyboard_arrow_down" className="pointer-events-none absolute right-2 text-[18px]" /></label>
              </div>
            </div>

            <div className="mt-6">
              {loading || error ? <LoadState loading={loading} retry={retry} /> : visibleCourses.length > 0 ? <div className="feature-result-grid grid gap-4 md:grid-cols-2 xl:grid-cols-3">{visibleCourses.map((course, index) => <Link key={course.id} to={`/lo-trinh-hoc-tap/${encodeURIComponent(course.slug)}`} className="group relative flex min-h-[170px] flex-col overflow-hidden rounded-xl border border-slate-200 bg-surface-card p-5 shadow-[0_12px_26px_-23px_rgba(15,23,42,0.4)] transition duration-200 hover:-translate-y-1 hover:border-emerald-300 hover:shadow-[0_18px_32px_-23px_rgba(5,150,105,0.42)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-emerald-500/40"><span aria-hidden="true" className="absolute -bottom-16 -right-14 h-40 w-48 rounded-[50%] bg-emerald-100/70 dark:bg-emerald-400/[0.07]" /><span className="relative flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-400/10 dark:text-emerald-300"><Icon name={courseIcons[(offset + index) % courseIcons.length]} className="text-[27px]" /></span><span className="relative mt-auto flex items-end justify-between gap-3 pt-5"><span><h3 className="text-xl font-semibold leading-snug text-slate-950 dark:text-white">{course.title}</h3><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{course.description || course.difficulty}</p></span><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 transition group-hover:bg-emerald-600 group-hover:text-white dark:bg-emerald-400/10 dark:text-emerald-300"><Icon name="arrow_forward" className="text-[21px]" /></span></span></Link>)}</div> : <EmptyState icon="manage_search" title="Không tìm thấy khóa học" description="Thử thay đổi từ khóa hoặc bộ lọc để xem thêm khóa học." />}
              {!loading && !error && courses && <Pagination offset={offset} pageSize={PAGE_SIZE} count={courses.length} onChange={setOffset} />}
            </div>
          </section>

          <section id="learning-progress" className="mt-9 scroll-mt-28 rounded-xl border border-slate-200 bg-surface-card p-5 shadow-[0_14px_28px_-24px_rgba(15,23,42,0.45)] dark:border-slate-800 dark:bg-slate-900 sm:p-6" aria-labelledby="learning-progress-title">
            <h2 id="learning-progress-title" className="mb-3 text-xl font-semibold">Tiến độ học tập</h2>
            {session ? <ProgressSummary key={session.user.id} />
              : checkingSession ? <p role="status">Đang kiểm tra phiên đăng nhập…</p>
              : <div className="space-y-3">
                <p className="text-sm text-on-surface-variant">Bạn có thể xem bài học ngay. Đăng nhập để ghi lại các bài đã hoàn thành.</p>
                <SaveLoginLink destination="/lo-trinh-hoc-tap#learning-progress">Đăng nhập để lưu tiến độ</SaveLoginLink>
              </div>}
          </section>
        </main>
      </div>
    </div>
  );
}
