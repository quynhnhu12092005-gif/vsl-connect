// Only published dictionary and course data. Never store account or progress data.
const cache = new Map<string, { expires: number; data: unknown }>();
type Flight = { controller: AbortController; promise: Promise<unknown>; readers: number };
const flights = new Map<string, Flight>();

export function clearCatalog() {
  cache.clear();
  flights.clear();
}

export function readCatalog<T>(url: string, signal: AbortSignal): Promise<T> {
  signal.throwIfAborted();
  if (!/^\/api\/v1\/(signs|courses)([/?]|$)/.test(url)) throw new Error('Expected public catalog URL');
  const cached = cache.get(url);
  if (cached && cached.expires > Date.now()) return Promise.resolve(cached.data as T);
  // The dictionary and review screens request different first-page sizes.
  const firstPage = url.match(/^\/api\/v1\/signs\?limit=(20|100)&offset=0$/);
  if (firstPage) {
    const limit = Number(firstPage[1]);
    const otherLimit = limit === 20 ? 100 : 20;
    const other = cache.get(`/api/v1/signs?limit=${otherLimit}&offset=0`);
    if (other && other.expires > Date.now() && Array.isArray(other.data)
        && (limit < otherLimit || other.data.length < otherLimit)) {
      return Promise.resolve(other.data.slice(0, limit) as T);
    }
  }
  let flight = flights.get(url);
  if (!flight || flight.controller.signal.aborted) {
    const controller = new AbortController();
    const promise = fetch(url, { signal: controller.signal, credentials: 'omit' })
      .then(response => {
        if (!response.ok) throw new Error('API request failed');
        return response.json() as Promise<T>;
      })
      .then(data => {
        if (flights.get(url)?.controller === controller && !controller.signal.aborted) {
          cache.delete(url);
          if (cache.size >= 40) cache.delete(cache.keys().next().value!);
          cache.set(url, { data, expires: Date.now() + 30_000 });
        }
        return data;
      })
      .finally(() => {
        if (flights.get(url)?.controller === controller) flights.delete(url);
      });
    flight = { controller, promise, readers: 0 };
    flights.set(url, flight);
  }
  const active = flight;
  active.readers++;
  const release = () => {
    active.readers--;
    // React StrictMode can immediately remount the same reader.
    queueMicrotask(() => { if (!active.readers) active.controller.abort(); });
  };
  signal.addEventListener('abort', release, { once: true });
  return active.promise.finally(() => signal.removeEventListener('abort', release)) as Promise<T>;
}
