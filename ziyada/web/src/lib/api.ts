export type Money = { amountHalalas: string; currency: string };
export type Session = {
  accessToken: string;
  refreshToken: string;
  roles?: string[];
  status?: string;
  displayName?: string;
};

const KEY = "ziyada.session";

export function loadSession(): Session | null {
  if (typeof window === "undefined") return null;
  const raw = sessionStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as Session) : null;
}

export function saveSession(session: Session | null) {
  if (session) sessionStorage.setItem(KEY, JSON.stringify(session));
  else sessionStorage.removeItem(KEY);
  window.dispatchEvent(new Event("ziyada-session"));
}

export function sar(value?: Money | string | number | null) {
  if (value == null) return "—";
  const halalas = typeof value === "object" ? Number(value.amountHalalas) : Number(value);
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(halalas / 100);
}

export class ApiError extends Error {
  code: string;
  status: number;
  extra: Record<string, unknown>;
  constructor(status: number, body: Record<string, unknown>) {
    super(String(body.detail || body.code || status));
    this.status = status;
    this.code = String(body.code || "ERROR");
    this.extra = body;
  }
}

let refreshing: Promise<Session | null> | null = null;

async function refreshSession(): Promise<Session | null> {
  if (!refreshing) {
    refreshing = (async () => {
      const session = loadSession();
      if (!session?.refreshToken) return null;
      const response = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refreshToken: session.refreshToken }),
      });
      if (!response.ok) return null;
      const body = (await response.json()) as Partial<Session>;
      const next = { ...session, ...body };
      saveSession(next);
      return next;
    })().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

export async function api<T = Record<string, unknown>>(path: string, init: RequestInit & { json?: unknown; retried?: boolean } = {}): Promise<T> {
  const session = loadSession();
  const headers = new Headers(init.headers);
  const locale = window.location.pathname.startsWith("/en") ? "en" : "ar";
  headers.set("Accept-Language", locale);
  if (init.json !== undefined) headers.set("Content-Type", "application/json");
  if (session?.accessToken) headers.set("Authorization", `Bearer ${session.accessToken}`);
  const { json, retried, ...request } = init;
  const response = await fetch(path, {
    ...request,
    headers,
    body: json !== undefined ? JSON.stringify(json) : request.body,
  });
  if (response.status === 401 && session?.accessToken && !init.retried) {
    const renewed = session.refreshToken ? await refreshSession() : null;
    if (!renewed) saveSession(null);
    return api<T>(path, { ...init, retried: true });
  }
  if (response.status === 204) return {} as T;
  const text = await response.text();
  const body = text ? JSON.parse(text) : {};
  if (!response.ok) throw new ApiError(response.status, body);
  return body as T;
}

export function idem() {
  return crypto.randomUUID();
}
