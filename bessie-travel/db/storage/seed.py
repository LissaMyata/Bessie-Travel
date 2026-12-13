"""Idempotent seed script generating a global 3-continent multimodal transit network."""

from __future__ import annotations

import argparse
from pathlib import Path

from storage.repository import TransitRepository


def seed_network(
    db_path: str | Path = "data/transit_network.json",
    *,
    reset: bool = False,
) -> TransitRepository:
    """Populate the JSON transit network if missing, or reset it when `reset=True`.

    Idempotent: if the JSON file already exists and `reset` is False, loads and
    returns the existing repository without modifying it.
    """
    repo = TransitRepository(db_path)
    if repo.store.exists() and not reset and len(repo.list_hubs()) > 0:
        return repo

    if reset and repo.store.exists():
        repo.clear(persist=False)

    hubs = [
        # Cluster 1: Israel / Middle East
        {
            "id": "hub_tlv_central_bus",
            "name": "Tel Aviv Central Bus Station",
            "city": "Tel Aviv",
            "country": "Israel",
            "iata_code": None,
            "hub_type": "bus_stop",
            "latitude": 32.0558,
            "longitude": 34.7794,
            "min_transfer_buffer_mins": 10,
        },
        {
            "id": "hub_tlv_hahagana",
            "name": "Tel Aviv HaHagana Train Station",
            "city": "Tel Aviv",
            "country": "Israel",
            "iata_code": None,
            "hub_type": "train_station",
            "latitude": 32.0542,
            "longitude": 34.7848,
            "min_transfer_buffer_mins": 10,
        },
        {
            "id": "hub_tlv_airport",
            "name": "Ben Gurion Airport",
            "city": "Tel Aviv",
            "country": "Israel",
            "iata_code": "TLV",
            "hub_type": "airport",
            "latitude": 32.0055,
            "longitude": 34.8854,
            "min_transfer_buffer_mins": 120,
        },
        {
            "id": "hub_jrs_central",
            "name": "Jerusalem Central Station",
            "city": "Jerusalem",
            "country": "Israel",
            "iata_code": None,
            "hub_type": "multimodal_hub",
            "latitude": 31.7889,
            "longitude": 35.2031,
            "min_transfer_buffer_mins": 15,
        },
        {
            "id": "hub_hfa_hof_hacarmel",
            "name": "Haifa Hof HaCarmel",
            "city": "Haifa",
            "country": "Israel",
            "iata_code": None,
            "hub_type": "multimodal_hub",
            "latitude": 32.7939,
            "longitude": 34.9574,
            "min_transfer_buffer_mins": 15,
        },
        # Cluster 2: Europe
        {
            "id": "hub_lon_lhr",
            "name": "London Heathrow Airport",
            "city": "London",
            "country": "United Kingdom",
            "iata_code": "LHR",
            "hub_type": "airport",
            "latitude": 51.4700,
            "longitude": -0.4543,
            "min_transfer_buffer_mins": 120,
        },
        {
            "id": "hub_lon_st_pancras",
            "name": "London St Pancras International",
            "city": "London",
            "country": "United Kingdom",
            "iata_code": None,
            "hub_type": "train_station",
            "latitude": 51.5319,
            "longitude": -0.1263,
            "min_transfer_buffer_mins": 30,
        },
        {
            "id": "hub_par_gare_du_nord",
            "name": "Paris Gare du Nord",
            "city": "Paris",
            "country": "France",
            "iata_code": None,
            "hub_type": "train_station",
            "latitude": 48.8809,
            "longitude": 2.3553,
            "min_transfer_buffer_mins": 25,
        },
        {
            "id": "hub_par_cdg",
            "name": "Paris Charles de Gaulle Airport",
            "city": "Paris",
            "country": "France",
            "iata_code": "CDG",
            "hub_type": "airport",
            "latitude": 49.0097,
            "longitude": 2.5479,
            "min_transfer_buffer_mins": 120,
        },
        {
            "id": "hub_ber_hbf",
            "name": "Berlin Hauptbahnhof",
            "city": "Berlin",
            "country": "Germany",
            "iata_code": None,
            "hub_type": "train_station",
            "latitude": 52.5251,
            "longitude": 13.3694,
            "min_transfer_buffer_mins": 20,
        },
        # Cluster 3: North America
        {
            "id": "hub_nyc_jfk",
            "name": "John F. Kennedy International Airport",
            "city": "New York",
            "country": "United States",
            "iata_code": "JFK",
            "hub_type": "airport",
            "latitude": 40.6413,
            "longitude": -73.7781,
            "min_transfer_buffer_mins": 120,
        },
        {
            "id": "hub_nyc_penn",
            "name": "Penn Station NYC",
            "city": "New York",
            "country": "United States",
            "iata_code": None,
            "hub_type": "train_station",
            "latitude": 40.7506,
            "longitude": -73.9935,
            "min_transfer_buffer_mins": 20,
        },
        {
            "id": "hub_bos_south",
            "name": "Boston South Station",
            "city": "Boston",
            "country": "United States",
            "iata_code": None,
            "hub_type": "multimodal_hub",
            "latitude": 42.3519,
            "longitude": -71.0552,
            "min_transfer_buffer_mins": 15,
        },
    ]

    for hub in hubs:
        repo.add_hub(hub, auto_walk_transfers=True, persist=False)

    legs = [
        # --- Israel Domestic Trains & Buses ---
        {
            "id": "leg_il_bus_405_tlv_jrs",
            "origin_hub_id": "hub_tlv_central_bus",
            "destination_hub_id": "hub_jrs_central",
            "mode": "bus",
            "carrier_or_line": "Egged 405",
            "departure_time_utc": "07:00",
            "duration_mins": 55,
            "cost_usd": 4.50,
            "frequency_mins": 20,
        },
        {
            "id": "leg_il_bus_405_jrs_tlv",
            "origin_hub_id": "hub_jrs_central",
            "destination_hub_id": "hub_tlv_central_bus",
            "mode": "bus",
            "carrier_or_line": "Egged 405",
            "departure_time_utc": "08:00",
            "duration_mins": 55,
            "cost_usd": 4.50,
            "frequency_mins": 20,
        },
        {
            "id": "leg_il_bus_910_tlv_hfa",
            "origin_hub_id": "hub_tlv_central_bus",
            "destination_hub_id": "hub_hfa_hof_hacarmel",
            "mode": "bus",
            "carrier_or_line": "Egged 910",
            "departure_time_utc": "07:30",
            "duration_mins": 75,
            "cost_usd": 7.50,
            "frequency_mins": 30,
        },
        {
            "id": "leg_il_train_jrs_tlv",
            "origin_hub_id": "hub_jrs_central",
            "destination_hub_id": "hub_tlv_hahagana",
            "mode": "train",
            "carrier_or_line": "Israel Railways Fast Line",
            "departure_time_utc": "06:30",
            "duration_mins": 34,
            "cost_usd": 6.00,
            "frequency_mins": 30,
        },
        {
            "id": "leg_il_train_tlv_jrs",
            "origin_hub_id": "hub_tlv_hahagana",
            "destination_hub_id": "hub_jrs_central",
            "mode": "train",
            "carrier_or_line": "Israel Railways Fast Line",
            "departure_time_utc": "07:15",
            "duration_mins": 34,
            "cost_usd": 6.00,
            "frequency_mins": 30,
        },
        {
            "id": "leg_il_train_tlv_bg",
            "origin_hub_id": "hub_tlv_hahagana",
            "destination_hub_id": "hub_tlv_airport",
            "mode": "train",
            "carrier_or_line": "Israel Railways Airport Express",
            "departure_time_utc": "06:00",
            "duration_mins": 13,
            "cost_usd": 3.50,
            "frequency_mins": 15,
        },
        {
            "id": "leg_il_train_bg_tlv",
            "origin_hub_id": "hub_tlv_airport",
            "destination_hub_id": "hub_tlv_hahagana",
            "mode": "train",
            "carrier_or_line": "Israel Railways Airport Express",
            "departure_time_utc": "06:20",
            "duration_mins": 13,
            "cost_usd": 3.50,
            "frequency_mins": 15,
        },
        {
            "id": "leg_il_train_tlv_hfa",
            "origin_hub_id": "hub_tlv_hahagana",
            "destination_hub_id": "hub_hfa_hof_hacarmel",
            "mode": "train",
            "carrier_or_line": "Israel Railways Coastal",
            "departure_time_utc": "07:10",
            "duration_mins": 54,
            "cost_usd": 8.00,
            "frequency_mins": 30,
        },
        {
            "id": "leg_il_train_hfa_tlv",
            "origin_hub_id": "hub_hfa_hof_hacarmel",
            "destination_hub_id": "hub_tlv_hahagana",
            "mode": "train",
            "carrier_or_line": "Israel Railways Coastal",
            "departure_time_utc": "08:10",
            "duration_mins": 54,
            "cost_usd": 8.00,
            "frequency_mins": 30,
        },
        # --- Inter-Cluster Flights (Middle East <-> Europe <-> North America) ---
        {
            "id": "leg_flt_ly315_tlv_lhr",
            "origin_hub_id": "hub_tlv_airport",
            "destination_hub_id": "hub_lon_lhr",
            "mode": "flight",
            "carrier_or_line": "El Al LY315",
            "departure_time_utc": "09:15",
            "duration_mins": 325,
            "cost_usd": 340.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_ba165_lhr_tlv",
            "origin_hub_id": "hub_lon_lhr",
            "destination_hub_id": "hub_tlv_airport",
            "mode": "flight",
            "carrier_or_line": "British Airways BA165",
            "departure_time_utc": "14:20",
            "duration_mins": 295,
            "cost_usd": 360.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_af1621_tlv_cdg",
            "origin_hub_id": "hub_tlv_airport",
            "destination_hub_id": "hub_par_cdg",
            "mode": "flight",
            "carrier_or_line": "Air France AF1621",
            "departure_time_utc": "11:00",
            "duration_mins": 295,
            "cost_usd": 290.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_ly323_cdg_tlv",
            "origin_hub_id": "hub_par_cdg",
            "destination_hub_id": "hub_tlv_airport",
            "mode": "flight",
            "carrier_or_line": "El Al LY323",
            "departure_time_utc": "17:30",
            "duration_mins": 270,
            "cost_usd": 310.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_vs003_lhr_jfk",
            "origin_hub_id": "hub_lon_lhr",
            "destination_hub_id": "hub_nyc_jfk",
            "mode": "flight",
            "carrier_or_line": "Virgin Atlantic VS003",
            "departure_time_utc": "10:30",
            "duration_mins": 475,
            "cost_usd": 520.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_ba112_jfk_lhr",
            "origin_hub_id": "hub_nyc_jfk",
            "destination_hub_id": "hub_lon_lhr",
            "mode": "flight",
            "carrier_or_line": "British Airways BA112",
            "departure_time_utc": "23:30",
            "duration_mins": 420,
            "cost_usd": 510.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_flt_af006_cdg_jfk",
            "origin_hub_id": "hub_par_cdg",
            "destination_hub_id": "hub_nyc_jfk",
            "mode": "flight",
            "carrier_or_line": "Air France AF006",
            "departure_time_utc": "13:15",
            "duration_mins": 495,
            "cost_usd": 540.00,
            "frequency_mins": None,
        },
        # --- Europe Trains & Transit ---
        {
            "id": "leg_eu_train_lhr_stpancras",
            "origin_hub_id": "hub_lon_lhr",
            "destination_hub_id": "hub_lon_st_pancras",
            "mode": "train",
            "carrier_or_line": "Elizabeth Line / Piccadilly",
            "departure_time_utc": "06:00",
            "duration_mins": 50,
            "cost_usd": 16.00,
            "frequency_mins": 10,
        },
        {
            "id": "leg_eu_train_stpancras_lhr",
            "origin_hub_id": "hub_lon_st_pancras",
            "destination_hub_id": "hub_lon_lhr",
            "mode": "train",
            "carrier_or_line": "Elizabeth Line / Piccadilly",
            "departure_time_utc": "06:15",
            "duration_mins": 50,
            "cost_usd": 16.00,
            "frequency_mins": 10,
        },
        {
            "id": "leg_eu_eurostar_9014_lon_par",
            "origin_hub_id": "hub_lon_st_pancras",
            "destination_hub_id": "hub_par_gare_du_nord",
            "mode": "train",
            "carrier_or_line": "Eurostar 9014",
            "departure_time_utc": "09:31",
            "duration_mins": 136,
            "cost_usd": 115.00,
            "frequency_mins": 60,
        },
        {
            "id": "leg_eu_eurostar_9015_par_lon",
            "origin_hub_id": "hub_par_gare_du_nord",
            "destination_hub_id": "hub_lon_st_pancras",
            "mode": "train",
            "carrier_or_line": "Eurostar 9015",
            "departure_time_utc": "11:13",
            "duration_mins": 137,
            "cost_usd": 115.00,
            "frequency_mins": 60,
        },
        {
            "id": "leg_eu_rerb_par_cdg",
            "origin_hub_id": "hub_par_gare_du_nord",
            "destination_hub_id": "hub_par_cdg",
            "mode": "train",
            "carrier_or_line": "RER B Airport Express",
            "departure_time_utc": "05:30",
            "duration_mins": 32,
            "cost_usd": 13.00,
            "frequency_mins": 12,
        },
        {
            "id": "leg_eu_rerb_cdg_par",
            "origin_hub_id": "hub_par_cdg",
            "destination_hub_id": "hub_par_gare_du_nord",
            "mode": "train",
            "carrier_or_line": "RER B Airport Express",
            "departure_time_utc": "05:45",
            "duration_mins": 32,
            "cost_usd": 13.00,
            "frequency_mins": 12,
        },
        {
            "id": "leg_eu_ice_par_ber",
            "origin_hub_id": "hub_par_gare_du_nord",
            "destination_hub_id": "hub_ber_hbf",
            "mode": "train",
            "carrier_or_line": "DB ICE / TGV 9591",
            "departure_time_utc": "09:55",
            "duration_mins": 485,
            "cost_usd": 145.00,
            "frequency_mins": None,
        },
        {
            "id": "leg_eu_ice_ber_par",
            "origin_hub_id": "hub_ber_hbf",
            "destination_hub_id": "hub_par_gare_du_nord",
            "mode": "train",
            "carrier_or_line": "DB ICE / TGV 9590",
            "departure_time_utc": "08:02",
            "duration_mins": 485,
            "cost_usd": 145.00,
            "frequency_mins": None,
        },
        # --- North America Trains & Buses ---
        {
            "id": "leg_na_lirr_jfk_penn",
            "origin_hub_id": "hub_nyc_jfk",
            "destination_hub_id": "hub_nyc_penn",
            "mode": "train",
            "carrier_or_line": "AirTrain + LIRR",
            "departure_time_utc": "06:00",
            "duration_mins": 38,
            "cost_usd": 15.50,
            "frequency_mins": 15,
        },
        {
            "id": "leg_na_lirr_penn_jfk",
            "origin_hub_id": "hub_nyc_penn",
            "destination_hub_id": "hub_nyc_jfk",
            "mode": "train",
            "carrier_or_line": "LIRR + AirTrain",
            "departure_time_utc": "06:15",
            "duration_mins": 38,
            "cost_usd": 15.50,
            "frequency_mins": 15,
        },
        {
            "id": "leg_na_acela_nyc_bos",
            "origin_hub_id": "hub_nyc_penn",
            "destination_hub_id": "hub_bos_south",
            "mode": "train",
            "carrier_or_line": "Amtrak Acela 2154",
            "departure_time_utc": "12:00",
            "duration_mins": 225,
            "cost_usd": 135.00,
            "frequency_mins": 60,
        },
        {
            "id": "leg_na_acela_bos_nyc",
            "origin_hub_id": "hub_bos_south",
            "destination_hub_id": "hub_nyc_penn",
            "mode": "train",
            "carrier_or_line": "Amtrak Acela 2155",
            "departure_time_utc": "16:00",
            "duration_mins": 225,
            "cost_usd": 135.00,
            "frequency_mins": 60,
        },
        {
            "id": "leg_na_bus_nyc_bos",
            "origin_hub_id": "hub_nyc_penn",
            "destination_hub_id": "hub_bos_south",
            "mode": "bus",
            "carrier_or_line": "Greyhound Express",
            "departure_time_utc": "13:00",
            "duration_mins": 270,
            "cost_usd": 38.00,
            "frequency_mins": 60,
        },
    ]

    for leg in legs:
        repo.add_transport_leg(leg, persist=False)

    repo.flush(create_backup=True)
    return repo


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the global multimodal transit JSON database."
    )
    parser.add_argument(
        "--db",
        default="data/transit_network.json",
        help="Path to the JSON network file (default: data/transit_network.json).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Overwrite any existing transit network file with fresh seed data.",
    )
    args = parser.parse_args()

    existed = Path(args.db).exists()
    repo = seed_network(args.db, reset=args.reset)
    hubs, active_legs = repo.load_active_graph_snapshot()
    action = "Reset & seeded" if (args.reset or not existed) else "Loaded existing"
    print(f"{action} '{args.db}': {len(hubs)} hubs, {len(active_legs)} active legs.")


if __name__ == "__main__":
    main()
