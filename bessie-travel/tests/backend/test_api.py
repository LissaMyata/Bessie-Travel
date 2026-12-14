from fastapi.testclient import TestClient

import backend.main as main_module
from backend.graph import WorldTransportGraph
from storage.repository import TransitRepository


def _get_client(seeded_repo: TransitRepository, seeded_graph: WorldTransportGraph) -> TestClient:
    main_module.repo = seeded_repo
    main_module.graph = seeded_graph
    return TestClient(main_module.app)


def test_api_hubs_and_nearby(
    seeded_repo: TransitRepository, seeded_graph: WorldTransportGraph
) -> None:
    client = _get_client(seeded_repo, seeded_graph)

    resp = client.get("/api/hubs")
    assert resp.status_code == 200
    assert len(resp.json()["hubs"]) == 5

    create_resp = client.post(
        "/api/hubs",
        json={
            "id": "hub_savidor",
            "name": "Tel Aviv Savidor",
            "city": "Tel Aviv",
            "country": "Israel",
            "hub_type": "multimodal_hub",
            "latitude": 32.0837,
            "longitude": 34.7982,
            "min_transfer_buffer_mins": 15,
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["hub"]["id"] == "hub_savidor"

    nearby_resp = client.get("/api/hubs/nearby?lat=32.0542&lon=34.7848&radius_km=5")
    assert nearby_resp.status_code == 200
    assert len(nearby_resp.json()["results"]) >= 1


def test_api_legs_and_segment_compare(
    seeded_repo: TransitRepository, seeded_graph: WorldTransportGraph
) -> None:
    client = _get_client(seeded_repo, seeded_graph)

    legs_resp = client.get("/api/legs?origin_hub_id=hub_jrs")
    assert legs_resp.status_code == 200
    assert len(legs_resp.json()["legs"]) == 2

    compare_resp = client.get(
        "/api/segment/compare?origin_hub_id=hub_jrs&destination_hub_id=hub_tlv&preference=cheapest"
    )
    assert compare_resp.status_code == 200
    options = compare_resp.json()["options"]
    assert options[0]["rank"] == 1
    assert options[0]["leg"]["id"] == "leg_bus_jrs_tlv"


def test_api_route_search(
    seeded_repo: TransitRepository, seeded_graph: WorldTransportGraph
) -> None:
    client = _get_client(seeded_repo, seeded_graph)

    search_resp = client.post(
        "/api/route/search",
        json={
            "origin_hub_id": "hub_jrs",
            "destination_hub_id": "hub_par",
            "preference": "fastest",
        },
    )
    assert search_resp.status_code == 200
    data = search_resp.json()
    assert data["found"] is True
    assert len(data["best_path"]) == 3
    assert len(data["explored_steps"]) > 0
