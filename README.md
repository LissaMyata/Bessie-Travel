# Bessie Travel

An interactive, multi-modal global travel planner web application built as an **extension to Exercise 2** in the **C_CPP** course.  
This project implements all three layers (Database, Backend, and Frontend) from start to finish for the bonus exercise, and is **Python-native from start to finish** (excluding the web frontend).

## Overview
Bessie Travel lets you plan and schedule travel from **point A to point B anywhere in the world**, combining **buses**, **trains**, **flights**, and automatic **walk transfers** between nearby stations.

### Key Features
- **Optimal Route Search (A\*):** Find the best route between any two hubs using **`fastest`**, **`cheapest`**, or **`balanced`** preferences, with live step-by-step exploration animation and winning-path visualization on an interactive world map.
  - **Why A\*?** Unlike blind search (BFS/Dijkstra), A\* uses an admissible great-circle (Haversine) heuristic to guide exploration toward the destination—expanding far fewer edges on a global network while still guaranteeing the optimal route.
- **Local Segment Comparison:** Compare and rank competing transport options (e.g., bus vs. train) between two hubs using [Timsort](#timsort) (`sorted()`) and a deterministic scoring formula.
- **Real-Time Network Management:** Add new hubs and transport legs directly from the web UI with atomic JSON persistence and automatic walk-transfer generation within 2 km.

---

## Project Structure

```text
bessie-travel/
├── db/
│   ├── data/transit_network.json   # Unified JSON database of hubs & transport legs
│   └── storage/                    # Models, atomic JsonStore, TransitRepository, seed
├── backend/
│   ├── models.py                   # OOP vehicle classes (Bus, Train, Airplane, WalkTransfer)
│   ├── graph.py                    # WorldTransportGraph & local segment sorting
│   ├── astar.py                    # A* search algorithm & Haversine heuristic
│   └── main.py                     # FastAPI REST server, CORS, and static frontend serving
├── frontend/
│   ├── index.html & styles.css     # Web UI layout (Leaflet.js + OpenStreetMap)
│   ├── api.js                      # REST API client
│   ├── animator.js                 # Map rendering & A* exploration/route animations
│   └── app.js                      # UI event handlers
├── tests/
│   ├── backend/                    # Unit & API tests (pytest)
│   ├── db/                         # DB test directory
│   └── frontend/                   # Frontend test directory
└── requirements.txt                # Python virtual environment dependencies
```

---

## How to Run

### 1. Create & Activate a Virtual Environment
**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```
**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Install Dependencies
```bash
pip install -r bessie-travel/requirements.txt
```

### 3. Start the Server
Run Uvicorn from the repository root (`Bessie-Travel/`):

**Linux / macOS:**
```bash
PYTHONPATH=bessie-travel:bessie-travel/db uvicorn backend.main:app --reload --port 8000
```
**Windows (PowerShell):**
```powershell
$env:PYTHONPATH = "bessie-travel;bessie-travel\db"
uvicorn backend.main:app --reload --port 8000
```

### 4. Use the App
- **Web UI:** Open `http://localhost:8000` in your browser.
  - Select an origin hub, destination hub, and preference (`fastest`, `cheapest`, `balanced`), then click **Search** to watch A\* explore and highlight the best route.
  - Use the side forms to add new hubs or transport legs in real time.
- **API Docs (Swagger):** Open `http://localhost:8000/docs`.

### 5. Run Backend Tests
```bash
python -m pytest bessie-travel/tests/backend -v
```

---

## Links
- **GitHub Repository:** `https://github.com/LissaMyata/Bessie-Travel`
- **YouTube Demonstration:** `https://youtu.be/3yZACfpDiqg`

---

<details id="timsort">
<summary><strong>What is Timsort?</strong> (click to expand)</summary>

Python's built-in `sorted()` uses **Timsort**, a hybrid sorting algorithm derived from **Merge Sort** and **Insertion Sort**. It detects already-ordered runs in real-world data, runs in $O(n \log n)$ worst-case time ($O(n)$ best-case), and is **stable**—making it ideal for deterministic multi-key ranking of competing transport legs.

</details>
