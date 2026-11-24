from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # src/rx/config.py -> rx/

BASE_URL = "https://data.medicaid.gov"
CATALOG_URL = "/data.json"
API_URL = "/api/1/datastore/query"
SOURCE_TITLE = {
    "sdud": "State Drug Utilization Data",
    "nadac": "NADAC (National Average Drug Acquisition Cost)",
}
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
