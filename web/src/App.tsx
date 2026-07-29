import { NavLink, Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { useEffect, useState } from "react";
import {
  api,
  BusContext,
  BusItem,
  openRazorpayCheckout,
  Plan,
  Ticket,
  ticketQrImageUrl,
} from "./api";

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
      <p className="muted">Select bus → From → To → pay (Checkout QR when Razorpay keys set)</p>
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
        disabled={loading || buses.length === 0}
      >
        {buses.length === 0 && <option value="">Loading buses…</option>}
        {buses.map((b) => (
          <option key={b.bus_code} value={b.bus_code}>
            {b.bus_code} — {b.route.code} {b.route.name}
          </option>
        ))}
      </select>
      <button type="button" onClick={() => loadBus()} disabled={loading || !code.trim()}>
        Load route
      </button>
      {err && <p className="muted">{err}</p>}
      {payHint && <p className="muted">{payHint}</p>}
      {stops.length > 0 && (
        <div className="card">
          <div className="muted">{routeLabel}</div>
          <label className="muted" htmlFor="from-stop">
            From (current / boarding)
          </label>
          <select id="from-stop" value={fromId} onChange={(e) => onFromChange(e.target.value)} disabled={loading}>
            {stops.map((s) => (
              <option key={s.id} value={s.id}>
                {s.sequence != null ? `${s.sequence}. ` : ""}
                {s.name}
              </option>
            ))}
          </select>
          {ctx && (
            <>
              <p className="muted" style={{ marginTop: 12 }}>
                To (destination) — tap fare to pay
              </p>
              {ctx.destinations.length === 0 && <p className="muted">No destinations ahead on this route.</p>}
              {ctx.destinations.map((d) => (
                <div className="row" key={d.stop.id}>
                  <span>{d.stop.name}</span>
                  <button type="button" style={{ width: "auto" }} disabled={loading} onClick={() => pay(d.stop.id)}>
                    {d.amount_display}
                  </button>
                </div>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function PlanPage() {
  const [params] = useSearchParams();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const nav = useNavigate();
  const from = params.get("from");
  const to = params.get("to");

  useEffect(() => {
    if (!from || !to) return;
    const [olat, olng] = from.split(",").map(Number);
    const [dlat, dlng] = to.split(",").map(Number);
    api
      .plan({ lat: olat, lng: olng }, { lat: dlat, lng: dlng })
      .then(setPlan)
      .catch((e) => setErr(String(e)));
  }, [from, to]);

  async function runDefault() {
    try {
      setPlan(await api.plan({ lat: 12.9767, lng: 77.5713 }, { lat: 12.8452, lng: 77.66 }));
      setErr(null);
    } catch (e) {
      setErr(String(e));
    }
  }

  async function checkout() {
    if (!plan?.payable) return;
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
  }

  return (
    <div>
      <p className="brand">Plan</p>
      <p className="muted">Deep link: /plan?from=lat,lng&amp;to=lat,lng</p>
      <button type="button" onClick={runDefault}>Plan Majestic → Electronic City</button>
      {err && <p className="muted">{err}</p>}
      {plan && (
        <div className="card">
          <div>
            {plan.amount_display} · payable={String(plan.payable)}
          </div>
          {plan.legs.map((l) => (
            <div className="row" key={l.sequence}>
              <span>
                {l.sequence}. {l.leg_type} {l.from_stop.name} → {l.to_stop.name}
              </span>
              <span>₹{(l.amount_paise / 100).toFixed(0)}</span>
            </div>
          ))}
          <button type="button" disabled={!plan.payable} onClick={checkout}>
            Pay cumulative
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
  const stored = !ticket ? (JSON.parse(sessionStorage.getItem("lastTicket") || "null") as Ticket | null) : ticket;
  if (!stored) return <p className="muted">No ticket selected</p>;
  return (
    <div>
      <p className="brand">Ticket</p>
      <div className="card">
        <div>{stored.ticket_number}</div>
        <div>{stored.amount_display}</div>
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
              {l.sequence}. {l.leg_type} {l.from_stop?.name} → {l.to_stop?.name}
            </span>
            <span>₹{(l.amount_paise / 100).toFixed(0)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function App() {
  return (
    <div className="shell">
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/plan" element={<PlanPage />} />
        <Route path="/tickets" element={<Tickets />} />
        <Route path="/ticket" element={<TicketFromNav />} />
      </Routes>
      <nav className="nav">
        <NavLink to="/" end>
          Home
        </NavLink>
        <NavLink to="/plan">Plan</NavLink>
        <NavLink to="/tickets">Tickets</NavLink>
      </nav>
    </div>
  );
}
