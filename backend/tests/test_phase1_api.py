from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.config_import import ConfigImportError, ConfigImportService
from app.services.razorpay_client import RazorpayClient


def test_import_seed(seeded: Session) -> None:
    from app.models.bus import Bus
    from app.models.fare import Fare
    from app.models.stop import Stop

    assert seeded.query(Bus).filter(Bus.bus_code == "DEMO001").one()
    assert seeded.query(Bus).filter(Bus.active.is_(True)).count() == 13
    assert seeded.query(Stop).count() == 21
    assert seeded.query(Fare).count() >= 100


def test_list_buses(client: TestClient, seeded: Session) -> None:
    resp = client.get("/api/v1/buses")
    assert resp.status_code == 200
    buses = resp.json()["buses"]
    assert len(buses) == 13
    codes = {b["bus_code"] for b in buses}
    assert {"DEMO001", "DEMO006", "DEMO007", "DEMO011", "DEMO013"} <= codes
    assert any(b["route"]["code"] == "500DR" for b in buses)
    assert any(b["route"]["code"] == "43R" for b in buses)


def test_import_rejects_bad_fare(db_session: Session, tmp_path: Path) -> None:
    for name, content in {
        "stops.csv": "stop_code,name,lat,lng\nA,A,1,1\nB,B,2,2\n",
        "routes.csv": "route_code,name\nR1,Route\n",
        "route_stops.csv": "route_code,stop_code,sequence\nR1,A,1\nR1,B,2\n",
        "buses.csv": "bus_code,route_code,active\nB1,R1,true\n",
        "fares.csv": "route_code,from_stop_code,to_stop_code,amount_rupees\nR1,B,A,10\n",
    }.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    with pytest.raises(ConfigImportError):
        ConfigImportService(db_session).import_dir(tmp_path)


def test_bus_stops_list(client: TestClient, seeded: Session) -> None:
    resp = client.get("/api/v1/buses/DEMO001/stops")
    assert resp.status_code == 200
    data = resp.json()
    assert data["bus_code"] == "DEMO001"
    assert len(data["stops"]) == 10
    assert data["stops"][0]["code"] == "MAJESTIC"
    assert data["stops"][-1]["code"] == "ECITY"


def test_bus_context(client: TestClient, seeded: Session) -> None:
    resp = client.get("/api/v1/buses/DEMO001/context", params={"lat": 12.9177, "lng": 77.6238})
    assert resp.status_code == 200
    data = resp.json()
    assert data["bus_code"] == "DEMO001"
    assert data["boarding_stop"]["code"] == "SILK"
    assert len(data["route_stops"]) == 10
    assert len(data["destinations"]) >= 1
    assert data["destinations"][-1]["stop"]["code"] == "ECITY"
    assert data["destinations"][-1]["amount_paise"] == 2500  # SILK → ECITY ~₹25


def test_bus_context_boarding_stop_id(client: TestClient, seeded: Session) -> None:
    stops = client.get("/api/v1/buses/DEMO001/stops").json()["stops"]
    madivala = next(s for s in stops if s["code"] == "MADIVALA")
    resp = client.get(
        "/api/v1/buses/DEMO001/context",
        params={"boarding_stop_id": madivala["id"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["boarding_stop"]["code"] == "MADIVALA"
    assert all(d["stop"]["code"] != "MAJESTIC" for d in data["destinations"])
    assert data["destinations"][0]["amount_paise"] > 0


def test_bus_context_unknown(client: TestClient, seeded: Session) -> None:
    assert client.get("/api/v1/buses/NOPE/context").status_code == 404


def test_journey_pay_ticket_flow(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    ctx = client.get(
        "/api/v1/buses/DEMO001/context",
        params={"boarding_stop_id": client.get("/api/v1/buses/DEMO001/stops").json()["stops"][0]["id"]},
    ).json()
    from_id = ctx["boarding_stop"]["id"]
    to_id = ctx["destinations"][-1]["stop"]["id"]
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={"bus_code": "DEMO001", "from_stop_id": from_id, "to_stop_id": to_id},
    )
    assert create.status_code == 200
    body = create.json()
    assert body["amount_paise"] == 5000  # MAJESTIC → ECITY ~₹50 (BMTC-inspired seed)
    assert body["payment_mode"] == "mock"
    order_id = body["order_id"]
    journey_id = body["journey_id"]

    status = client.get(f"/api/v1/journeys/{journey_id}", headers=auth_headers)
    assert status.status_code == 200
    assert status.json()["status"] == "PENDING_PAYMENT"
    assert status.json()["ticket"] is None

    payment_id = "pay_test_1"
    sig = RazorpayClient.mock_signature(order_id, payment_id)
    confirm = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": journey_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": sig,
        },
    )
    assert confirm.status_code == 200
    ticket = confirm.json()
    assert ticket["total_amount_paise"] == 5000
    assert len(ticket["legs"]) == 1
    assert "X-TheBus-Confirm-Ms" in confirm.headers

    status2 = client.get(f"/api/v1/journeys/{journey_id}", headers=auth_headers)
    assert status2.json()["ticket"]["ticket_number"] == ticket["ticket_number"]
    assert status2.json()["payment_status"] == "PAID"

    # idempotent
    confirm2 = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": journey_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": sig,
        },
    )
    assert confirm2.status_code == 200
    assert confirm2.json()["id"] == ticket["id"]

    current = client.get("/api/v1/tickets", params={"scope": "current"}, headers=auth_headers)
    assert current.status_code == 200
    assert len(current.json()) == 1


