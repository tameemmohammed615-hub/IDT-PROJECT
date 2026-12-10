# EcoCampus: Smart Waste Segregation & Tracking System

EcoCampus is a demo-ready Flask and vanilla-JavaScript dashboard for monitoring campus waste bins, planning collection routes and analysing waste patterns.

The demo is themed for REVA University, Kattigenahalli, Yelahanka, Bengaluru. Campus locations are explicitly approximate and editable.

## Problem

Campuses often mix wet, dry, recyclable and electronic waste. Overflow is discovered late and collection vehicles visit bins inefficiently. EcoCampus combines simulated IoT fill data, alerts, graph routing and analytics to improve operations.

## Features

- Live dashboard with 5-second polling and animated KPIs
- Simulated WET, DRY, RECYCLABLE and E_WASTE sensors
- Full-battery/status alerts and one-time overflow alert deduplication
- Dijkstra route planning with nearest-neighbour + 2-opt ordering
- Fill-time linear regression and urgent-bin priority queue
- Leaflet campus map and animated route path
- Chart.js analytics and hourly heatmap
- Public complaint form and Green Score leaderboard
- Admin CRUD controls, staff users, seed reset and CSV export
- REVA University branding, campus configuration endpoint and About page
- Haversine-based REVA road graph and simulated auto-collection crew
- Dark mode and responsive mobile sidebar

## Architecture

```text
Browser HTML / CSS / JS
  |  REST fetch every 5 seconds
Flask Blueprints --> SQLite / SQLAlchemy
  |                    |
  |                    +-- SensorReading history
  |                    +-- Bin / Block / Edge / Alert
  |                    +-- CollectionLog / Complaint
  |
  +-- Graph algorithms / Prediction / Priority Queue
```

## Entity Relationship Diagram

```text
Block 1---many Bin 1---many SensorReading
  |             |            |
  |             +---many Alert
  |             +---many CollectionLog
  +---many Edge (directed road links)
  +---many Complaint

User 1---many CollectionLog
User zone many-to-one Block
```

## Setup

Requires Python 3.10+.

```powershell
cd ecocampus
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. The SQLite database `ecocampus.db` and demo data are created automatically.

## Demo Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@eco.com | admin123 |
| Collection Staff | staff@eco.com | staff123 |

## Algorithms

- **Campus adjacency graph:** `O(V + E)` build time.
- **Dijkstra:** A min-heap computes shortest paths in `O((V + E) log V)`.
- **Collection route:** Urgent blocks are visited by nearest-neighbour; 2-opt improves the ordering. Complexity is approximately `O(k^3 + kV log V)`, where `k` is urgent block count.
- **Urgent-bin max heap:** Ranked in `O(n log n)`, using a heap implementation.
- **Fill prediction:** Manual linear regression scans all readings in `O(n)`.

## Campus Layout

The demo models these 17 campus blocks plus a Waste Collection Depot:

| Category | Blocks |
|---|---|
| Academic | C.V. Raman Block (CVR), Sir M. Visvesvaraya Block (SMV), Swami Vivekananda Block (SVB), Science Block - PUC (SCI), Admin Block (ADM) |
| Facilities | Library (LIB), Sports Field (SPF) |
| Boys Hostels | Boys Hostel 1 (BH1), Boys Hostel 2 (BH2), Boys Hostel 3 (BH3), Boys Hostel 4 (BH4) |
| Girls Hostels | Girls Hostel 1 (GH1), Girls Hostel 2 (GH2), Girls Hostel 3 (GH3), Girls Hostel 4 (GH4) |
| Food | Food Court (Block A) (FC), Mess (Block D) (MESS) |
| Depot | Waste Collection Depot (DEPOT) |

Coordinates are approximate, centred near `13.1150, 77.6340`. Edit one `CODE, latitude, longitude` line in `coordinates.txt` and restart the app to update the map, seeded locations and Haversine road distances. Theme colours, team placeholders and other campus settings live in `campus_config.py`. Put a REVA logo image at `static/img/reva_logo.png`; without the file the app displays a REVA text badge.

Mess and Food Court wet bins have 120 L capacity. Other bins are seeded around 60-80 L for wet waste and 60-100 L for other waste types. Every campus block has wet, dry and recyclable bins; Admin Block, Library and Science Block also have e-waste bins.

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/bins` | List/filter bins |
| GET | `/api/bins/<id>` | Bin details |
| POST/PUT/DELETE | `/api/bins[/<id>]` | Bin CRUD (admin) |
| GET | `/api/bins/<id>/history?hours=24` | Sensor history |
| GET | `/api/blocks` | Blocks and worst status |
| GET | `/api/alerts` | Alert feed |
| POST | `/api/alerts/<id>/resolve` | Resolve alert |
| GET | `/api/route?threshold=70` | Optimized route |
| POST | `/api/collect/<bin_id>` | Mark bin collected |
| GET | `/api/analytics/summary` | KPI summary |
| GET | `/api/analytics/by-block` | Block fill averages |
| GET | `/api/analytics/by-type` | Waste volume by type |
| GET | `/api/analytics/hourly-pattern` | Weekly hourly pattern |
| GET | `/api/analytics/weekly-trend` | Seven-day trend |
| GET | `/api/green-score` | Block leaderboard |
| POST/GET | `/api/complaints` | Submit/list complaints |
| PUT | `/api/complaints/<id>` | Update complaint status |
| GET | `/api/report/export?format=csv` | CSV export (admin) |
| POST | `/api/admin/simulate-fill/<bin_id>` | Set bin to 95% |
| POST | `/api/admin/sim-speed` | Set 1x/5x/20x simulation |

## Tests

```powershell
pytest -q
```

## Updated 5-Minute Demo Script

1. **Login as admin** at `/login` using `admin@eco.com`; point out the REVA University identity and campus tagline.
2. **Watch the dashboard**: filters work and bins refresh every five seconds.
3. **Trigger overflow**: open Admin, select a bin, and choose "Fill to 95%".
4. **Show alert and map**: view the live alert feed, open Alerts, and open Campus Map to see block-type marker colours, the depot and optimized route.
5. **Switch to staff**: logout and login as `staff@eco.com`.
6. **Generate route**: adjust the threshold and generate the optimized collection route. Call out the naive vs optimized distance saved.
7. **Mark collected**: collect a bin and show its fill reset to 0.
8. **View analytics**: explain charts, heatmap and fill-rate predictions.
9. **Submit a complaint**: open Green Score as a public visitor, submit a wrong-segregation report, then switch to admin Reports and resolve it.
10. **Show Green Score**: rank blocks and explain the Gold/Silver/Bronze badges.
11. **Show About and configuration**: visit `/about` and `/api/config`; explain coordinate edits through `coordinates.txt`.

## Screenshots

Add screenshots here after running the demo.

## Future Scope

- ESP32 + HC-SR04 ultrasonic hardware integration
- MQTT sensor transport
- Mobile staff application
- Machine-learning fill prediction
- Cloud deployment and multi-campus support
