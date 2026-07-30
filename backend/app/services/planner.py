"""
Phase 2 journey planner.

Google Routes API (TRANSIT) answers: which buses and stops between A → B?
If Google is unavailable (no key / 503 / empty), InternalPlanner searches Neon route_stops.
TheBus answers: how much does each BUS leg cost (from Neon fares) and the cumulative total?
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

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
from app.services.internal_planner import InternalPlanner

# Fields we need back from Google (billing is based on the mask — request only what we use).
# Docs: https://developers.google.com/maps/documentation/routes/transit-route
_TRANSIT_FIELD_MASK = ",".join(
    [
        "routes.legs.steps.travelMode",
        "routes.legs.steps.transitDetails",
        "routes.legs.steps.distanceMeters",
        "routes.legs.steps.staticDuration",
        "routes.legs.steps.polyline",
        "routes.legs.steps.navigationInstruction",
        "routes.legs.steps.startLocation",
        "routes.legs.steps.endLocation",
    ]
)


class PlannerUpstreamError(Exception):
    """Google Routes failed or is unavailable — PlannerService should fall back to internal."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class GoogleRoutesClient:
    """HTTP client for Google Routes API computeRoutes (TRANSIT / BUS)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def compute_transit_route(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        departure_time: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Call Google and return the flat list of *steps* from the first route.

        Raises:
          PlannerUpstreamError if API key missing, Google HTTP error, or no routes
          (so PlannerService can fall back to InternalPlanner without leaking 503 to the UI).
        """
        api_key = (self.settings.google_routes_api_key or "").strip()
        if not api_key:
            raise PlannerUpstreamError(
                "GOOGLE_ROUTES_API_KEY is not set — using internal Neon planner"
            )

        # --- DISABLED mock path (kept for learning / emergency offline UI only) ---
        # Previously, when the key was empty we returned a fake Majestic→Silk→EC
        # corridor via `_mock_steps(...)`. Phase 2 requires real Google Transit.
        # To temporarily re-enable for offline UI work only:
        #   1. Uncomment the two lines below
        #   2. Uncomment `_mock_steps` at the bottom of this class
        # if not api_key:
        #     return self._mock_steps(origin_lat, origin_lng, dest_lat, dest_lng)
        # --- end disabled mock ---

        url = "https://routes.googleapis.com/directions/v2:computeRoutes"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": _TRANSIT_FIELD_MASK,
        }
        # Prefer bus over metro/train for TheBus ticketing.
        body: dict[str, Any] = {
            "origin": {"location": {"latLng": {"latitude": origin_lat, "longitude": origin_lng}}},
            "destination": {
                "location": {"latLng": {"latitude": dest_lat, "longitude": dest_lng}}
            },
            "travelMode": "TRANSIT",
            "transitPreferences": {
                "allowedTravelModes": ["BUS"],
            },
        }
        # Optional RFC3339 departure, e.g. "2026-07-30T10:00:00Z"
        if departure_time:
            body["departureTime"] = departure_time

        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise PlannerUpstreamError(f"Planner upstream network error: {exc}") from exc

        if resp.status_code >= 400:
            detail = "Planner upstream failure"
            try:
                err = resp.json()
                msg = (err.get("error") or {}).get("message") or err.get("message")
                if msg:
                    detail = f"Planner upstream failure: {msg}"
            except Exception:  # noqa: BLE001
                detail = f"Planner upstream failure (HTTP {resp.status_code})"
            raise PlannerUpstreamError(detail)

        data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            raise PlannerUpstreamError("No transit route found from Google")

        # Google returns routes → legs → steps. We flatten steps for matching/pricing.
        steps: list[dict[str, Any]] = []
        for leg in routes[0].get("legs", []):
            steps.extend(leg.get("steps", []))
        return steps

    # ------------------------------------------------------------------
    # COMMENTED MOCK — do not delete (learning / offline reference)
    # ------------------------------------------------------------------
    # What this was: a hard-coded Majestic → Silk Board → Electronic City
    # walk+bus corridor so Plan worked without a Google key.
    # Why disabled: product now uses real Google Transit for bus codes + stops.
    # How to re-enable temporarily: uncomment this method and the call site above.
    #
    # def _mock_steps(
    #     self, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
    # ) -> list[dict[str, Any]]:
    #     """Deterministic demo corridor (Majestic → EC via Silk). NOT used in production."""
    #     return [
    #         {
    #             "travelMode": "TRANSIT",
    #             "transitDetails": {
    #                 "stopDetails": {
    #                     "departureStop": {
    #                         "name": "Kempegowda Bus Station",
    #                         "location": {"latLng": {"latitude": 12.9767, "longitude": 77.5713}},
    #                     },
    #                     "arrivalStop": {
    #                         "name": "Silk Board",
    #                         "location": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
    #                     },
    #                 },
    #                 "transitLine": {"nameShort": "335E", "name": "Majestic - Electronic City"},
    #             },
    #             "navigationInstruction": {"instructions": "Board 335E towards Electronic City"},
    #         },
    #         {
    #             "travelMode": "WALK",
    #             "distanceMeters": 350,
    #             "staticDuration": "300s",
    #             "polyline": {"encodedPolyline": "mock_walk"},
    #             "navigationInstruction": {"instructions": "Walk to connecting stand"},
    #             "startLocation": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
    #             "endLocation": {"latLng": {"latitude": 12.9180, "longitude": 77.6245}},
    #         },
    #         {
    #             "travelMode": "TRANSIT",
    #             "transitDetails": {
    #                 "stopDetails": {
    #                     "departureStop": {
    #                         "name": "Silk Board",
    #                         "location": {"latLng": {"latitude": 12.9177, "longitude": 77.6238}},
    #                     },
    #                     "arrivalStop": {
    #                         "name": "Electronic City",
    #                         "location": {"latLng": {"latitude": 12.8452, "longitude": 77.6600}},
    #                     },
    #                 },
    #                 "transitLine": {"nameShort": "335E", "name": "Majestic - Electronic City"},
    #             },
    #             "navigationInstruction": {"instructions": "Board 335E to Electronic City"},
    #         },
    #     ]


