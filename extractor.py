# extractor.py
import json
import requests
from pathlib import Path

class OpenLigaExtractor:
    def __init__(self, raw_dir: str = "data/raw"):
        self.raw_dir = Path(raw_dir)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.base_url = "https://api.openligadb.de"
        
    def fetch_and_save(self, league: str, season: int):
        path = f"getmatchdata/{league}/{season}"
        try:
            r = requests.get(f"{self.base_url}/{path}", timeout=30)
            r.raise_for_status()
            data = r.json()
            file_path = self.raw_dir / f"{league}_{season}.json"
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return len(data)
        except Exception as e:
            print(f"Error fetching {league} {season}: {e}")
            return 0
