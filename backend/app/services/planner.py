from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.planner_cache import PlannerCache
from app.repositories.transit import TransitRepository, haversine_m
from app.schemas.planner import (
    PlanJourneyRequest,
    PlanJourneyResponse,
    PlanLegOut,
    StopRef,
)


class GoogleRoutesClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._mock = not settings.google_routes_api_key

    def compute_transit_route(
        self, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
    ) -> list[dict[str, Any]]:
        if self._mock:
            return self._mock_steps(origin_lat, origin_lng, dest_lat, dest_lng)
        url = "https://routes.googleapis.com/directions/v2:computeRoutes"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.settings.google_routes_api_key,
            "X-Goog-FieldMask": "routes.legs.steps,routes.legs.distanceMeters,routes.legs.duration",
        }
        body = {
            "origin": {"location": {"latLng": {"latitude": origin_lat, "longitude": origin_lng}}},
            "destination": {
                "location": {"latLng": {"latitude": dest_lat, "longitude": dest_lng}}
            },
            "travelMode": "TRANSIT",
        }
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, headers=headers, json=body)
            if resp.status_code >= 400:
                raise HTTPException(status_code=503, detail="Planner upstream failure")
            data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            raise HTTPException(status_code=409, detail="No transit route found")
        steps = []
        for leg in routes[0].get("legs", []):
            steps.extend(leg.get("steps", []))
        return steps

    def _mock_steps(
        self, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
    ) -> list[dict[str, Any]]:
        """Deterministic demo corridor for local unit tests (Majestic → EC via Silk)."""
        return [
            {
                "travelMode": "TRANSIT",
                "transitDetails": {
                    "stopDetails": {
                        "departureStop": {
                            "name": "Kempegowda Bus Station",
                            "location": {"latLng": {"latitude": 12.9767, "longitude": 77.5713}},
                        },
                        "arrivalStop": {
                            "name": "Silk Board",
                            "location": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
                        },
                    },
                    "transitLine": {"nameShort": "335E", "name": "Majestic - Electronic City"},
                },
                "navigationInstruction": {"instructions": "Board 335E towards Electronic City"},
            },
            {
                "travelMode": "WALK",
                "distanceMeters": 350,
                "staticDuration": "300s",
                "polyline": {"encodedPolyline": "mock_walk"},
                "navigationInstruction": {"instructions": "Walk to connecting stand"},
                "startLocation": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
                "endLocation": {"latLng": {"latitude": 12.9180, "longitude": 77.6245}},
            },
            {
                "travelMode": "TRANSIT",
                "transitDetails": {
                    "stopDetails": {
                        "departureStop": {
                            "name": "Silk Board",
                            "location": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
                        },
                        "arrivalStop": {
                            "name": "Electronic City",
                            "location": {"latLng": {"latitude": 12.8452, "longitude": 77.6600}},
                        },
                    },
                    "transitLine": {"nameShort": "335E", "name": "Majestic - Electronic City"},
                },
                "navigationInstruction": {"instructions": "Board 335E to Electronic City"},
            },
        ]


