import heapq
from typing import Any

from storage.models import Hub, haversine_km

from backend.graph import WorldTransportGraph
from backend.models import TransportVehicle

# Define global constants
DEFAULT_PREFERENCE = "fastest"
VALID_PREFERENCES = {"fastest", "cheapest", "balanced"}
CRUISE_SPEED_KMH = 900.0
MINUTES_PER_HOUR = 60.0
BALANCED_TIME_WEIGHT = 0.5
CHEAPEST_HEURISTIC_COST = 0.0
COST_DECIMAL_PLACES = 2
DISTANCE_DECIMAL_PLACES = 3


def _heuristic(curr_hub: Hub, goal_hub: Hub, preference: str) -> float:
    """Admissible A* heuristic based on great-circle distance."""
    dist_km = haversine_km(
        curr_hub.latitude, curr_hub.longitude, goal_hub.latitude, goal_hub.longitude
    )
    if preference == "fastest":
        return (dist_km / CRUISE_SPEED_KMH) * MINUTES_PER_HOUR
    if preference == "cheapest":
        return CHEAPEST_HEURISTIC_COST
    if preference == "balanced":
        return ((dist_km / CRUISE_SPEED_KMH) * MINUTES_PER_HOUR) * BALANCED_TIME_WEIGHT
    raise ValueError(f"Unsupported routing preference: {preference!r}")


def _hub_summary(hub: Hub) -> dict[str, Any]:
    return {
        "id": hub.id,
        "name": hub.name,
        "latitude": hub.latitude,
        "longitude": hub.longitude,
    }


def _reconstruct_path(
    came_from: dict[
        tuple[str, str | None],
        tuple[tuple[str, str | None], TransportVehicle, bool],
    ],
    final_state: tuple[str, str | None],
    graph: WorldTransportGraph,
) -> list[dict[str, Any]]:
    """Reconstruct the winning path segments in to be returns in JSON format.

    Args:
        came_from: Backpointer map from each reached state ``(hub_id, line_key)``
            to ``(prev_state, vehicle, is_transfer)``, recording how A* arrived
            at that state with the lowest cost.
        final_state: The goal state ``(destination_hub_id, line_key)`` popped
            from the priority queue when the destination was reached.
        graph: The ``WorldTransportGraph`` used to look up ``Hub`` metadata.
    """
    segments: list[dict[str, Any]] = []
    state = final_state

    # Walk backward from destination to origin using the backpointer map.
    while state in came_from:
        prev_state, vehicle, is_transfer = came_from[state]
        origin_hub = graph.get_hub(vehicle.origin_hub_id)
        dest_hub = graph.get_hub(vehicle.destination_hub_id)
        assert origin_hub is not None and dest_hub is not None

        transfer_penalty = (
            vehicle.get_transfer_penalty_mins(origin_hub) if is_transfer else 0
        )
        segments.append(
            {
                "leg_id": vehicle.id,
                "mode": vehicle.mode,
                "carrier_or_line": vehicle.carrier_or_line,
                "origin_hub": _hub_summary(origin_hub),
                "destination_hub": _hub_summary(dest_hub),
                "duration_mins": vehicle.duration_mins,
                "distance_km": vehicle.distance_km,
                "cost_usd": vehicle.cost_usd,
                "transfer_penalty_mins": transfer_penalty,
                "is_transfer": is_transfer,
            }
        )
        state = prev_state

    segments.reverse()
    return segments


