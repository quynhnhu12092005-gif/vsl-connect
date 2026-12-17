import { useState } from 'react';
import { EmptyState, LoadState } from '../components/ui/EmptyState';
import { FeaturePageBanner } from '../components/ui/FeaturePageBanner';
import { Icon } from '../components/ui/Icon';
import { Pagination } from '../components/ui/Pagination';
import { collectSuggestions, SearchAutocomplete } from '../components/ui/SearchAutocomplete';
import { type Sign, useApi, useDebouncedSearch } from '../services/api';
import './dictionary.css';

const PAGE_SIZE = 20;

function signListUrl(params: URLSearchParams, topic: string) {
  if (topic) params.set('topic', topic);
  return `/api/v1/signs?${params}`;
}

export function DictionaryPage() {
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [topic, setTopic] = useState('');
  const { data: topics, loading: loadingTopics, error: topicError, retry: retryTopics } = useApi<string[]>('/api/v1/signs/topics');
  const firstPage = useApi<Sign[]>(signListUrl(new URLSearchParams({ limit: String(PAGE_SIZE), offset: '0' }), topic));
  const useFirstPage = selectedId === null && !query && offset === 0;
  const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
  if (query) params.set('q', query);
  const results = useApi<Sign[]>(selectedId === null && !useFirstPage ? signListUrl(params, topic) : null);
  const selected = useApi<Sign>(selectedId === null ? null : `/api/v1/signs/${selectedId}`);
  const page = useFirstPage ? firstPage : results;
  const { loading, error, retry } = selectedId === null ? page : selected;
  const signs = selectedId === null ? page.data : selected.data ? [selected.data] : null;
  const suggestionQuery = useDebouncedSearch(input);
  const showPageMatches = suggestionQuery === query && offset === 0;
  const suggestionParams = new URLSearchParams({ limit: '6', q: suggestionQuery });
  const { data: matches } = useApi<Sign[]>(suggestionQuery && suggestionQuery === input.trim() && !showPageMatches
    ? signListUrl(suggestionParams, topic)
    : null);
  const remoteMatches = suggestionQuery === input.trim() ? (showPageMatches ? signs : matches) : null;
  const suggestions = collectSuggestions(input, [...(firstPage.data ?? []), ...(signs ?? [])], remoteMatches ?? [],
    sign => `${sign.label} ${sign.topic} ${sign.region}`);
  const categories = ['', ...(topics ?? [])];

  function searchFor(value: string, signId: number | null = null) {
    setInput(value);
    setQuery(value.trim());
    setOffset(0);
    setSelectedId(signId);
  }

  function chooseTopic(value: string) {
    if (value === topic) return;
    setTopic(value);
    searchFor(selectedId !== null && input === query ? '' : input);
  }

  return (
    <div className="dictionary-page overflow-hidden bg-surface-card pb-14 dark:bg-slate-950 sm:pb-18">
      <FeaturePageBanner eyebrow="Tra cứu ký hiệu" title="Từ điển ký hiệu" description="Khám phá và ghi nhớ từ vựng bằng video minh họa trực quan." icon="auto_stories" />
      <div className="feature-workspace mx-auto grid max-w-[1440px] gap-8 px-5 py-8 sm:px-8 lg:grid-cols-[242px_minmax(0,1fr)] lg:px-12 lg:py-10 xl:px-16">
        <aside className="lg:sticky lg:top-24 lg:h-fit">
          <div className="rounded-xl border border-slate-200 bg-surface-card p-4 shadow-[0_14px_28px_-24px_rgba(15,23,42,0.5)] dark:border-slate-800 dark:bg-slate-900">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-400/10 dark:text-emerald-300"><Icon name="manage_search" className="text-[23px]" /></span>
            <h2 className="mt-4 text-lg font-semibold text-slate-950 dark:text-white">Tìm ký hiệu</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600 dark:text-slate-300">Tìm theo từ khóa, chủ đề hoặc vùng miền.</p>
            <button type="button" onClick={() => searchFor('')} className="mt-4 inline-flex min-h-10 items-center gap-2 rounded-lg px-2 text-sm font-bold text-emerald-700 transition hover:bg-emerald-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2 dark:text-emerald-300 dark:hover:bg-emerald-400/10"><Icon name="restart_alt" className="text-[18px]" />Xóa tìm kiếm</button>
          </div>
        </aside>
        <main className="min-w-0">
          <div className="mb-4 max-w-3xl">
            <h2 id="dictionary-topic-label" className="mb-2 text-label-md text-on-surface">Danh mục chủ đề</h2>
            {loadingTopics ? <p role="status" className="text-body-sm text-on-surface-variant">Đang tải chủ đề…</p>
              : topicError ? <p className="text-body-sm text-on-surface-variant">Chưa tải được chủ đề. <button type="button" onClick={retryTopics} className="font-semibold text-primary underline">Thử lại</button></p>
              : <>
                <select aria-labelledby="dictionary-topic-label" value={topic} onChange={event => chooseTopic(event.target.value)}
                  className="min-h-11 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 text-body-md text-on-surface focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary sm:hidden">
                  {categories.map(category => <option key={category} value={category}>{category || 'Tất cả'}</option>)}
                </select>
                <div role="group" aria-labelledby="dictionary-topic-label" className="hidden gap-2 overflow-x-auto p-1 sm:flex">
                  {categories.map(category => <button key={category} type="button" aria-pressed={topic === category}
                    onClick={() => chooseTopic(category)}
                    className={`min-h-11 shrink-0 whitespace-nowrap rounded-lg px-4 text-label-md ring-1 ring-inset ring-outline-variant focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary ${topic === category ? 'bg-secondary-container text-on-secondary-container' : 'bg-surface-container-lowest text-on-surface hover:bg-surface-container-low'}`}>
                    {category || 'Tất cả'}
                  </button>)}
                </div>
              </>}
          </div>
          <form onSubmit={(event) => { event.preventDefault(); searchFor(input); }}>
            <SearchAutocomplete
              value={input}
              onChange={setInput}
              onSelect={({ id, label }) => searchFor(label, Number(id))}
              suggestions={suggestions.slice(0, 6).map(sign => ({ id: sign.id, label: sign.label, detail: [sign.topic, sign.region].filter(Boolean).join(' · ') }))}
              label="Tìm ký hiệu"
              placeholder="Nhập từ hoặc chủ đề cần tìm..."
              className="dictionary-search flex max-w-3xl items-center gap-2 rounded-xl border border-slate-200 bg-surface-card p-2 shadow-[0_10px_24px_-22px_rgba(15,23,42,0.4)] focus-within:ring-2 focus-within:ring-primary dark:border-slate-800 dark:bg-slate-900"
              inputClassName="min-w-0 flex-1 bg-transparent px-2 py-2.5 text-base text-slate-900 placeholder:text-on-surface-variant focus:outline-none dark:text-white"
              leading={<Icon name="search" className="ml-2 text-[22px] text-emerald-700 dark:text-emerald-300" />}
              trailing={<button type="submit" className="inline-flex min-h-11 items-center justify-center rounded-lg bg-emerald-700 px-4 text-sm font-bold text-white transition hover:bg-emerald-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2">Tìm kiếm</button>}
            />
          </form>
          <section className="mt-8" aria-labelledby="sign-list-title"><div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div><p className="text-sm font-bold text-emerald-700 dark:text-emerald-300">Kho từ vựng</p><h2 id="sign-list-title" className="mt-1 text-3xl font-semibold tracking-[0.01em] text-slate-950 dark:text-white">{query ? `Kết quả cho “${query}”` : 'Khám phá ký hiệu'}</h2></div>{signs && signs.length > 0 && <span role="status" className="text-sm text-slate-500 dark:text-slate-400">{signs.length} kết quả</span>}</div>
            {loading || error ? <LoadState loading={loading} retry={retry} /> : signs && signs.length > 0 ? <div className="feature-result-grid grid items-start gap-4 sm:grid-cols-2 xl:grid-cols-3">{signs.map((sign) => <article key={sign.id} className="overflow-hidden rounded-xl border border-slate-200 bg-surface-card p-5 shadow-[0_10px_24px_-22px_rgba(15,23,42,0.4)] dark:border-slate-800 dark:bg-slate-900 sm:p-6"><div className="flex items-start justify-between gap-3"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-400/10 dark:text-emerald-300"><Icon name="sign_language" className="text-[23px]" /></span><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">{sign.region}</span></div><h3 className="mt-5 text-xl font-semibold text-slate-950 dark:text-white">{sign.label}</h3><p className="mt-1 text-sm font-bold text-emerald-700 dark:text-emerald-300">{sign.topic}</p>{sign.description && <p className="mt-3 text-sm leading-6 text-slate-600 dark:text-slate-300">{sign.description}</p>}{sign.video_url && <video controls playsInline preload="none" className="mt-5 w-full rounded-lg bg-slate-950" src={sign.video_url} aria-label={`Video ký hiệu ${sign.label}`} />}</article>)}</div> : <EmptyState icon="manage_search" title={query ? 'Không tìm thấy ký hiệu' : offset ? 'Không còn ký hiệu' : 'Chưa có ký hiệu'} description={query ? 'Thử tìm bằng từ khóa khác.' : 'Các ký hiệu sẽ xuất hiện tại đây khi được xuất bản.'} />}
            {selectedId === null && !loading && !error && signs && <Pagination offset={offset} pageSize={PAGE_SIZE} count={signs.length} onChange={setOffset} />}
          </section>
        </main>
      </div>
    </div>
  );
}
