"""REVA University campus settings and editable approximate map coordinates."""
from pathlib import Path

UNIVERSITY_NAME = "REVA University"
TAGLINE = "Smart Waste Management for a Greener Campus"
CAMPUS_CENTER = (13.1150, 77.6340)
MAP_ZOOM = 17
LOGO_PATH = "static/img/reva_logo.png"
PRIMARY_COLOR = "#102A43"
SECONDARY_COLOR = "#176B87"
ACCENT_COLOR = "#2E9D68"
TEAM = ["Student Team Member 1", "Student Team Member 2", "Student Team Member 3"]
GUIDE_NAME = "Faculty Guide Name"

# APPROXIMATE COORDINATES - replace with real values from Google Maps (right-click a building and copy lat/lng)
BLOCK_DEFINITIONS = [
    ("CVR", "C.V. Raman Block", "academic", 13.1158, 77.6330),
    ("SMV", "Sir M. Visvesvaraya Block", "academic", 13.1164, 77.6340),
    ("SVB", "Swami Vivekananda Block", "academic", 13.1157, 77.6351),
    ("SCI", "Science Block - PUC", "academic", 13.1147, 77.6329),
    ("ADM", "Admin Block", "academic", 13.1170, 77.6328),
    ("LIB", "Library", "facility", 13.1149, 77.6355),
    ("SPF", "Sports Field", "facility", 13.1133, 77.6356),
    ("BH1", "Boys Hostel 1", "hostel", 13.1138, 77.6317),
    ("BH2", "Boys Hostel 2", "hostel", 13.1132, 77.6322),
    ("BH3", "Boys Hostel 3", "hostel", 13.1127, 77.6327),
    ("BH4", "Boys Hostel 4", "hostel", 13.1122, 77.6332),
    ("GH1", "Girls Hostel 1", "hostel", 13.1137, 77.6354),
    ("GH2", "Girls Hostel 2", "hostel", 13.1133, 77.6358),
    ("GH3", "Girls Hostel 3", "hostel", 13.1129, 77.6362),
    ("GH4", "Girls Hostel 4", "hostel", 13.1125, 77.6366),
    ("FC", "Food Court (Block A)", "food", 13.1125, 77.6338),
    ("MESS", "Mess (Block D)", "food", 13.1117, 77.6336),
    ("DEPOT", "Waste Collection Depot", "depot", 13.1140, 77.6308),
]

COORDINATES_FILE = Path(__file__).resolve().with_name("coordinates.txt")


def _read_coordinates():
    """Read optional per-block coordinate overrides from coordinates.txt."""
    coordinates = {}
    if not COORDINATES_FILE.is_file():
        return coordinates
    for line_number, raw_line in enumerate(
            COORDINATES_FILE.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3:
            raise ValueError(f"{COORDINATES_FILE.name}:{line_number}: expected CODE, latitude, longitude")
        try:
            coordinates[parts[0].upper()] = (float(parts[1]), float(parts[2]))
        except ValueError as exc:
            raise ValueError(f"{COORDINATES_FILE.name}:{line_number}: coordinates must be numbers") from exc
    return coordinates


def _build_blocks():
    """Build the public block configuration with coordinate overrides applied."""
    overrides = _read_coordinates()
    return [
        {
            "code": code,
            "name": name,
            "type": block_type,
            "latitude": overrides.get(code, (latitude, longitude))[0],
            "longitude": overrides.get(code, (latitude, longitude))[1],
        }
        for code, name, block_type, latitude, longitude in BLOCK_DEFINITIONS
    ]


BLOCKS = _build_blocks()
CAMPUS_BLOCKS = [block for block in BLOCKS if block["type"] != "depot"]
DEPOT = next(block for block in BLOCKS if block["type"] == "depot")
