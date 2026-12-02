# Business-data caching

Static-asset caching is mechanical. The bigger wins are often in the app's own data: lists of
students, courses, products or properties that are re-fetched on every page view even though
they change once a day. This reference covers how to find those, judge how often each one
really changes, and suggest the right cache at the right layer with a safe way to invalidate it.

Sources for the HTTP and service worker mechanics: https://web.dev/articles/http-cache,
https://web.dev/learn/pwa/caching, https://web.dev/learn/pwa/serving,
https://developer.chrome.com/docs/workbox/caching-strategies-overview. The volatility tiers and
TTLs below are this skill's heuristics, not web.dev rules. Say so when citing them in the PR.

## Contents
1. Build the data inventory
2. Judge volatility from evidence
3. Tiers and suggested TTLs
4. Choose the layer
5. Invalidation
6. Sensitive and per-user data
7. Other data-fetching wins
8. Output format

## 1. Build the data inventory

Find every place the frontend reads data, then follow each one to the entity it returns.

| Stack | Grep for reads |
|---|---|
| Plain JS | `fetch(`, `axios.`, `XMLHttpRequest`, `$.ajax`, `$.get` |
| React | `useQuery(`, `useSWR(`, `useEffect(` + fetch, RTK Query `createApi`, Apollo `useQuery` |
| Vue/Nuxt | `useFetch(`, `useAsyncData(`, `$fetch(`, Pinia actions that fetch |
| Angular | `HttpClient` `.get(`, `inject(HttpClient)`, `*-service.ts` methods, resolvers |
| Next/Remix/SvelteKit | `fetch(` in server components/loaders, `getServerSideProps`, `load` functions, `cache:`/`revalidate` options |
| GraphQL | `gql\``, `.graphql` files, query names |

For each read, record: endpoint (method + path pattern), the entity it returns (students,
courses, invoices), where it's called and how often (on every route change? on mount of a
component rendered many times?), the params that vary (ids, page, filters, search), whether it
sends auth, and what caching exists today (query `staleTime`, `Cache-Control` from the server,
service worker route, none).

If the backend is in the same repo, open the handler for each endpoint: what it queries, what
headers it sets, and whether a cache layer exists already.

## 2. Judge volatility from evidence

The entity name gives a first guess ("students" rarely change daily); confirm or overturn it
with evidence from the code:

| Evidence | Points to |
|---|---|
| Few or no write paths (POST/PUT/PATCH/DELETE) for the entity in the frontend; writes only from an admin screen | Slow-changing |
| Data arrives by a nightly import, cron job, sync from another system | Changes at most once per import cycle |
| `updatedAt`/`modifiedAt` fields exist | ETag / `If-Modified-Since` revalidation is cheap to add |
| Many write paths, or written by the same screen that reads it | Moderate or volatile; invalidate on write |
| WebSocket/SSE/polling subscriptions on it | Volatile; don't cache, or cache only for seconds |
| Money, stock, availability, status, presence, counts | Volatile |
| Response varies by user (auth header, user id in query) | Per-user: private caches only (section 6) |

When evidence is thin, take the shorter TTL and say the guess in the suggestion.

## 3. Tiers and suggested TTLs

| Tier | Examples | Suggested freshness |
|---|---|---|
| Static reference | countries, states, currencies, time zones, enum/lookup tables, feature flags config, translations | 1 to 7 days, versioned; or bundled at build time |
| Slow-changing master data | students, teachers, courses, classes, employees, product catalog, properties/units, categories, locations | 1 to 24 h with revalidation, or stale-while-revalidate with a 5 to 15 min fresh window; invalidate on write |
| Moderate | search results, listings, dashboards, aggregates, reports | 30 s to 5 min, stale-while-revalidate |
| Volatile / transactional | availability, inventory, live prices, balances, payments, order or job status, notifications, chat, presence | No cache, network-only or network-first; at most a few seconds of dedupe |
| Per-user / sensitive | profile, grades, health, financial, PII-heavy records | Private, in-memory or private HTTP cache; short TTL; cleared on logout; never shared (section 6) |

Students are a good example of two tiers at once: the roster changes rarely (slow-changing),
but student records are personal data (sensitive). So cache them privately in the client for
minutes to hours and invalidate on edit, but keep them out of CDNs and persistent service worker
caches unless the team explicitly accepts that.

## 4. Choose the layer

Suggest the layer closest to where the waste is, and the one the codebase already uses.

| Layer | When | Example |
|---|---|---|
| Client query cache | SPA re-fetches the same data on navigation or across components | React Query/TanStack `staleTime`, SWR `dedupingInterval`, Apollo `fetchPolicy: 'cache-first'`, RTK Query `keepUnusedDataFor`, Angular `shareReplay` in a service |
| HTTP caching on the API response | Any client; lets the browser (and CDN for shared data) reuse responses | `Cache-Control: private, max-age=300, stale-while-revalidate=3600` + `ETag` for per-user; `public, s-maxage=...` only for shared, non-personal data |
| Service worker runtime cache | PWA in focus and the data should work offline | Workbox `StaleWhileRevalidate` or `NetworkFirst` route with `ExpirationPlugin`; never for sensitive data |
| Framework data cache | Next/Remix/SvelteKit server fetches | Next `fetch(url, { next: { revalidate: 3600, tags: ['students'] } })` + `revalidateTag('students')` on write |
| Server-side cache | Backend in this repo recomputes the same query per request | Redis/in-memory cache around the query, keyed by params, invalidated on write. Usually a suggestion only, since it changes backend behaviour |
| Build time | Static reference data that changes with releases | Import the JSON at build instead of fetching it |