def test_bad_signature_rejected(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    ctx = client.get("/api/v1/buses/DEMO001/context", params={"lat": 12.9767, "lng": 77.5713}).json()
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={
            "bus_code": "DEMO001",
            "from_stop_id": ctx["boarding_stop"]["id"],
            "to_stop_id": ctx["destinations"][0]["stop"]["id"],
        },
    ).json()
    bad = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": create["journey_id"],
            "razorpay_order_id": create["order_id"],
            "razorpay_payment_id": "pay_x",
            "razorpay_signature": "deadbeef",
        },
    )
    assert bad.status_code == 400


def test_webhook_issues_ticket(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    import json

    ctx = client.get("/api/v1/buses/DEMO001/context", params={"lat": 12.9767, "lng": 77.5713}).json()
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={
            "bus_code": "DEMO001",
            "from_stop_id": ctx["boarding_stop"]["id"],
            "to_stop_id": ctx["destinations"][0]["stop"]["id"],
        },
    ).json()
    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {"id": "pay_wh_1", "order_id": create["order_id"]},
            }
        },
    }
    raw = json.dumps(payload).encode()
    sig = RazorpayClient.mock_webhook_signature(raw)
    resp = client.post(
        "/api/v1/payments/webhook",
        content=raw,
        headers={"X-Razorpay-Signature": sig, "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] in {"issued", "ok"}


def test_plan_and_multi_leg(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    plan = client.post(
        "/api/v1/journeys/plan",
        json={
            "origin": {"lat": 12.9767, "lng": 77.5713},
            "destination": {"lat": 12.8452, "lng": 77.6600},
        },
    )
    assert plan.status_code == 200
    data = plan.json()
    assert data["payable"] is True
    assert data.get("unpriced_bus_legs") == []
    assert any(l["leg_type"] == "WALK" for l in data["legs"])
    assert data["total_amount_paise"] > 0
    assert data["planner_engine"] == "google"

    legs_in = []
    for leg in data["legs"]:
        legs_in.append(
            {
                "sequence": leg["sequence"],
                "leg_type": leg["leg_type"],
                "route_id": leg.get("route_id"),
                "from_stop_id": leg["from_stop"].get("id"),
                "to_stop_id": leg["to_stop"].get("id"),
                "amount_paise": leg["amount_paise"],
                "walk_meters": leg.get("walk_meters"),
                "walk_seconds": leg.get("walk_seconds"),
                "polyline": leg.get("polyline"),
                "instructions": leg.get("instructions") or "",
                "google_line_name": leg.get("google_line_name"),
            }
        )
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={
            "source": "plan",
            "legs": legs_in,
            "total_amount_paise": data["total_amount_paise"],
        },
    )
    assert create.status_code == 200
    order_id = create.json()["order_id"]
    journey_id = create.json()["journey_id"]
    payment_id = "pay_plan_1"
    sig = RazorpayClient.mock_signature(order_id, payment_id)
    ticket = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": journey_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": sig,
        },
    ).json()
    assert len(ticket["legs"]) >= 2


def test_plan_internal_fallback_when_google_fails(
    client: TestClient, seeded: Session, auth_headers: dict
) -> None:
    """When Google raises 503/409, planner uses Neon graph (engine=internal)."""
    from unittest.mock import patch

    from fastapi import HTTPException

    from app.services.planner import GoogleRoutesClient

    def _fail_google(self, *args, **kwargs):  # noqa: ANN001
        raise HTTPException(status_code=503, detail="Planner upstream failure: test")

    with patch.object(GoogleRoutesClient, "compute_transit_route", _fail_google):
        plan = client.post(
            "/api/v1/journeys/plan",
            json={
                "origin": {"lat": 12.9767, "lng": 77.5713},
                "destination": {"lat": 12.8452, "lng": 77.6600},
            },
        )
    assert plan.status_code == 200, plan.text
    data = plan.json()
    assert data["planner_engine"] == "internal"
    assert data["payable"] is True
    assert data["total_amount_paise"] > 0
    assert data.get("unpriced_bus_legs") == []
    assert any(l["leg_type"] == "BUS" and l.get("route_code") == "335E" for l in data["legs"])

    # Approve & pay still works on internal plan
    legs_in = []
    for leg in data["legs"]:
        legs_in.append(
            {
                "sequence": leg["sequence"],
                "leg_type": leg["leg_type"],
                "route_id": leg.get("route_id"),
                "from_stop_id": leg["from_stop"].get("id"),
                "to_stop_id": leg["to_stop"].get("id"),
                "amount_paise": leg["amount_paise"],
                "walk_meters": leg.get("walk_meters"),
                "walk_seconds": leg.get("walk_seconds"),
                "polyline": leg.get("polyline"),
                "instructions": leg.get("instructions") or "",
                "google_line_name": leg.get("google_line_name"),
            }
        )
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={
            "source": "plan",
            "legs": legs_in,
            "total_amount_paise": data["total_amount_paise"],
        },
    )
    assert create.status_code == 200, create.text


