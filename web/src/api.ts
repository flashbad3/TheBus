const API = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000/api/v1";

const TOKEN_KEY = "thebus_access_token";
const PROFILE_KEY = "thebus_profile";

export type AuthProfile = {
  user_id: string;
  username?: string | null;
  display_name?: string | null;
  email?: string | null;
  phone?: string;
  bio?: string | null;
  created_at?: string;
};

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredProfile(): AuthProfile | null {
  try {
    return JSON.parse(localStorage.getItem(PROFILE_KEY) || "null") as AuthProfile | null;
  } catch {
    return null;
  }
}

export function setSession(token: string, profile: AuthProfile) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(PROFILE_KEY);
}

export function isLoggedIn(): boolean {
  return Boolean(getAccessToken());
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API}${path}`, {
    ...init,
    headers,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<T>;
}

export type StopBrief = {
  id: string;
  code: string;
  name: string;
  sequence?: number;
  lat?: number | null;
  lng?: number | null;
};

export type BusItem = {
  bus_code: string;
  route: { code: string; name: string };
};

export type BusStops = {
  bus_code: string;
  route: { code: string; name: string };
  stops: StopBrief[];
  config_version: number;
};

export type BusContext = {
  bus_code: string;
  boarding_stop: StopBrief;
  destinations: { stop: StopBrief; amount_paise: number; amount_display: string }[];
  route_stops: StopBrief[];
  route: { code: string; name: string };
};

export type CreateJourneyResult = {
  journey_id: string;
  order_id: string;
  amount_paise: number;
  razorpay_key_id: string;
  status: string;
  payment_mode: "mock" | "razorpay";
};

export type JourneyStatus = {
  journey_id: string;
  status: string;
  amount_paise: number;
  order_id?: string;
  payment_status?: string;
  ticket_id?: string;
  ticket?: {
    id: string;
    ticket_number: string;
    amount_display: string;
    qr_payload: string;
    status: string;
  } | null;
};

export type Ticket = {
  id: string;
  ticket_number: string;
  amount_display: string;
  qr_payload: string;
  status: string;
  booked_at?: string;
  valid_until?: string;
  legs: {
    sequence: number;
    leg_type: string;
    route_code?: string;
    from_stop?: { name?: string };
    to_stop?: { name?: string };
    amount_paise: number;
    walk_meters?: number;
  }[];
};

/** Purchase stamp for ticket UI (local date + time). */
export function formatPurchasedAt(iso?: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export type Plan = {
  planner_engine?: string;
  payable: boolean;
  total_amount_paise: number;
  amount_display: string;
  /** BUS leg sequence numbers that could not be priced from Neon */
  unpriced_bus_legs?: number[];
  legs: {
    sequence: number;
    leg_type: string;
    route_id?: string;
    route_code?: string;
    from_stop: { id?: string; name: string };
    to_stop: { id?: string; name: string };
    amount_paise: number;
    walk_meters?: number;
    walk_seconds?: number;
    instructions?: string;
    google_line_name?: string;
  }[];
};

function mockSignature(orderId: string, paymentId: string): Promise<string> {
  const key = new TextEncoder().encode("replace_me");
  const data = new TextEncoder().encode(`${orderId}|${paymentId}`);
  return crypto.subtle
    .importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"])
    .then((k) => crypto.subtle.sign("HMAC", k, data))
    .then((buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join(""));
}

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function loadRazorpayScript(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Failed to load Razorpay Checkout"));
    document.body.appendChild(s);
  });
}

/** Open Checkout (UPI QR available inside). Resolves with payment ids on success. */
export async function openRazorpayCheckout(opts: {
  key: string;
  orderId: string;
  amountPaise: number;
  name?: string;
}): Promise<{ paymentId: string; orderId: string; signature: string }> {
  await loadRazorpayScript();
  if (!window.Razorpay) throw new Error("Razorpay not available");
  return new Promise((resolve, reject) => {
    const rzp = new window.Razorpay!({
      key: opts.key,
      amount: opts.amountPaise,
      currency: "INR",
      name: opts.name ?? "TheBus",
      description: "Bus ticket",
      order_id: opts.orderId,
      handler: (response: {
        razorpay_payment_id: string;
        razorpay_order_id: string;
        razorpay_signature: string;
      }) => {
        resolve({
          paymentId: response.razorpay_payment_id,
          orderId: response.razorpay_order_id,
          signature: response.razorpay_signature,
        });
      },
      modal: {
        ondismiss: () => reject(new Error("Payment cancelled")),
      },
    });
    rzp.open();
  });
}

export function ticketQrImageUrl(payload: string, size = 220): string {
  return `https://api.qrserver.com/v1/create-qr-code/?size=${size}x${size}&data=${encodeURIComponent(payload)}`;
}

export const api = {
  login: async (username: string, password: string) => {
    const r = await req<{
      access_token: string;
      user_id: string;
      username?: string | null;
      display_name?: string | null;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setSession(r.access_token, {
      user_id: r.user_id,
      username: r.username,
      display_name: r.display_name,
    });
    return r;
  },
  me: () => req<AuthProfile>("/auth/me"),
  listBuses: () => req<{ buses: BusItem[] }>("/buses"),
  listStops: () => req<{ stops: StopBrief[] }>("/stops"),
  busStops: (code: string) => req<BusStops>(`/buses/${encodeURIComponent(code)}/stops`),
  busContext: (code: string, opts?: { boardingStopId?: string; lat?: number; lng?: number }) => {
    const q = new URLSearchParams();
    if (opts?.boardingStopId) q.set("boarding_stop_id", opts.boardingStopId);
    if (opts?.lat != null) q.set("lat", String(opts.lat));
    if (opts?.lng != null) q.set("lng", String(opts.lng));
    const qs = q.toString();
    return req<BusContext>(`/buses/${encodeURIComponent(code)}/context${qs ? `?${qs}` : ""}`);
  },
  createJourney: (body: { bus_code: string; from_stop_id: string; to_stop_id: string }) =>
    req<CreateJourneyResult>("/journeys", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  journeyStatus: (journeyId: string) => req<JourneyStatus>(`/journeys/${journeyId}`),
  createPlanJourney: (legs: unknown[], total_amount_paise: number) =>
    req<CreateJourneyResult>("/journeys", {
      method: "POST",
      body: JSON.stringify({ source: "plan", legs, total_amount_paise }),
    }),
  plan: (origin: { lat: number; lng: number }, destination: { lat: number; lng: number }) =>
    req<Plan>("/journeys/plan", { method: "POST", body: JSON.stringify({ origin, destination }) }),
  confirm: async (
    journey_id: string,
    order_id: string,
    payment?: { paymentId: string; signature: string },
  ) => {
    const payment_id = payment?.paymentId ?? `pay_web_${Date.now()}`;
    const signature = payment?.signature ?? (await mockSignature(order_id, payment_id));
    return req<Ticket>("/payments/confirm", {
      method: "POST",
      body: JSON.stringify({
        journey_id,
        razorpay_order_id: order_id,
        razorpay_payment_id: payment_id,
        razorpay_signature: signature,
      }),
    });
  },
  tickets: (scope: "current" | "past") => req<Ticket[]>(`/tickets?scope=${scope}`),
};
