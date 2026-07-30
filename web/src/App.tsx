import { NavLink, Navigate, Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { FormEvent, ReactNode, useEffect, useState } from "react";
import {
  api,
  AuthProfile,
  BusContext,
  BusItem,
  clearSession,
  formatPurchasedAt,
  getStoredProfile,
  isLoggedIn,
  openRazorpayCheckout,
  Plan,
  setSession,
  Ticket,
  ticketQrImageUrl,
} from "./api";

function RequireAuth({ children }: { children: ReactNode }) {
  if (!isLoggedIn()) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function Login() {
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isLoggedIn()) nav("/", { replace: true });
  }, [nav]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const login = await api.login(username.trim(), password);
      const profile = await api.me();
      setSession(login.access_token, profile);
      nav("/", { replace: true });
    } catch (ex) {
      setErr(String(ex));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <p className="brand">TheBus</p>
      <p className="muted">Sign in with your account from the users table</p>
      <form className="card login-card" onSubmit={onSubmit}>
        <label htmlFor="username">Username</label>
        <input
          id="username"
          autoComplete="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        {err && <p className="err">{err}</p>}
        <button type="submit" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
        <p className="muted">
          Accounts are seeded into Neon from <code>config/demo_users.csv</code> — login checks the DB hash only.
        </p>
      </form>
    </div>
  );
}

