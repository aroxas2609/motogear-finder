const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export type ProductSearchResult = {
  id: number;
  brand: string | null;
  name: string;
  model: string | null;
  category: string | null;
  image_url: string | null;
  condition: string;
  size: string | null;
  colour: string | null;
  variant_id: number | null;
  offer_count: number;
  retailer_count: number;
  cheapest_price_aud: string | number | null;
  cheapest_delivered_aud: string | number | null;
  delivered_price_available: boolean;
  delivered_is_estimated?: boolean;
  in_stock: boolean | null;
  is_clearance: boolean;
  last_checked_at: string | null;
  is_stale: boolean;
  discount_percent?: number | null;
  previous_price_aud?: string | number | null;
};

export type ListingOffer = {
  id: number;
  retailer_slug: string;
  retailer_name: string;
  retailer_region: string;
  is_marketplace: boolean;
  title: string;
  size: string | null;
  colour: string | null;
  condition: string;
  currency: string;
  price: string | number | null;
  price_aud: string | number | null;
  shipping_cost_aud: string | number | null;
  import_charges_aud: string | number | null;
  total_delivered_aud: string | number | null;
  shipping_known: boolean;
  shipping_estimated?: boolean;
  shipping_note?: string | null;
  delivered_price_available: boolean;
  ship_to?: string;
  in_stock: boolean | null;
  is_clearance: boolean;
  is_stale: boolean;
  product_url: string;
  is_affiliate?: boolean;
  image_url: string | null;
  seller_name: string | null;
  location: string | null;
  last_checked_at: string | null;
  discount_percent: number | null;
};

export type ProductDetail = {
  id: number;
  brand: string | null;
  name: string;
  model: string | null;
  category: string | null;
  description: string | null;
  image_url: string | null;
  variants: Array<{
    id: number;
    size: string | null;
    colour: string | null;
    condition: string;
    image_url: string | null;
    offer_count: number;
    cheapest_price_aud: string | number | null;
    cheapest_delivered_aud: string | number | null;
    delivered_price_available: boolean;
  }>;
  offers: ListingOffer[];
  marketplace_offers: ListingOffer[];
  cheapest_delivered: ListingOffer | null;
  cheapest_australian: ListingOffer | null;
  cheapest_international: ListingOffer | null;
  search_links: Array<{
    retailer_slug: string;
    retailer_name: string;
    region: string;
    status: string;
    url: string;
    verified: boolean;
    is_marketplace?: boolean;
    is_affiliate?: boolean;
    note: string;
  }>;
  safety_warning: string | null;
  affiliate_disclosure?: string | null;
};