def _normalize_line_name(name: str) -> str:
    """Collapse spaces / case so '335e' and '335E' match aliases and route codes."""
    return re.sub(r"\s+", " ", (name or "").strip()).upper()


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
        """
        Prefer Google TRANSIT; on missing key / upstream failure / no route,
        fall back to InternalPlanner (Neon route_stops + fares).
        """
        cache_key = self._cache_key(req)
        cached = self._get_cache(cache_key)
        if cached:
            return PlanJourneyResponse.model_validate(cached)

        steps: list[dict[str, Any]] | None = None
        engine_pref = (self.settings.planner_engine or "google").strip().lower()

        # Billing / permission issues: set PLANNER_ENGINE=internal in .env to skip Google.
        if engine_pref != "internal":
            try:
                steps = self.google.compute_transit_route(
                    req.origin.lat,
                    req.origin.lng,
                    req.destination.lat,
                    req.destination.lng,
                    departure_time=req.departure_time,
                )
            except PlannerUpstreamError:
                steps = None
            except HTTPException:
                steps = None
            except Exception:  # noqa: BLE001
                steps = None

        if steps is not None:
            resp = self._plan_from_google_steps(steps)
        else:
            resp = InternalPlanner(self.db, self.settings).plan(
                req.origin.lat,
                req.origin.lng,
                req.destination.lat,
                req.destination.lng,
            )

        self._set_cache(cache_key, resp.model_dump(mode="json"))
        return resp

    def _plan_from_google_steps(self, steps: list[dict[str, Any]]) -> PlanJourneyResponse:
        """Match Google steps to Neon and price BUS legs."""
        legs: list[PlanLegOut] = []
        unpriced: list[int] = []
        seq = 1
        total = 0

        for step in steps:
            mode = (step.get("travelMode") or "").upper()

            # --- WALK transfer between buses (never adds to payable total) ---
            if mode == "WALK":
                walk_m = int(step.get("distanceMeters") or 0)
                dur = step.get("staticDuration") or "0s"
                walk_s = int(str(dur).rstrip("s") or 0)
                start = (step.get("startLocation") or {}).get("latLng") or {}
                end = (step.get("endLocation") or {}).get("latLng") or {}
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

            # --- TRANSIT step: treat as BUS for TheBus (we asked Google for BUS only) ---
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
            priced = False
            if route and from_stop and to_stop:
                route_id = route.id
                route_code = route.code
                fare = self.transit.get_fare(route.id, from_stop.id, to_stop.id)
                if fare:
                    amount = fare.amount_paise
                    total += amount
                    priced = True

            if not priced:
                unpriced.append(seq)

            legs.append(
                PlanLegOut(
                    sequence=seq,
                    leg_type="BUS",
                    route_id=route_id,
                    route_code=route_code,
                    google_line_name=line_name or None,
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

        has_bus = any(l.leg_type == "BUS" for l in legs)
        payable = has_bus and len(unpriced) == 0 and total > 0

        return PlanJourneyResponse(
            planner_engine="google",
            legs=legs,
            total_amount_paise=total,
            amount_display=f"₹{total / 100:.0f}",
            payable=payable,
            unpriced_bus_legs=unpriced,
        )

    def _match_stop(self, google_stop: dict[str, Any]):
        """
        Map a Google departure/arrival stop to our `stops` row.

        Prefer nearest stop within boarding_radius_meters (lat/lng).
        If none in radius, try fuzzy name containment as a last resort.
        """
        loc = (google_stop.get("location") or {}).get("latLng") or {}
        lat, lng = loc.get("latitude"), loc.get("longitude")
        name = (google_stop.get("name") or "").strip().lower()
        radius = float(self.settings.boarding_radius_meters or 250.0)

        best = None
        best_d = float("inf")
        stops = self.transit.list_stops()

        if lat is not None and lng is not None:
            for stop in stops:
                d = haversine_m(float(lat), float(lng), stop.lat, stop.lng)
                if d < best_d and d <= radius:
                    best_d = d
                    best = stop
            if best:
                return best

        # Fallback: substring name match (ops can tighten with more stop rows / aliases)
        if name:
            for stop in stops:
                sn = stop.name.lower()
                if name in sn or sn in name:
                    return stop
        return None

    def _match_route(self, line_name: str):
        """Map Google transitLine nameShort/name → our routes.code via aliases."""
        if not line_name:
            return None
        normalized = _normalize_line_name(line_name)
        alias = self.transit.get_route_alias(line_name) or self.transit.get_route_alias(normalized)
        # Also try case-insensitive scan of aliases when exact miss
        if not alias:
            alias = self.transit.find_route_alias_normalized(normalized)
        code = alias.route_code if alias else line_name
        route = self.transit.get_route_by_code(code)
        if route:
            return route
        return self.transit.get_route_by_code_normalized(normalized)

    def _cache_key(self, req: PlanJourneyRequest) -> str:
        # 10-minute time bucket + rounded coords → fewer duplicate Google billable calls
        # Bump "v2" when planner scoring rules change so stale cache is ignored.
        bucket = int(datetime.now(UTC).timestamp() // 600)
        raw = (
            f"v2:{req.origin.lat:.4f},{req.origin.lng:.4f}->"
            f"{req.destination.lat:.4f},{req.destination.lng:.4f}:{bucket}"
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    def _get_cache(self, key: str) -> dict | None:
        row = self.db.query(PlannerCache).filter(PlannerCache.cache_key == key).one_or_none()
        if not row:
            return None
        expires = row.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires < datetime.now(UTC):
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