function Profile() {
  const nav = useNavigate();
  const [profile, setProfile] = useState<AuthProfile | null>(getStoredProfile());
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .me()
      .then((p) => {
        setProfile(p);
        const token = localStorage.getItem("thebus_access_token");
        if (token) setSession(token, p);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  function logout() {
    clearSession();
    nav("/login", { replace: true });
  }

  return (
    <div>
      <p className="brand">Profile</p>
      <p className="muted">Dummy account stored in Neon `users` table (username + password hash)</p>
      {err && <p className="err">{err}</p>}
      {profile && (
        <div className="card">
          <div className="row">
            <span>Name</span>
            <span>{profile.display_name ?? "—"}</span>
          </div>
          <div className="row">
            <span>Username</span>
            <span>{profile.username ?? "—"}</span>
          </div>
          <div className="row">
            <span>Email</span>
            <span>{profile.email ?? "—"}</span>
          </div>
          <div className="row">
            <span>Phone</span>
            <span>{profile.phone ?? "—"}</span>
          </div>
          <div className="row">
            <span>User id</span>
            <span className="muted" style={{ fontSize: "0.75rem", wordBreak: "break-all" }}>
              {profile.user_id}
            </span>
          </div>
          {profile.bio && <p className="muted">{profile.bio}</p>}
        </div>
      )}
      <button type="button" onClick={logout}>
        Log out
      </button>
    </div>
  );
}

function Home() {
  const [buses, setBuses] = useState<BusItem[]>([]);
  const [code, setCode] = useState("");
  const [stops, setStops] = useState<import("./api").StopBrief[]>([]);
  const [routeLabel, setRouteLabel] = useState("");
  const [fromId, setFromId] = useState("");
  const [ctx, setCtx] = useState<BusContext | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [payHint, setPayHint] = useState<string | null>(null);
  const nav = useNavigate();
  const profile = getStoredProfile();

  useEffect(() => {
    api
      .listBuses()
      .then((r) => {
        setBuses(r.buses);
        if (r.buses.length && !code) setCode(r.buses[0].bus_code);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  async function loadBus(selected?: string) {
    const busCode = (selected ?? code).trim().toUpperCase();
    if (!busCode) return;
    setCode(busCode);
    setErr(null);
    setPayHint(null);
    setLoading(true);
    setCtx(null);
    setFromId("");
    try {
      const list = await api.busStops(busCode);
      setStops(list.stops);
      setRouteLabel(`${list.route.code} · ${list.route.name}`);
      if (list.stops.length) {
        const first = list.stops[0].id;
        setFromId(first);
        setCtx(await api.busContext(busCode, { boardingStopId: first }));
      }
    } catch (e) {
      setErr(String(e));
      setStops([]);
    } finally {
      setLoading(false);
    }
  }

  async function onFromChange(id: string) {
    setFromId(id);
    setErr(null);
    if (!id) {
      setCtx(null);
      return;
    }
    setLoading(true);
    try {
      setCtx(await api.busContext(code, { boardingStopId: id }));
    } catch (e) {
      setErr(String(e));
      setCtx(null);
    } finally {
      setLoading(false);
    }
  }

  async function pay(toId: string) {
    if (!fromId) return;
    setLoading(true);
    setPayHint(null);
    try {
      const j = await api.createJourney({
        bus_code: code.trim().toUpperCase(),
        from_stop_id: fromId,
        to_stop_id: toId,
      });

      if (j.payment_mode === "razorpay") {
        setPayHint("Open Checkout / scan UPI QR in the Razorpay window…");
        const paid = await openRazorpayCheckout({
          key: j.razorpay_key_id,
          orderId: j.order_id,
          amountPaise: j.amount_paise,
        });
        const t = await api.confirm(j.journey_id, paid.orderId, {
          paymentId: paid.paymentId,
          signature: paid.signature,
        });
        nav("/ticket", { state: t });
      } else {
        const t = await api.confirm(j.journey_id, j.order_id);
        nav("/ticket", { state: t });
      }
    } catch (e) {
      setErr(String(e));
    } finally {
      setLoading(false);
      setPayHint(null);
    }
  }

  return (
    <div>
      <p className="brand">TheBus</p>
      <p className="muted">
        Hi {profile?.display_name ?? profile?.username ?? "rider"} — bus → From → To → pay
      </p>
      <label className="muted" htmlFor="bus-code">
        Bus code
      </label>
      <select
        id="bus-code"
        value={code}
        onChange={(e) => {
          setCode(e.target.value);
          void loadBus(e.target.value);
        }}
      >
        {buses.map((b) => (
          <option key={b.bus_code} value={b.bus_code}>
            {b.bus_code} · {b.route.code}
          </option>
        ))}
      </select>
      <button type="button" onClick={() => loadBus()} disabled={loading || !code}>
        Load route
      </button>
      {routeLabel && <p className="muted">{routeLabel}</p>}
      {stops.length > 0 && (
        <>
          <label className="muted" htmlFor="from-stop">
            From
          </label>
          <select id="from-stop" value={fromId} onChange={(e) => void onFromChange(e.target.value)}>
            {stops.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </>
      )}
      {err && <p className="err">{err}</p>}
      {payHint && <p className="muted">{payHint}</p>}
      {ctx && (
        <div className="card">
          <p className="muted">To (tap to pay)</p>
          {ctx.destinations.map((d) => (
            <button
              key={d.stop.id}
              type="button"
              className="row fare-btn"
              disabled={loading}
              onClick={() => void pay(d.stop.id)}
            >
              <span>{d.stop.name}</span>
              <span>{d.amount_display}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function PlanPage() {
  const [params] = useSearchParams();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  useEffect(() => {
    const from = params.get("from");
    const to = params.get("to");
    if (!from || !to) return;
    const [flat, flng] = from.split(",").map(Number);
    const [tlat, tlng] = to.split(",").map(Number);
    api
      .plan({ lat: flat, lng: flng }, { lat: tlat, lng: tlng })
      .then(setPlan)
      .catch((e) => setErr(String(e)));
  }, [params]);

  async function runDefault() {
    setErr(null);
    setBusy(true);
    try {
      setPlan(
        await api.plan(
          { lat: 12.9767, lng: 77.5713 },
          { lat: 12.8452, lng: 77.6602 },
        ),
      );
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  /** Approve cumulative fare → create journey (server reprices) → mock/Razorpay confirm → ticket */
  async function approveAndPay() {
    if (!plan?.payable) return;
    setBusy(true);
    setErr(null);
    try {
      const legs = plan.legs.map((l) => ({
        sequence: l.sequence,
        leg_type: l.leg_type,
        route_id: l.route_id ?? null,
        from_stop_id: l.from_stop.id ?? null,
        to_stop_id: l.to_stop.id ?? null,
        amount_paise: l.amount_paise,
        walk_meters: l.walk_meters,
        walk_seconds: l.walk_seconds,
        instructions: l.instructions ?? "",
        google_line_name: l.google_line_name,
      }));
      const j = await api.createPlanJourney(legs, plan.total_amount_paise);
      const t = await api.confirm(j.journey_id, j.order_id);
      nav("/ticket", { state: t });
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <p className="brand">Plan a trip</p>
      <p className="muted">
        Google Transit finds buses + stops · TheBus prices each BUS leg from Neon · you approve the
        total
      </p>
      <p className="muted">Deep link: /plan?from=lat,lng&amp;to=lat,lng</p>
      <button type="button" disabled={busy} onClick={runDefault}>
        {busy ? "Planning…" : "Plan Majestic → Electronic City"}
      </button>
      {err && <p className="err">{err}</p>}
      {plan && (
        <div className="card">
          <div>
            Total {plan.amount_display}
            {plan.planner_engine ? ` · engine=${plan.planner_engine}` : ""}
          </div>
          {!plan.payable && (
            <p className="err">
              Not payable yet
              {(plan.unpriced_bus_legs?.length ?? 0) > 0
                ? ` — unpriced BUS legs: ${plan.unpriced_bus_legs!.join(", ")} (add route/stop/fare
                  or alias in config/bengaluru)`
                : ""}
            </p>
          )}
          {plan.legs.map((l) => (
            <div className="row" key={l.sequence}>
              <span>
                {l.sequence}. {l.leg_type}
                {l.route_code ? ` ${l.route_code}` : l.google_line_name ? ` (${l.google_line_name})` : ""}{" "}
                {l.from_stop.name} → {l.to_stop.name}
                {l.leg_type === "WALK" && l.walk_meters != null ? ` · ${l.walk_meters}m` : ""}
              </span>
              <span>
                {l.leg_type === "WALK" ? "₹0" : `₹${(l.amount_paise / 100).toFixed(0)}`}
              </span>
            </div>
          ))}
          <button type="button" disabled={!plan.payable || busy} onClick={approveAndPay}>
            {plan.payable ? `Approve & pay ${plan.amount_display}` : "Approve & pay (disabled)"}
          </button>
        </div>
      )}
    </div>
  );
}

function Tickets() {
  const [tab, setTab] = useState<"current" | "past">("current");
  const [items, setItems] = useState<Ticket[]>([]);
  useEffect(() => {
    api.tickets(tab).then(setItems).catch(() => setItems([]));
  }, [tab]);
  return (
    <div>
      <p className="brand">My Tickets</p>
      <p className="muted">
        Current = your latest purchase only · Past = all tickets you bought
      </p>
      <div style={{ display: "flex", gap: 8 }}>
        <button type="button" style={{ width: "auto" }} onClick={() => setTab("current")}>
          Current
        </button>
        <button type="button" style={{ width: "auto" }} onClick={() => setTab("past")}>
          Past
        </button>
      </div>
      {items.length === 0 && <p className="muted">No {tab} tickets</p>}
      {items.map((t) => (
        <div className="card" key={t.id}>
          <div>{t.ticket_number}</div>
          <div className="muted">
            {t.amount_display} · {t.status}
          </div>
          {t.booked_at && (
            <div className="ticket-stamp">Purchased {formatPurchasedAt(t.booked_at)}</div>
          )}
        </div>
      ))}
    </div>
  );
}

function TicketFromNav() {
  const loc = useLocation();
  const ticket = loc.state as Ticket | null;
  useEffect(() => {
    if (ticket) sessionStorage.setItem("lastTicket", JSON.stringify(ticket));
  }, [ticket]);
  const stored = !ticket
    ? (JSON.parse(sessionStorage.getItem("lastTicket") || "null") as Ticket | null)
    : ticket;
  if (!stored) return <p className="muted">No ticket selected</p>;
  return (
    <div>
      <p className="brand">Ticket</p>
      <div className="card">
        <div>{stored.ticket_number}</div>
        <div>{stored.amount_display}</div>
        {stored.booked_at && (
          <p className="ticket-stamp">Purchased {formatPurchasedAt(stored.booked_at)}</p>
        )}
        <p className="muted">Show this QR to the conductor</p>
        <img
          className="ticket-qr"
          src={ticketQrImageUrl(stored.qr_payload)}
          alt="Ticket QR"
          width={220}
          height={220}
        />
        <div className="qr">{stored.qr_payload}</div>
        {stored.legs.map((l) => (
          <div key={l.sequence} className="row">
            <span>
              {l.sequence}. {l.leg_type}
              {l.route_code ? ` ${l.route_code}` : ""} {l.from_stop?.name} → {l.to_stop?.name}
              {l.leg_type === "WALK" && l.walk_meters != null ? ` · ${l.walk_meters}m` : ""}
            </span>
            <span>{l.leg_type === "WALK" ? "₹0" : `₹${(l.amount_paise / 100).toFixed(0)}`}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function App() {
  const loggedIn = isLoggedIn();
  return (
    <div className="shell">
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <Home />
            </RequireAuth>
          }
        />
        <Route
          path="/plan"
          element={
            <RequireAuth>
              <PlanPage />
            </RequireAuth>
          }
        />
        <Route
          path="/tickets"
          element={
            <RequireAuth>
              <Tickets />
            </RequireAuth>
          }
        />
        <Route
          path="/ticket"
          element={
            <RequireAuth>
              <TicketFromNav />
            </RequireAuth>
          }
        />
        <Route
          path="/profile"
          element={
            <RequireAuth>
              <Profile />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to={loggedIn ? "/" : "/login"} replace />} />
      </Routes>
      {loggedIn && (
        <nav className="nav">
          <NavLink to="/" end>
            Home
          </NavLink>
          <NavLink to="/plan">Plan</NavLink>
          <NavLink to="/tickets">Tickets</NavLink>
          <NavLink to="/profile">Profile</NavLink>
        </nav>
      )}
    </div>
  );
}
