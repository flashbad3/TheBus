const API = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000/api/v1";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<T>;
}

export type BusContext = {
  bus_code: string;
  boarding_stop: { id: string; name: string; code: string };
  destinations: { stop: { id: string; name: string }; amount_paise: number; amount_display: string }[];
  route: { code: string; name: string };
};

export type Ticket = {
  id: string;
  ticket_number: string;
  amount_display: string;
  qr_payload: string;
  status: string;
  legs: { sequence: number; leg_type: string; from_stop?: { name?: string }; to_stop?: { name?: string }; amount_paise: number }[];
};

export type Plan = {
  payable: boolean;
  total_amount_paise: number;
  amount_display: string;
  legs: {
    sequence: number;
    leg_type: string;
    route_id?: string;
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
  return crypto.subtle.importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"])
    .then((k) => crypto.subtle.sign("HMAC", k, data))
    .then((buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join(""));
}

export const api = {
  busContext: (code: string, lat?: number, lng?: number) => {
    const q = new URLSearchParams();
    if (lat != null) q.set("lat", String(lat));
    if (lng != null) q.set("lng", String(lng));
    const qs = q.toString();
    return req<BusContext>(`/buses/${encodeURIComponent(code)}/context${qs ? `?${qs}` : ""}`);
  },
  createJourney: (body: { bus_code: string; from_stop_id: string; to_stop_id: string }) =>
    req<{ journey_id: string; order_id: string; amount_paise: number }>("/journeys", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  createPlanJourney: (legs: unknown[], total_amount_paise: number) =>
    req<{ journey_id: string; order_id: string }>("/journeys", {
      method: "POST",
      body: JSON.stringify({ source: "plan", legs, total_amount_paise }),
    }),
  plan: (origin: { lat: number; lng: number }, destination: { lat: number; lng: number }) =>
    req<Plan>("/journeys/plan", { method: "POST", body: JSON.stringify({ origin, destination }) }),
  confirm: async (journey_id: string, order_id: string) => {
    const payment_id = `pay_web_${Date.now()}`;
    const signature = await mockSignature(order_id, payment_id);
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
