"""Phase 1 exit gate automated checks (US-T1-*)."""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.config_import import ConfigImportError, ConfigImportService
from app.services.razorpay_client import RazorpayClient


def _book(client: TestClient, headers: dict, lat: float = 12.9767, lng: float = 77.5713) -> dict:
    ctx = client.get("/api/v1/buses/DEMO001/context", params={"lat": lat, "lng": lng}).json()
    create = client.post(
        "/api/v1/journeys",
        headers=headers,
        json={
            "bus_code": "DEMO001",
            "from_stop_id": ctx["boarding_stop"]["id"],
            "to_stop_id": ctx["destinations"][-1]["stop"]["id"],
        },
    ).json()
    payment_id = f"pay_gate_{create['order_id'][-8:]}"
    sig = RazorpayClient.mock_signature(create["order_id"], payment_id)
    confirm = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": create["journey_id"],
            "razorpay_order_id": create["order_id"],
            "razorpay_payment_id": payment_id,
            "razorpay_signature": sig,
        },
    )
    return {"create": create, "confirm": confirm, "payment_id": payment_id, "sig": sig}


def test_confirm_sla_and_idempotency(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    times = []
    last = None
    for _ in range(5):
        r = _book(client, auth_headers)
        ms = float(r["confirm"].headers.get("X-TheBus-Confirm-Ms", "9999"))
        times.append(ms)
        assert r["confirm"].status_code == 200
        last = r
    assert max(times) < 2000
    # idempotent double confirm
    again = client.post(
        "/api/v1/payments/confirm",
        json={
            "journey_id": last["create"]["journey_id"],
            "razorpay_order_id": last["create"]["order_id"],
            "razorpay_payment_id": last["payment_id"],
            "razorpay_signature": last["sig"],
        },
    )
    assert again.status_code == 200
    assert again.json()["id"] == last["confirm"].json()["id"]


def test_invalid_bus(client: TestClient, seeded: Session) -> None:
    assert client.get("/api/v1/buses/INVALID/context").status_code == 404


def test_manual_boarding_fallback(client: TestClient, seeded: Session) -> None:
    # Far from all stops → falls back to first stop on route
    resp = client.get("/api/v1/buses/DEMO001/context", params={"lat": 0.0, "lng": 0.0})
    assert resp.status_code == 200
    assert resp.json()["boarding_stop"]["code"] == "MAJESTIC"


def test_current_past_and_legs(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    r = _book(client, auth_headers)
    ticket_id = r["confirm"].json()["id"]
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=auth_headers).json()
    assert len(detail["legs"]) >= 1
    assert "booked_at" in detail

    current = client.get("/api/v1/tickets", params={"scope": "current"}, headers=auth_headers).json()
    assert len(current) == 1
    assert current[0]["id"] == ticket_id
    assert current[0]["booked_at"]

    # second purchase → current is only the newest; past lists all
    r2 = _book(client, auth_headers)
    ticket_id_2 = r2["confirm"].json()["id"]
    current2 = client.get("/api/v1/tickets", params={"scope": "current"}, headers=auth_headers).json()
    assert len(current2) == 1
    assert current2[0]["id"] == ticket_id_2

    past = client.get("/api/v1/tickets", params={"scope": "past"}, headers=auth_headers).json()
    past_ids = {t["id"] for t in past}
    assert ticket_id in past_ids and ticket_id_2 in past_ids
    assert all("booked_at" in t for t in past)


def test_config_reimport_updates_fare(client: TestClient, seeded: Session, tmp_path: Path) -> None:
    for name in ("stops.csv", "routes.csv", "route_stops.csv", "buses.csv"):
        (tmp_path / name).write_text(
            (Path(__file__).resolve().parents[2] / "config" / "bengaluru" / name).read_text(
                encoding="utf-8"
            ),
            encoding="utf-8",
        )
    (tmp_path / "fares.csv").write_text(
        "route_code,from_stop_code,to_stop_code,amount_rupees\n"
        "335E,MAJESTIC,SILK,15\n"
        "335E,MAJESTIC,ECITY,99\n"
        "335E,SILK,ECITY,20\n",
        encoding="utf-8",
    )
    ConfigImportService(seeded).import_dir(tmp_path)
    ctx = client.get(
        "/api/v1/buses/DEMO001/context", params={"lat": 12.9767, "lng": 77.5713}
    ).json()
    ecity = next(d for d in ctx["destinations"] if d["stop"]["code"] == "ECITY")
    assert ecity["amount_paise"] == 9900


def test_invalid_csv_rejected(db_session: Session, tmp_path: Path) -> None:
    (tmp_path / "stops.csv").write_text("stop_code,name,lat,lng\nA,A,1,1\n", encoding="utf-8")
    (tmp_path / "routes.csv").write_text("route_code,name\nR1,R\n", encoding="utf-8")
    (tmp_path / "route_stops.csv").write_text(
        "route_code,stop_code,sequence\nR1,A,1\n", encoding="utf-8"
    )
    (tmp_path / "buses.csv").write_text(
        "bus_code,route_code,active\nB1,R1,true\n", encoding="utf-8"
    )
    (tmp_path / "fares.csv").write_text(
        "route_code,from_stop_code,to_stop_code,amount_rupees\nR1,A,MISSING,10\n",
        encoding="utf-8",
    )
    try:
        ConfigImportService(db_session).import_dir(tmp_path)
        raised = False
    except ConfigImportError:
        raised = True
    assert raised


def test_client_amount_ignored(client: TestClient, seeded: Session, auth_headers: dict) -> None:
    ctx = client.get(
        "/api/v1/buses/DEMO001/context", params={"lat": 12.9767, "lng": 77.5713}
    ).json()
    create = client.post(
        "/api/v1/journeys",
        headers=auth_headers,
        json={
            "bus_code": "DEMO001",
            "from_stop_id": ctx["boarding_stop"]["id"],
            "to_stop_id": ctx["destinations"][0]["stop"]["id"],
            "amount_paise": 1,  # ignored by schema / server
        },
    ).json()
    assert create["amount_paise"] == ctx["destinations"][0]["amount_paise"]
