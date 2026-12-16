import { useEffect, useState } from 'react';

export type Course = { id: number; slug: string; title: string; description: string; difficulty: string };
export type Lesson = { id: number; title: string; description: string; position: number; video_url: string | null; captions_url: string | null };
export type Sign = { id: number; label: string; topic: string; region: string; description: string; video_url: string | null };

type ApiState<T> = { data: T | null; loading: boolean; error: boolean };

export function useApi<T>(url: string | null) {
  const [result, setResult] = useState<(ApiState<T> & { url: string }) | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    setResult({ url, data: null, loading: true, error: false });
    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('API request failed');
        return response.json() as Promise<T>;
      })
      .then((data) => {
        if (!controller.signal.aborted) setResult({ url, data, loading: false, error: false });
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ url, data: null, loading: false, error: true });
      });
    return () => controller.abort();
  }, [url, attempt]);

  const state = result && result.url === url ? result : { data: null, loading: url !== null, error: false };
  return { data: state.data, loading: state.loading, error: state.error, retry: () => setAttempt((value) => value + 1) };
}

export function useDebouncedSearch(value: string) {
  const query = value.trim();
  const [debounced, setDebounced] = useState(query);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query), 250);
    return () => window.clearTimeout(timer);
  }, [query]);
  return query ? debounced : '';
}