def find_best_route_astar(
    graph: WorldTransportGraph,
    origin_hub_id: str,
    destination_hub_id: str,
    preference: str = DEFAULT_PREFERENCE,
) -> dict[str, Any]:
    """Run A* search on WorldTransportGraph and return best_path + explored_steps."""
    if preference not in VALID_PREFERENCES:
        raise ValueError(f"Unsupported routing preference: {preference!r}")

    origin_hub = graph.get_hub(origin_hub_id)
    goal_hub = graph.get_hub(destination_hub_id)
    if origin_hub is None:
        raise ValueError(f"Origin hub not found: {origin_hub_id!r}")
    if goal_hub is None:
        raise ValueError(f"Destination hub not found: {destination_hub_id!r}")

    # State is (hub_id, active_line_key) so A* can detect line/mode transfers.
    start_state: tuple[str, str | None] = (origin_hub_id, None)
    g_score: dict[tuple[str, str | None], float] = {start_state: 0.0}
    came_from: dict[
        tuple[str, str | None],
        tuple[tuple[str, str | None], TransportVehicle, bool],
    ] = {}

    # Priority queue entries: (f_score, tie_breaker_counter, state).
    counter = 0
    open_heap: list[tuple[float, int, tuple[str, str | None]]] = [
        (_heuristic(origin_hub, goal_hub, preference), counter, start_state)
    ]
    closed: set[tuple[str, str | None]] = set()
    explored_steps: list[dict[str, Any]] = []

    while open_heap:
        # Pop the state with the lowest f_score = g_score + heuristic.
        _, _, current_state = heapq.heappop(open_heap)
        # Skip stale heap entries if a cheaper path to this state was already settled.
        if current_state in closed:
            continue
        closed.add(current_state)

        curr_hub_id, curr_line_key = current_state

        # Goal check: reconstruct path and aggregate totals.
        if curr_hub_id == destination_hub_id:
            best_path = _reconstruct_path(came_from, current_state, graph)
            total_duration = sum(
                seg["duration_mins"] + seg["transfer_penalty_mins"]
                for seg in best_path
            )
            total_cost = round(
                sum(seg["cost_usd"] for seg in best_path), COST_DECIMAL_PLACES
            )
            total_distance = round(
                sum(seg["distance_km"] for seg in best_path), DISTANCE_DECIMAL_PLACES
            )
            transfer_count = sum(1 for seg in best_path if seg["is_transfer"])

            return {
                "found": True,
                "preference": preference,
                "origin_hub_id": origin_hub_id,
                "destination_hub_id": destination_hub_id,
                "total_duration_mins": total_duration,
                "total_cost_usd": total_cost,
                "total_distance_km": total_distance,
                "transfer_count": transfer_count,
                "best_path": best_path,
                "explored_steps": explored_steps,
            }

        curr_hub = graph.get_hub(curr_hub_id)
        # Defensive guard: skip if the hub was removed or missing from the graph snapshot.
        if curr_hub is None:
            continue

        # Expand all outgoing transport legs from the current hub.
        for vehicle in graph.get_outgoing_vehicles(curr_hub_id):
            next_hub = graph.get_hub(vehicle.destination_hub_id)
            if next_hub is None:
                continue

            # Record every scanned edge for frontend A* animation.
            explored_steps.append(
                {
                    "step_index": len(explored_steps),
                    "from_hub_id": curr_hub_id,
                    "to_hub_id": vehicle.destination_hub_id,
                    "from_coords": [curr_hub.latitude, curr_hub.longitude],
                    "to_coords": [next_hub.latitude, next_hub.longitude],
                    "mode": vehicle.mode,
                    "carrier_or_line": vehicle.carrier_or_line,
                }
            )

            # Identify the line/mode key; a transfer occurs only if we were already
            # on a different line/mode (origin has curr_line_key=None, so no transfer).
            next_line_key = f"{vehicle.mode}:{vehicle.carrier_or_line}"
            is_transfer = curr_line_key is not None and curr_line_key != next_line_key
            next_state = (vehicle.destination_hub_id, next_line_key)

            # Skip if next_state was already popped and settled with its optimal cost.
            if next_state in closed:
                continue

            # Relax edge if a cheaper path to next_state is found.
            # Incrementing `counter` prevents tuple comparison from ever reaching `next_state`
            # when two states tie on f_score.
            tentative_g = g_score[current_state] + vehicle.calculate_edge_weight(
                preference, is_transfer, curr_hub
            )
            if tentative_g < g_score.get(next_state, float("inf")):
                g_score[next_state] = tentative_g
                came_from[next_state] = (current_state, vehicle, is_transfer)
                f_score = tentative_g + _heuristic(next_hub, goal_hub, preference)
                counter += 1
                heapq.heappush(open_heap, (f_score, counter, next_state))

    # Destination unreachable: return empty result with exploration trace.
    return {
        "found": False,
        "preference": preference,
        "origin_hub_id": origin_hub_id,
        "destination_hub_id": destination_hub_id,
        "total_duration_mins": 0,
        "total_cost_usd": 0.0,
        "total_distance_km": 0.0,
        "transfer_count": 0,
        "best_path": [],
        "explored_steps": explored_steps,
    }
