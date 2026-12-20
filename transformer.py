# transformer.py
import json
import pandas as pd
from pathlib import Path

def transform_json_files(raw_dir_path: str = "data/raw") -> pd.DataFrame:
    raw_dir = Path(raw_dir_path)
    all_matches = []
    for filepath in raw_dir.glob("*.json"):
        if "table_" in filepath.name:
            continue
        try:
            league = "1. Bundesliga" if "bl1" in filepath.name else "2. Bundesliga"
            season = int(filepath.name.split("_")[1].split(".")[0])
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                for match in data:
                    goals_t1, goals_t2 = None, None
                    for result in match.get("matchResults", []):
                        if result.get("resultName") == "Endergebnis":
                            goals_t1 = result.get("pointsTeam1")
                            goals_t2 = result.get("pointsTeam2")
                    all_matches.append({
                        "match_id": match.get("matchID"),
                        "league": league,
                        "season": season,
                        "matchday": match.get("group", {}).get("groupOrderID", 1),
                        "team1": match.get("team1", {}).get("teamName"),
                        "team2": match.get("team2", {}).get("teamName"),
                        "goals_t1": goals_t1,
                        "goals_t2": goals_t2,
                        "is_finished": match.get("matchIsFinished", False)
                    })
        except Exception as e:
            pass
    return pd.DataFrame(all_matches)