class PlannerService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        google: GoogleRoutesClient | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.transit = TransitRepository(db)
        self.google = google or GoogleRoutesClient(settings)

    def plan(self, req: PlanJourneyRequest) -> PlanJourneyResponse:
        cache_key = self._cache_key(req)
        cached = self._get_cache(cache_key)
        if cached:
            return PlanJourneyResponse.model_validate(cached)

        steps = self.google.compute_transit_route(
            req.origin.lat, req.origin.lng, req.destination.lat, req.destination.lng
        )
        legs: list[PlanLegOut] = []
        seq = 1
        payable = True
        total = 0
        for step in steps:
            mode = (step.get("travelMode") or "").upper()
            if mode == "WALK" or step.get("travelMode") == "WALK":
                walk_m = int(step.get("distanceMeters") or 0)
                dur = step.get("staticDuration") or "0s"
                walk_s = int(str(dur).rstrip("s") or 0)
                start = step.get("startLocation", {}).get("latLng", {})
                end = step.get("endLocation", {}).get("latLng", {})
                legs.append(
                    PlanLegOut(
                        sequence=seq,
                        leg_type="WALK",
                        from_stop=StopRef(
                            name="Walk start",
                            lat=start.get("latitude"),
                            lng=start.get("longitude"),
                        ),
                        to_stop=StopRef(
                            name="Walk end",
                            lat=end.get("latitude"),
                            lng=end.get("longitude"),
                        ),
                        amount_paise=0,
                        walk_meters=walk_m,
                        walk_seconds=walk_s,
                        polyline=(step.get("polyline") or {}).get("encodedPolyline"),
                        instructions=(step.get("navigationInstruction") or {}).get(
                            "instructions", "Walk"
                        ),
                    )
                )
                seq += 1
                continue

            details = step.get("transitDetails") or {}
            stop_details = details.get("stopDetails") or {}
            dep = stop_details.get("departureStop") or {}
            arr = stop_details.get("arrivalStop") or {}
            line = details.get("transitLine") or {}
            line_name = line.get("nameShort") or line.get("name") or ""
            from_stop = self._match_stop(dep)
            to_stop = self._match_stop(arr)
            route = self._match_route(line_name)
            amount = 0
            route_id = None
            route_code = None
            if route and from_stop and to_stop:
                route_id = route.id
                route_code = route.code
                fare = self.transit.get_fare(route.id, from_stop.id, to_stop.id)
                if fare:
                    amount = fare.amount_paise
                    total += amount
                else:
                    payable = False
            else:
                payable = False

            legs.append(
                PlanLegOut(
                    sequence=seq,
                    leg_type="BUS",
                    route_id=route_id,
                    route_code=route_code,
                    google_line_name=line_name,
                    from_stop=StopRef(
                        id=from_stop.id if from_stop else None,
                        code=from_stop.code if from_stop else None,
                        name=dep.get("name") or (from_stop.name if from_stop else "Unknown"),
                        lat=(dep.get("location") or {}).get("latLng", {}).get("latitude"),
                        lng=(dep.get("location") or {}).get("latLng", {}).get("longitude"),
                    ),
                    to_stop=StopRef(
                        id=to_stop.id if to_stop else None,
                        code=to_stop.code if to_stop else None,
                        name=arr.get("name") or (to_stop.name if to_stop else "Unknown"),
                        lat=(arr.get("location") or {}).get("latLng", {}).get("latitude"),
                        lng=(arr.get("location") or {}).get("latLng", {}).get("longitude"),
                    ),
                    amount_paise=amount,
                    instructions=(step.get("navigationInstruction") or {}).get(
                        "instructions", f"Board {line_name}"
                    ),
                )
            )
            seq += 1

        if not any(l.leg_type == "BUS" for l in legs):
            payable = False

        resp = PlanJourneyResponse(
            planner_engine=self.settings.planner_engine,
            legs=legs,
            total_amount_paise=total if payable else total,
            amount_display=f"₹{total / 100:.0f}",
            payable=payable and total > 0,
        )
        self._set_cache(cache_key, resp.model_dump(mode="json"))
        return resp

    def _match_stop(self, google_stop: dict[str, Any]):
        loc = (google_stop.get("location") or {}).get("latLng") or {}
        lat, lng = loc.get("latitude"), loc.get("longitude")
        name = (google_stop.get("name") or "").lower()
        best = None
        best_d = 250.0
        for stop in self.transit.list_stops():
            if name and name in stop.name.lower():
                return stop
            if lat is None or lng is None:
                continue
            d = haversine_m(float(lat), float(lng), stop.lat, stop.lng)
            if d < best_d:
                best_d = d
                best = stop
        return best

    def _match_route(self, line_name: str):
        if not line_name:
            return None
        alias = self.transit.get_route_alias(line_name)
        code = alias.route_code if alias else line_name
        return self.transit.get_route_by_code(code)

    def _cache_key(self, req: PlanJourneyRequest) -> str:
        bucket = int(datetime.now(UTC).timestamp() // 600)
        raw = f"{req.origin.lat:.4f},{req.origin.lng:.4f}->{req.destination.lat:.4f},{req.destination.lng:.4f}:{bucket}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def _get_cache(self, key: str) -> dict | None:
        row = self.db.query(PlannerCache).filter(PlannerCache.cache_key == key).one_or_none()
        if not row:
            return None
        if row.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
            return None
        return json.loads(row.plan_json)

    def _set_cache(self, key: str, plan: dict) -> None:
        existing = self.db.query(PlannerCache).filter(PlannerCache.cache_key == key).one_or_none()
        expires = datetime.now(UTC) + timedelta(minutes=15)
        payload = json.dumps(plan)
        if existing:
            existing.plan_json = payload
            existing.expires_at = expires
        else:
            self.db.add(PlannerCache(cache_key=key, plan_json=payload, expires_at=expires))
        self.db.commit()