Examples:

```ts
// TanStack Query: students list, fresh for 10 min, kept 1 h, refetched in background after
useQuery({ queryKey: ['students', { classId, page }], queryFn: fetchStudents,
  staleTime: 10 * 60_000, gcTime: 60 * 60_000 });
```

```ts
// Angular: share one in-flight/latest result per class across components
private cache = new Map<string, Observable<Student[]>>();
getStudents(classId: string) {
  if (!this.cache.has(classId)) {
    this.cache.set(classId, this.http.get<Student[]>(`/api/classes/${classId}/students`)
      .pipe(shareReplay({ bufferSize: 1, refCount: false })));
  }
  return this.cache.get(classId)!;
}
invalidateStudents(classId?: string) { classId ? this.cache.delete(classId) : this.cache.clear(); }
```

```http
# API response for a per-user, slow-changing list
Cache-Control: private, max-age=300, stale-while-revalidate=3600
ETag: "students-v-2026-12-01T08:00:00Z"
Vary: Authorization
```

## 4b. Switching to a query library changes behaviour

Moving a hand-rolled `useEffect` fetch into TanStack Query, SWR or Apollo brings their defaults
with it. Set them deliberately and mention them in the PR:
- TanStack Query: `retry: 3` (failing requests are sent 4 times), `refetchOnWindowFocus: true`,
  `refetchOnReconnect: true`, `staleTime: 0`. Set `retry` to the old behaviour (often `false` or
  `1`) unless retries are wanted, and decide on focus refetch per query.
- SWR: `revalidateOnFocus: true`, `dedupingInterval: 2000`.
- Apollo: `cache-first` by default, so newly added queries never refetch unless told to.
- Polling: replace `setInterval` with the library's `refetchInterval`, which pauses in hidden
  tabs (`refetchIntervalInBackground: false`), or pause on `visibilitychange`.

## 4c. Stacked layers add up

A client cache in front of an HTTP cache means worst-case staleness is the sum: 30 min
`staleTime` that then refetches a response the browser holds for 30 min `max-age` can be 1 h
old. Pick the total first, split it between layers, and state the total in the intake label and
the PR. When in doubt, use one layer for freshness and give the other only revalidation
(`no-cache` + `ETag`).

## 5. Invalidation

A cache suggestion without an invalidation story is a stale-data bug. Every suggestion names:

- **Cache key**: endpoint plus every param that changes the result (ids, page, filters,
  search, locale, user/tenant). Missing a param serves one user's or one filter's data to another.
- **What busts it**: the write paths for that entity found in step 1 (`createStudent`,
  `updateStudent`, imports). Wire them to invalidate (`queryClient.invalidateQueries({ queryKey:
  ['students'] })`, `revalidateTag('students')`, delete the service cache entry, bump a version).
- **Writes from elsewhere**: if other users, admin tools or imports change the data, the
  local invalidation doesn't see them; the TTL is then the real staleness bound, so pick it
  with that in mind and say so.
- **Revalidation**: prefer ETag/`If-None-Match` (cheap 304s) over long blind TTLs.

## 6. Sensitive and per-user data

- Never `public` or `s-maxage` on responses that vary by user; add `Vary: Authorization` or
  `Vary: Cookie` if any intermediary could cache them, or use `private`.
- The browser HTTP cache is keyed by URL, not by request headers. If scope travels in a custom
  header (`X-Tenant`, `X-Org`, `Accept-Language`), any `max-age` on that response needs
  `Vary: <that header>`, or one tenant can be served another tenant's cached data after a
  switch. Better still, put the scope in the URL. Apply the same rule to query-cache keys:
  include the tenant.
- Keep PII, grades, health and financial data out of the service worker's persistent Cache
  Storage and out of `localStorage` unless the team signs off: shared devices keep it after
  logout. If it is cached, clear it on logout (`queryClient.clear()`, `caches.delete(...)`).
- Multi-tenant apps: include the tenant in every cache key.
- Mark these suggestions **human** in the findings: the privacy trade-off is a product and
  compliance decision.

## 7. Other data-fetching wins to report

- **Duplicate requests**: the same endpoint fetched by several components on one screen or on
  every navigation. Fix with a shared query cache or service (class R).
- **Client-side N+1**: a fetch per item in a loop (`for (id of ids) fetch('/api/x/' + id)`).
  Suggest a batch endpoint or `Promise.all` with a concurrency limit (H if it needs a backend change).
- **Over-fetching**: list screens pulling full records; suggest field selection or a summary
  endpoint (H).
- **Waterfalls**: sequential awaits that don't depend on each other; `Promise.all` them (R).
- **Prefetch**: data for the likely next screen (detail on hover of a list row) via the query
  library's `prefetchQuery` (R).

## 8. Output format

Add a "Data caching" block to the findings list and the PR body:

| Data | Endpoint | Today | Volatility (evidence) | Suggestion | Layer | Invalidation | Decision |
|---|---|---|---|---|---|---|---|
| Students by class | `GET /api/classes/:id/students` | none, fetched on every tab switch (3 components) | Slow: only written by `StudentEditForm` and nightly SIS import | Fresh 10 min, SWR up to 1 h | TanStack Query `staleTime` + private `Cache-Control` | invalidate `['students']` on create/update/delete; TTL bounds import staleness | apply (user picked) |

Apply only the suggestions the user ticked in the intake data-caching question; everything
else stays a suggestion in the PR, with enough detail that someone can implement it later.
