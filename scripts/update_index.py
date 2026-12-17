from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import os
import re
import urllib.request

API_BASE = "https://api.football-data.org/v4"
API_KEY = os.environ.get("FOOTBALL_DATA_API_KEY", "").strip()

def fetch_json(endpoint: str) -> dict:
    req = urllib.request.Request(
        f"{API_BASE}{endpoint}",
        headers={
            "X-Auth-Token": API_KEY,
            "User-Agent": "CronacaBrianzaBot/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def build_monza_data() -> dict | None:
    if not API_KEY:
        print("FOOTBALL_DATA_API_KEY non impostata: salto aggiornamento calcio.")
        return None

    standings_raw = fetch_json("/competitions/SA/standings")
    matches_raw = fetch_json("/competitions/SA/matches")

    table = []
    for group in standings_raw.get("standings", []):
        if group.get("type") == "TOTAL":
            for row in group.get("table", []):
                team_name = row.get("team", {}).get("name", "")
                table.append({
                    "pos": row.get("position"),
                    "team": row.get("team", {}).get("shortName") or team_name,
                    "pt": row.get("points"),
                    "g": row.get("playedGames"),
                    "v": row.get("won"),
                    "n": row.get("draw"),
                    "p": row.get("lost"),
                    "gf": row.get("goalsFor"),
                    "gs": row.get("goalsAgainst"),
                    "dr": row.get("goalDifference"),
                    "isMonza": "monza" in team_name.lower(),
                })
            break

    monza_matches = []
    for m in matches_raw.get("matches", []):
        home = m.get("homeTeam", {}).get("name", "")
        away = m.get("awayTeam", {}).get("name", "")
        if "monza" in home.lower() or "monza" in away.lower():
            ft = m.get("score", {}).get("fullTime", {})
            monza_matches.append({
                "matchday": m.get("matchday"),
                "date": m.get("utcDate"),
                "status": m.get("status"),
                "home": m.get("homeTeam", {}).get("shortName") or home,
                "away": m.get("awayTeam", {}).get("shortName") or away,
                "homeScore": ft.get("home"),
                "awayScore": ft.get("away"),
            })

    now_it = datetime.now(ZoneInfo("Europe/Rome"))
    return {
        "updatedAt": now_it.strftime("%d/%m/%Y %H:%M"),
        "standings": table,
        "matches": monza_matches,
    }

def main() -> None:
    now_it = datetime.now(ZoneInfo("Europe/Rome"))
    stamp = now_it.strftime("%d/%m/%Y alle %H:%M")

    # 1. Aggiorna data/monza.json
    try:
        monza_data = build_monza_data()
        if monza_data:
            data_dir = Path("data")
            data_dir.mkdir(exist_ok=True)
            (data_dir / "monza.json").write_text(
                json.dumps(monza_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print("Aggiornato data/monza.json con successo.")
    except Exception as e:
        print(f"Errore aggiornamento football-data.org: {e}")

    # 2. Aggiorna marker in index.html
    index_path = Path("index.html")
    if index_path.exists():
        html = index_path.read_text(encoding="utf-8")
        marker = f"<!-- AUTO_BUILD: {stamp} -->"
        if "<!-- AUTO_BUILD:" in html:
            html = re.sub(r"<!-- AUTO_BUILD:.*?-->", marker, html)
        elif "</body>" in html:
            html = html.replace("</body>", f"{marker}\n</body>")
        index_path.write_text(html, encoding="utf-8")
        print(f"Aggiornato index.html ({stamp})")

if __name__ == "__main__":
    main()
