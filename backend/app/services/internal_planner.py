"""
Internal multi-leg planner (Neon-only fallback when Google fails).

Algorithm:
  1. Snap origin/destination lat/lng → nearest DB stops.
  2. Search all route combinations (same-route and transfers via common stops).
  3. Among every feasible path (up to PLANNER_MAX_TRANSFERS), pick the
     **lowest total fare**; ties → fewer transfers, then fewer hops.
  4. Price each BUS leg from `fares`; WALK only for nearby-stop transfers.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.route import Route
from app.models.stop import Stop
from app.repositories.transit import TransitRepository, haversine_m
from app.schemas.planner import PlanJourneyResponse, PlanLegOut, StopRef


@dataclass(frozen=True)
class _Hop:
    leg_type: str  # BUS | WALK
    route_id: UUID | None
    route_code: str | None
    from_stop: Stop
    to_stop: Stop
    amount_paise: int
    walk_meters: int | None = None


@dataclass(order=True)
class _Node:
    """Dijkstra frontier: cheapest fare first, then fewer transfers."""

    fare: int
    transfers: int
    tie: int
    stop_id: UUID = field(compare=False)
    via_route_id: UUID | None = field(compare=False)
    hops: tuple[_Hop, ...] = field(compare=False)


class InternalPlanner:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.transit = TransitRepository(db)

    def plan(
        self, origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
    ) -> PlanJourneyResponse:
        radius = float(self.settings.boarding_radius_meters or 200.0)
        # Allow 3–4 BUS legs in demos (transfers = BUS boards after the first)
        max_transfers = int(getattr(self.settings, "planner_max_transfers", 4) or 4)

        origin = self._snap_stop(origin_lat, origin_lng, radius)
        dest = self._snap_stop(dest_lat, dest_lng, radius)
        if not origin or not dest:
            raise HTTPException(
                status_code=409,
                detail="No nearby stops in our database for origin/destination",
            )
        if origin.id == dest.id:
            raise HTTPException(status_code=409, detail="Origin and destination are the same stop")

        indexes = self._build_indexes()

        # Product rule: if any single route_code covers origin→dest, use that
        # (cheapest among same-route options). Multi-leg only when needed.
        same = self._same_route_leg(origin, dest, indexes)
        if same is not None:
            return self._to_response([same])

        hops = self._cheapest_path(origin, dest, radius, max_transfers, indexes)
        if hops is None:
            raise HTTPException(
                status_code=409,
                detail="No internal multi-leg path via common stops between origin and destination",
            )
        return self._to_response(hops)

    def _same_route_leg(self, origin: Stop, dest: Stop, indexes: dict) -> _Hop | None:
        """Cheapest single BUS leg if origin and dest share a route in order."""
        best: _Hop | None = None
        best_fare = 10**18
        origin_routes = {rid for rid, _ in indexes["stop_routes"].get(origin.id, [])}
        dest_routes = {rid for rid, _ in indexes["stop_routes"].get(dest.id, [])}
        for route_id in origin_routes & dest_routes:
            seq_map = indexes["seq_on_route"][route_id]
            if seq_map[origin.id] >= seq_map[dest.id]:
                continue
            route: Route = indexes["routes"][route_id]
            amount = self._fare_amount(route_id, origin.id, dest.id)
            if amount < 0:
                continue
            if amount < best_fare:
                best_fare = amount
                best = _Hop(
                    leg_type="BUS",
                    route_id=route_id,
                    route_code=route.code,
                    from_stop=origin,
                    to_stop=dest,
                    amount_paise=amount,
                )
        return best

    def _snap_stop(self, lat: float, lng: float, radius: float) -> Stop | None:
        best: Stop | None = None
        best_d = float("inf")
        for stop in self.transit.list_stops():
            d = haversine_m(lat, lng, stop.lat, stop.lng)
            if d < best_d and d <= radius:
                best_d = d
                best = stop
        return best

    def _build_indexes(self) -> dict:
        routes = {r.id: r for r in self.transit.list_active_routes()}
        stop_routes: dict[UUID, list[tuple[UUID, int]]] = defaultdict(list)
        route_stops: dict[UUID, list[tuple[UUID, int, Stop]]] = {}
        seq_on_route: dict[UUID, dict[UUID, int]] = {}

        for route_id in routes:
            ordered = self.transit.get_route_stops(route_id)
            route_stops[route_id] = [(rs.stop_id, rs.sequence, rs.stop) for rs in ordered]
            seq_on_route[route_id] = {rs.stop_id: rs.sequence for rs in ordered}
            for stop_id, seq, _ in route_stops[route_id]:
                stop_routes[stop_id].append((route_id, seq))

        return {
            "routes": routes,
            "stop_routes": stop_routes,
            "route_stops": route_stops,
            "seq_on_route": seq_on_route,
        }

    def _fare_amount(self, route_id: UUID, from_id: UUID, to_id: UUID) -> int:
        fare = self.transit.get_fare(route_id, from_id, to_id)
        return fare.amount_paise if fare else -1

    def _common_stops(self, route_a: UUID, route_b: UUID, indexes: dict) -> list[UUID]:
        a = set(indexes["seq_on_route"][route_a])
        b = set(indexes["seq_on_route"][route_b])
        return list(a & b)

    def _cheapest_path(
        self,
        origin: Stop,
        dest: Stop,
        radius: float,
        max_transfers: int,
        indexes: dict,
    ) -> list[_Hop] | None:
        """
        Dijkstra over (stop, via_route).

        Cost = sum of BUS fares (unpriced legs cost a large penalty so priced
        paths win). Always returns the cheapest payable-leaning combination.
        """
        routes: dict[UUID, Route] = indexes["routes"]
        stop_routes = indexes["stop_routes"]
        route_stops = indexes["route_stops"]
        seq_on_route = indexes["seq_on_route"]
        all_stops = {s.id: s for s in self.transit.list_stops()}
        UNPRICED_PENALTY = 10_000_00  # ₹10,000 equivalent — avoid missing fares

        counter = 0
        heap: list[_Node] = []
        best: dict[tuple[UUID, UUID | None], tuple[int, int]] = {}

        heapq.heappush(heap, _Node(0, 0, counter, origin.id, None, ()))
        best[(origin.id, None)] = (0, 0)
        counter += 1

        while heap:
            node = heapq.heappop(heap)
            key = (node.stop_id, node.via_route_id)
            if best.get(key, (10**18, 999)) < (node.fare, node.transfers):
                continue

            if node.stop_id == dest.id and node.hops:
                return list(node.hops)

            cur = all_stops.get(node.stop_id)
            if not cur:
                continue

            for route_id, seq_here in stop_routes.get(node.stop_id, []):
                if node.via_route_id is None:
                    next_transfers = 0
                elif node.via_route_id == route_id:
                    continue
                else:
                    next_transfers = node.transfers + 1
                if next_transfers > max_transfers:
                    continue

                route = routes[route_id]
                # Alight candidates: destination if on this route, else hubs /
                # any later stop that connects to other routes (keeps search complete).
                alights: set[UUID] = set()
                if (
                    dest.id in seq_on_route[route_id]
                    and seq_on_route[route_id][dest.id] > seq_here
                ):
                    alights.add(dest.id)

                for other_rid in routes:
                    if other_rid == route_id:
                        continue
                    for hub in self._common_stops(route_id, other_rid, indexes):
                        hub_seq = seq_on_route[route_id].get(hub)
                        if hub_seq is not None and hub_seq > seq_here:
                            alights.add(hub)

                for stop_id, seq_to, _st in route_stops[route_id]:
                    if seq_to <= seq_here:
                        continue
                    if len(stop_routes.get(stop_id, [])) > 1:
                        alights.add(stop_id)

                for alight_id in alights:
                    if seq_on_route[route_id].get(alight_id, -1) <= seq_here:
                        continue
                    to_stop = all_stops[alight_id]
                    amount = self._fare_amount(route_id, node.stop_id, alight_id)
                    if amount < 0:
                        fare_add = UNPRICED_PENALTY
                        hop_amount = -1
                    else:
                        fare_add = amount
                        hop_amount = amount
                    hop = _Hop(
                        leg_type="BUS",
                        route_id=route_id,
                        route_code=route.code,
                        from_stop=cur,
                        to_stop=to_stop,
                        amount_paise=hop_amount,
                    )
                    nfare = node.fare + fare_add
                    nkey = (alight_id, route_id)
                    score = (nfare, next_transfers)
                    if best.get(nkey, (10**18, 999)) <= score:
                        continue
                    best[nkey] = score
                    heapq.heappush(
                        heap,
                        _Node(
                            nfare,
                            next_transfers,
                            counter,
                            alight_id,
                            route_id,
                            node.hops + (hop,),
                        ),
                    )
                    counter += 1

            for other in all_stops.values():
                if other.id == cur.id:
                    continue
                d = haversine_m(cur.lat, cur.lng, other.lat, other.lng)
                if d > radius:
                    continue
                walk = _Hop(
                    leg_type="WALK",
                    route_id=None,
                    route_code=None,
                    from_stop=cur,
                    to_stop=other,
                    amount_paise=0,
                    walk_meters=int(d),
                )
                nkey = (other.id, None)
                score = (node.fare, node.transfers)
                if best.get(nkey, (10**18, 999)) <= score:
                    continue
                best[nkey] = score
                heapq.heappush(
                    heap,
                    _Node(
                        node.fare,
                        node.transfers,
                        counter,
                        other.id,
                        None,
                        node.hops + (walk,),
                    ),
                )
                counter += 1

        return None

    def _to_response(self, hops: list[_Hop]) -> PlanJourneyResponse:
        legs: list[PlanLegOut] = []
        unpriced: list[int] = []
        total = 0
        seq = 1

        for hop in hops:
            if hop.leg_type == "WALK":
                legs.append(
                    PlanLegOut(
                        sequence=seq,
                        leg_type="WALK",
                        from_stop=StopRef(
                            id=hop.from_stop.id,
                            code=hop.from_stop.code,
                            name=hop.from_stop.name,
                            lat=hop.from_stop.lat,
                            lng=hop.from_stop.lng,
                        ),
                        to_stop=StopRef(
                            id=hop.to_stop.id,
                            code=hop.to_stop.code,
                            name=hop.to_stop.name,
                            lat=hop.to_stop.lat,
                            lng=hop.to_stop.lng,
                        ),
                        amount_paise=0,
                        walk_meters=hop.walk_meters,
                        instructions=f"Walk to {hop.to_stop.name}",
                    )
                )
                seq += 1
                continue

            amount = hop.amount_paise
            if amount < 0:
                unpriced.append(seq)
                amount = 0
            else:
                total += amount

            legs.append(
                PlanLegOut(
                    sequence=seq,
                    leg_type="BUS",
                    route_id=hop.route_id,
                    route_code=hop.route_code,
                    from_stop=StopRef(
                        id=hop.from_stop.id,
                        code=hop.from_stop.code,
                        name=hop.from_stop.name,
                        lat=hop.from_stop.lat,
                        lng=hop.from_stop.lng,
                    ),
                    to_stop=StopRef(
                        id=hop.to_stop.id,
                        code=hop.to_stop.code,
                        name=hop.to_stop.name,
                        lat=hop.to_stop.lat,
                        lng=hop.to_stop.lng,
                    ),
                    amount_paise=amount,
                    instructions=(
                        f"Board {hop.route_code} {hop.from_stop.name} → {hop.to_stop.name}"
                    ),
                )
            )
            seq += 1

        has_bus = any(l.leg_type == "BUS" for l in legs)
        payable = has_bus and not unpriced and total > 0
        return PlanJourneyResponse(
            planner_engine="internal",
            legs=legs,
            total_amount_paise=total,
            amount_display=f"₹{total / 100:.0f}",
            payable=payable,
            unpriced_bus_legs=unpriced,
        )
