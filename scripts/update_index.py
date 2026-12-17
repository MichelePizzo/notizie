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

def parse_table(rows: list) -> list:
    parsed = []
    for row in rows or []:
        team_name = row.get("team", {}).get("name", "")
        parsed.append({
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
    parsed.sort(key=lambda x: (x["pos"] if x["pos"] is not None else 999))
    return parsed

def build_monza_data() -> dict | None:
    if not API_KEY:
        print("FOOTBALL_DATA_API_KEY non impostata: salto aggiornamento calcio.")
        return None

    standings_raw = fetch_json("/competitions/SA/standings")
    matches_raw = fetch_json("/competitions/SA/matches")

    scorers = []
    try:
        scorers_raw = fetch_json("/competitions/SA/scorers?limit=20")
        for s in scorers_raw.get("scorers", []) or []:
            player_name = (s.get("player") or {}).get("name", "").strip()
            goals = s.get("goals")
            if not player_name or goals is None:
                continue
            team = s.get("team") or {}
            team_name = team.get("name", "")
            scorers.append({
                "name": player_name,
                "team": team.get("shortName") or team_name,
                "goals": goals,
                "penalties": s.get("penalties") if s.get("penalties") is not None else 0,
                "assists": s.get("assists") if s.get("assists") is not None else 0,
                "played": s.get("playedMatches") if s.get("playedMatches") is not None else 0,
                "isMonza": "monza" in team_name.lower(),
            })
        scorers.sort(key=lambda x: (-x["goals"], -x["assists"], x["name"]))
    except Exception as e:
        print(f"Avviso marcatori: {e}")

    standings_map = {"TOTAL": [], "HOME": [], "AWAY": []}
    for group in standings_raw.get("standings", []) or []:
        g_type = group.get("type", "")
        if g_type in standings_map:
            standings_map[g_type] = parse_table(group.get("table", []))

    monza_matches = []
    for m in matches_raw.get("matches", []) or []:
        home = (m.get("homeTeam") or {}).get("name", "")
        away = (m.get("awayTeam") or {}).get("name", "")
        if "monza" in home.lower() or "monza" in away.lower():
            score = m.get("score") or {}
            ft = score.get("fullTime") or {}
            ht = score.get("halfTime") or {}
            referees = m.get("referees") or []
            ref_name = referees[0].get("name") if referees else None
            monza_matches.append({
                "matchday": m.get("matchday"),
                "date": m.get("utcDate"),
                "status": m.get("status"),
                "home": (m.get("homeTeam") or {}).get("shortName") or home,
                "away": (m.get("awayTeam") or {}).get("shortName") or away,
                "homeIsMonza": "monza" in home.lower(),
                "homeScore": ft.get("home"),
                "awayScore": ft.get("away"),
                "htHome": ht.get("home"),
                "htAway": ht.get("away"),
                "referee": ref_name,
            })

    monza_matches.sort(key=lambda x: (
        x["matchday"] if x["matchday"] is not None else 999,
        x["date"] or "",
    ))

    finished = [
        m for m in monza_matches
        if m["status"] == "FINISHED" and m["homeScore"] is not None and m["awayScore"] is not None
    ]
    recent_form = []
    for m in finished[-5:]:
        if m["homeScore"] == m["awayScore"]:
            recent_form.append("N")
        elif (m["homeIsMonza"] and m["homeScore"] > m["awayScore"]) or (
            not m["homeIsMonza"] and m["awayScore"] > m["homeScore"]
        ):
            recent_form.append("V")
        else:
            recent_form.append("P")

    now_it = datetime.now(ZoneInfo("Europe/Rome"))
    return {
        "updatedAt": now_it.strftime("%d/%m/%Y %H:%M"),
        "standings": standings_map["TOTAL"],
        "standingsByType": standings_map,
        "form": recent_form,
        "scorers": scorers,
        "matches": monza_matches,
    }

def main() -> None:
    now_it = datetime.now(ZoneInfo("Europe/Rome"))
    stamp = now_it.strftime("%d/%m/%Y alle %H:%M")

    try:
        monza_data = build_monza_data()
        if monza_data:
            data_dir = Path("data")
            data_dir.mkdir(exist_ok=True)
            (data_dir / "monza.json").write_text(
                json.dumps(monza_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print("Aggiornato data/monza.json.")
    except Exception as e:
        print(f"Errore aggiornamento football-data.org: {e}")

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