export type Paginated<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type Retailer = {
  id: number;
  slug: string;
  name: string;
  website_url: string;
  region: string;
  status: string;
  enabled: boolean;
  is_marketplace: boolean;
  status_notes: string | null;
  last_success_at: string | null;
  product_count: number;
  offer_count: number;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function formatAud(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const n = typeof value === "string" ? Number(value) : value;
  if (Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("en-AU", {
    style: "currency",
    currency: "AUD",
  }).format(n);
}

export function formatWhen(iso: string | null | undefined): string {
  if (!iso) return "Never checked";
  const d = new Date(iso);
  return d.toLocaleString("en-AU", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export const api = {
  search: (params: Record<string, string | undefined>) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") q.set(k, v);
    });
    return request<Paginated<ProductSearchResult>>(`/api/v1/search?${q}`);
  },
  affiliateDisclosure: () =>
    request<{
      enabled: boolean;
      text: string;
      amazon_configured: boolean;
      ebay_configured: boolean;
      templates_configured: boolean;
    }>("/api/v1/affiliate/disclosure"),
  liveSearchStart: (q: string, maxItems = 12, sort = "relevance") =>
    request<{
      id: number;
      status: string;
      query: string | null;
      message: string;
      cached_results: Paginated<ProductSearchResult> | null;
      search_links: ProductDetail["search_links"];
      live_retailers: string[];
      from_cache: boolean;
      refreshing: boolean;
    }>("/api/v1/search/live", {
      method: "POST",
      body: JSON.stringify({
        q,
        max_items_per_retailer: maxItems,
        sort,
      }),
    }),
  liveSearchStatus: (jobId: number, sort = "relevance") =>
    request<{
      id: number;
      status: string;
      query: string | null;
      progress_current: number;
      progress_total: number;
      items_collected: number;
      error_message: string | null;
      search_links: ProductDetail["search_links"];
      results: Paginated<ProductSearchResult> | null;
      refreshing: boolean;
      live_retailers: string[];
      from_cache: boolean;
      logs: Array<{ level: string; message: string }>;
      note: string;
    }>(`/api/v1/search/live/${jobId}?sort=${encodeURIComponent(sort)}`),
  product: (id: number, variantId?: number) =>
    request<ProductDetail>(
      `/api/v1/search/products/${id}${variantId ? `?variant_id=${variantId}` : ""}`
    ),
  retailers: () => request<Retailer[]>("/api/v1/retailers"),
  deals: (params: Record<string, string | undefined> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") q.set(k, v);
    });
    return request<Paginated<ProductSearchResult>>(`/api/v1/deals?${q}`);
  },
  history: (params: { listing_id?: number; variant_id?: number; range?: string }) => {
    const q = new URLSearchParams();
    if (params.listing_id) q.set("listing_id", String(params.listing_id));
    if (params.variant_id) q.set("variant_id", String(params.variant_id));
    q.set("range", params.range || "30d");
    return request<{
      lowest: string | number | null;
      highest: string | number | null;
      current: string | number | null;
      points: Array<{
        recorded_at: string;
        price_aud: string | number | null;
        retailer_slug: string | null;
      }>;
    }>(`/api/v1/history?${q}`);
  },
  searchLinks: (q: string) =>
    request<ProductDetail["search_links"]>(
      `/api/v1/retailers/search-links?q=${encodeURIComponent(q)}`
    ),
  refreshPrices: (body: {
    product_id?: number;
    query?: string;
    retailer_slugs?: string[];
  }) =>
    request<{ id: number; status: string; items_collected: number }>(
      "/api/v1/refresh/prices",
      { method: "POST", body: JSON.stringify(body) }
    ),
  getJob: (id: number) =>
    request<{
      id: number;
      status: string;
      progress_current: number;
      progress_total: number;
      items_collected: number;
      error_message: string | null;
    }>(`/api/v1/refresh/jobs/${id}`),
  saved: {
    list: (clientKey: string) =>
      request<Array<Record<string, unknown>>>(
        `/api/v1/saved?client_key=${encodeURIComponent(clientKey)}`
      ),
    add: (body: {
      client_key: string;
      product_id?: number;
      variant_id?: number;
      notes?: string;
    }) =>
      request("/api/v1/saved", { method: "POST", body: JSON.stringify(body) }),
    remove: (id: number, clientKey: string) =>
      request(`/api/v1/saved/${id}?client_key=${encodeURIComponent(clientKey)}`, {
        method: "DELETE",
      }),
  },
  alerts: {
    list: (clientKey: string) =>
      request<Array<Record<string, unknown>>>(
        `/api/v1/alerts?client_key=${encodeURIComponent(clientKey)}`
      ),
    add: (body: Record<string, unknown>) =>
      request("/api/v1/alerts", { method: "POST", body: JSON.stringify(body) }),
    remove: (id: number, clientKey: string) =>
      request(`/api/v1/alerts/${id}?client_key=${encodeURIComponent(clientKey)}`, {
        method: "DELETE",
      }),
    evaluate: (clientKey: string) =>
      request<Array<Record<string, unknown>>>(
        `/api/v1/alerts/evaluate?client_key=${encodeURIComponent(clientKey)}`,
        { method: "POST" }
      ),
  },
  admin: {
    login: (username: string, password: string) =>
      request<{ access_token: string }>("/api/v1/admin/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      }),
    dashboard: (token: string) =>
      request<{
        retailers: Retailer[];
        recent_jobs: Array<Record<string, unknown>>;
        totals: Record<string, number>;
        exchange_rates: Array<Record<string, unknown>>;
      }>("/api/v1/admin/dashboard", {
        headers: { Authorization: `Bearer ${token}` },
      }),
    startCollection: (
      token: string,
      body: { retailer_slug?: string; query?: string; max_items?: number }
    ) =>
      request("/api/v1/admin/collections", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      }),
    updateRetailer: (
      token: string,
      slug: string,
      body: { enabled?: boolean }
    ) =>
      request(`/api/v1/admin/retailers/${slug}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      }),
    jobLogs: (token: string, jobId: number) =>
      request<Array<{ level: string; message: string; created_at: string }>>(
        `/api/v1/admin/collections/${jobId}/logs`,
        { headers: { Authorization: `Bearer ${token}` } }
      ),
  },
};

export { API_BASE };