def test_plan_internal_multileg_via_common_stop(
    client: TestClient, seeded: Session
) -> None:
    """Banashankari → Electronic City is not on one route → transfer at Silk Board."""
    from unittest.mock import patch

    from fastapi import HTTPException

    from app.services.planner import GoogleRoutesClient

    def _fail_google(self, *args, **kwargs):  # noqa: ANN001
        raise HTTPException(status_code=503, detail="no google")

    with patch.object(GoogleRoutesClient, "compute_transit_route", _fail_google):
        plan = client.post(
            "/api/v1/journeys/plan",
            json={
                # Banashankari TTMC → Electronic City
                "origin": {"lat": 12.9255, "lng": 77.5468},
                "destination": {"lat": 12.8452, "lng": 77.6600},
            },
        )
    assert plan.status_code == 200, plan.text
    data = plan.json()
    assert data["planner_engine"] == "internal"
    assert data["payable"] is True
    bus_legs = [l for l in data["legs"] if l["leg_type"] == "BUS"]
    assert len(bus_legs) >= 2, data["legs"]
    codes = {l.get("route_code") for l in bus_legs}
    assert "500D" in codes
    assert "335E" in codes or "356C" in codes


def test_plan_internal_three_to_four_legs_cheapest(
    client: TestClient, seeded: Session
) -> None:
    """Yelahanka → Electronic City needs 3+ BUS legs; planner picks lowest total fare."""
    from unittest.mock import patch

    from fastapi import HTTPException

    from app.services.planner import GoogleRoutesClient

    def _fail_google(self, *args, **kwargs):  # noqa: ANN001
        raise HTTPException(status_code=503, detail="no google")

    with patch.object(GoogleRoutesClient, "compute_transit_route", _fail_google):
        plan = client.post(
            "/api/v1/journeys/plan",
            json={
                "origin": {"lat": 13.1007, "lng": 77.5963},  # Yelahanka
                "destination": {"lat": 12.8452, "lng": 77.6600},  # Electronic City
            },
        )
    assert plan.status_code == 200, plan.text
    data = plan.json()
    assert data["planner_engine"] == "internal"
    assert data["payable"] is True
    bus_legs = [l for l in data["legs"] if l["leg_type"] == "BUS"]
    assert len(bus_legs) >= 3, data["legs"]
    assert data["total_amount_paise"] > 0
    # Feasibility snapshot for demos / docs (ASCII only — Windows consoles)
    path_txt = " | ".join(
        f"{l['route_code']} {l['from_stop']['code']}->{l['to_stop']['code']} Rs{l['amount_paise'] // 100}"
        for l in bus_legs
    )
    print(f"Yelahanka->EC path: {path_txt} total_paise={data['total_amount_paise']}")


def test_login_profile_and_user_scoped_tickets(client: TestClient, seeded: Session) -> None:
    from tests.conftest import load_seed_login

    username, password = load_seed_login()
    bad = client.post("/api/v1/auth/login", json={"username": username, "password": "wrong"})
    assert bad.status_code == 401

    login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]
    user_id = login.json()["user_id"]
    assert login.json()["username"] == username
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user_id"] == user_id
    assert me.json()["display_name"] == "Demo Rider"

    stops = client.get("/api/v1/buses/DEMO001/stops").json()["stops"]
    create = client.post(
        "/api/v1/journeys",
        headers=headers,
        json={
            "bus_code": "DEMO001",
            "from_stop_id": stops[0]["id"],
            "to_stop_id": stops[-1]["id"],
        },
    ).json()
    from app.models.payment import Payment
    from app.models.journey import Journey
    from uuid import UUID

    journey = seeded.get(Journey, UUID(create["journey_id"]))
    assert journey is not None
    assert str(journey.user_id) == user_id
    payment = seeded.query(Payment).filter(Payment.journey_id == journey.id).one()
    assert str(payment.user_id) == user_id

    sig = RazorpayClient.mock_signature(create["order_id"], "pay_login_1")
    client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": create["journey_id"],
            "razorpay_order_id": create["order_id"],
            "razorpay_payment_id": "pay_login_1",
            "razorpay_signature": sig,
        },
    )
    current = client.get("/api/v1/tickets", params={"scope": "current"}, headers=headers)
    assert current.status_code == 200
    assert len(current.json()) == 1
