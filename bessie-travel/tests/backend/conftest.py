import sys
from pathlib import Path

import pytest

BESSIE_ROOT = Path(__file__).resolve().parents[2]
DB_ROOT = BESSIE_ROOT / "db"

for path_str in (str(BESSIE_ROOT), str(DB_ROOT)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from storage.repository import TransitRepository
from backend.graph import WorldTransportGraph


@pytest.fixture()
def seeded_repo(tmp_path: Path) -> TransitRepository:
    """Create an isolated temporary TransitRepository with a small multi-modal network."""
    db_file = tmp_path / "transit_network.json"
    repo = TransitRepository(db_file)

    repo.add_hub(
        {
            "id": "hub_jrs",
            "name": "Jerusalem Central",
            "city": "Jerusalem",
            "country": "Israel",
            "hub_type": "multimodal_hub",
            "latitude": 31.7889,
            "longitude": 35.2031,
            "min_transfer_buffer_mins": 10,
        },
        auto_walk_transfers=False,
    )
    repo.add_hub(
        {
            "id": "hub_tlv",
            "name": "Tel Aviv HaHagana",
            "city": "Tel Aviv",
            "country": "Israel",
            "hub_type": "train_station",
            "latitude": 32.0542,
            "longitude": 34.7848,
            "min_transfer_buffer_mins": 15,
        },
        auto_walk_transfers=False,
    )
    repo.add_hub(
        {
            "id": "hub_tlv_air",
            "name": "Ben Gurion Airport",
            "city": "Tel Aviv",
            "country": "Israel",
            "hub_type": "airport",
            "latitude": 32.0055,
            "longitude": 34.8854,
            "min_transfer_buffer_mins": 120,
            "iata_code": "TLV",
        },
        auto_walk_transfers=False,
    )
    repo.add_hub(
        {
            "id": "hub_par",
            "name": "Paris CDG",
            "city": "Paris",
            "country": "France",
            "hub_type": "airport",
            "latitude": 49.0097,
            "longitude": 2.5479,
            "min_transfer_buffer_mins": 120,
            "iata_code": "CDG",
        },
        auto_walk_transfers=False,
    )
    repo.add_hub(
        {
            "id": "hub_isolated",
            "name": "Isolated Stop",
            "city": "Nowhere",
            "country": "Israel",
            "hub_type": "bus_stop",
            "latitude": 29.5577,
            "longitude": 34.9519,
            "min_transfer_buffer_mins": 5,
        },
        auto_walk_transfers=False,
    )

    # JRS -> TLV: fast train vs cheap bus
    repo.add_transport_leg(
        {
            "id": "leg_train_jrs_tlv",
            "origin_hub_id": "hub_jrs",
            "destination_hub_id": "hub_tlv",
            "mode": "train",
            "carrier_or_line": "Israel Railways",
            "duration_mins": 34,
            "cost_usd": 8.0,
            "frequency_mins": 20,
        }
    )
    repo.add_transport_leg(
        {
            "id": "leg_bus_jrs_tlv",
            "origin_hub_id": "hub_jrs",
            "destination_hub_id": "hub_tlv",
            "mode": "bus",
            "carrier_or_line": "Egged 480",
            "duration_mins": 55,
            "cost_usd": 4.5,
            "frequency_mins": 10,
        }
    )
    # TLV -> TLV Airport
    repo.add_transport_leg(
        {
            "id": "leg_train_tlv_air",
            "origin_hub_id": "hub_tlv",
            "destination_hub_id": "hub_tlv_air",
            "mode": "train",
            "carrier_or_line": "Israel Railways",
            "duration_mins": 12,
            "cost_usd": 3.0,
        }
    )
    # TLV Airport -> Paris CDG
    repo.add_transport_leg(
        {
            "id": "leg_flt_tlv_par",
            "origin_hub_id": "hub_tlv_air",
            "destination_hub_id": "hub_par",
            "mode": "flight",
            "carrier_or_line": "El Al LY323",
            "duration_mins": 300,
            "cost_usd": 290.0,
        }
    )

    return repo


@pytest.fixture()
def seeded_graph(seeded_repo: TransitRepository) -> WorldTransportGraph:
    """Return a WorldTransportGraph loaded from the isolated seeded_repo."""
    return WorldTransportGraph(seeded_repo)
