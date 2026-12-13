from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from storage.repository import TransitRepository

from backend.astar import find_best_route_astar
from backend.graph import WorldTransportGraph

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "db" / "data" / "transit_network.json"
FRONTEND_DIR = BASE_DIR / "frontend"

repo: TransitRepository | None = None
graph: WorldTransportGraph | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the JSON repository and in-memory transport graph on startup."""
    global repo, graph
    repo = TransitRepository(DEFAULT_DB_PATH)
    graph = WorldTransportGraph(repo)
    yield


app = FastAPI(title="Bessie Travel API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HubCreateRequest(BaseModel):
    """Pydantic request schema for creating a hub.

    Auto-generates ``__init__`` from type annotations; FastAPI validates incoming
    JSON against these constraints (returning 422 on invalid input) and
    documents the payload in OpenAPI.
    """

    id: str | None = None
    name: str
    city: str
    country: str
    hub_type: Literal["bus_stop", "train_station", "airport", "multimodal_hub"]
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    min_transfer_buffer_mins: int = Field(default=15, ge=0)
    iata_code: str | None = None


class LegCreateRequest(BaseModel):
    """Pydantic request schema for creating a transport leg.

    Validates types, bounds, and allowed modes before the endpoint executes,
    returning 422 automatically on malformed payloads.
    """

    id: str | None = None
    origin_hub_id: str
    destination_hub_id: str
    mode: Literal["bus", "train", "flight", "walk_transfer"]
    carrier_or_line: str
    departure_time_utc: str | None = None
    duration_mins: int = Field(..., ge=1)
    distance_km: float | None = Field(default=None, ge=0.0)
    cost_usd: float = Field(..., ge=0.0)
    frequency_mins: int | None = Field(default=None, ge=1)
    is_active: bool = True


class RouteSearchRequest(BaseModel):
    """Pydantic request schema for A* route search queries.

    Enforces valid hub IDs and routing preference values at the API boundary.
    """

    origin_hub_id: str
    destination_hub_id: str
    preference: Literal["fastest", "cheapest", "balanced"] = "fastest"


def _get_state() -> tuple[TransitRepository, WorldTransportGraph]:
    """Return the initialized repository and graph, or raise 503 if not ready."""
    if repo is None or graph is None:
        raise HTTPException(status_code=503, detail="Service not initialized")
    return repo, graph


@app.get("/api/hubs")
def list_hubs() -> dict[str, Any]:
    """Return all hubs in the transit network."""
    current_repo, _ = _get_state()
    return {"hubs": [hub.to_dict() for hub in current_repo.list_hubs()]}


@app.post("/api/hubs", status_code=201)
def create_hub(payload: HubCreateRequest) -> dict[str, Any]:
    """Create a new hub, auto-generate nearby walk transfers, and update the graph."""
    _, current_graph = _get_state()
    data = payload.model_dump(exclude_none=True)
    try:
        hub, auto_walk_count = current_graph.add_hub_from_payload(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"hub": hub.to_dict(), "auto_walk_legs_created": auto_walk_count}


@app.get("/api/hubs/nearby")
def get_nearby_hubs(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_km: float = Query(default=5.0, gt=0.0),
) -> dict[str, Any]:
    """Find hubs within radius_km of the given coordinates, sorted by distance."""
    current_repo, _ = _get_state()
    matches = current_repo.find_nearby_hubs(lat, lon, radius_km)
    return {
        "results": [
            {"hub": hub.to_dict(), "distance_km": round(dist_km, 3)}
            for hub, dist_km in matches
        ]
    }


@app.get("/api/legs")
def list_legs(origin_hub_id: str | None = None) -> dict[str, Any]:
    """Return all transport legs, or filter by origin_hub_id if provided."""
    current_repo, _ = _get_state()
    if origin_hub_id is not None:
        legs = current_repo.get_outgoing_legs(origin_hub_id, active_only=False)
    else:
        legs = current_repo.list_legs()
    return {"legs": [leg.to_dict() for leg in legs]}


@app.post("/api/legs", status_code=201)
def create_leg(payload: LegCreateRequest) -> dict[str, Any]:
    """Create a new transport leg, persist it, and add it to the in-memory graph."""
    _, current_graph = _get_state()
    data = payload.model_dump(exclude_none=True)
    try:
        vehicle = current_graph.add_leg_from_payload(data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"leg": vehicle.to_dict()}


@app.post("/api/route/search")
def search_route(payload: RouteSearchRequest) -> dict[str, Any]:
    """Run A* route search between origin and destination hubs."""
    _, current_graph = _get_state()
    try:
        return find_best_route_astar(
            current_graph,
            payload.origin_hub_id,
            payload.destination_hub_id,
            payload.preference,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/segment/compare")
def compare_segment(
    origin_hub_id: str,
    destination_hub_id: str,
    preference: Literal["fastest", "cheapest", "balanced"] = "balanced",
) -> dict[str, Any]:
    """Return all direct transport options between two hubs, ranked by preference."""
    _, current_graph = _get_state()
    options = current_graph.get_direct_options_between(
        origin_hub_id, destination_hub_id, preference
    )
    return {
        "origin_hub_id": origin_hub_id,
        "destination_hub_id": destination_hub_id,
        "preference": preference,
        "options": options,
    }


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
