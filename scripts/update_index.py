from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import re
import urllib.request
import xml.etree.ElementTree as ET

FEEDS = [
    "https://www.tuttomonza.it/rss",
    "https://www.mbnews.it/feed/",
    "https://www.ansa.it/lombardia/notizie/lombardia_rss.xml",
    "https://www.ansa.it/sito/notizie/mondo/mondo_rss.xml",
]

def check_feeds_reachable() -> int:
    ok = 0
    req_headers = {"User-Agent": "Mozilla/5.0 (CronacaBot/1.0)"}
    for url in FEEDS:
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read(4096)
                ET.fromstring(data)
                ok += 1
        except Exception:
            pass
    return ok

def main() -> None:
    index_path = Path("index.html")
    if not index_path.exists():
        raise FileNotFoundError("index.html non trovato nella root del repository.")

    now_it = datetime.now(ZoneInfo("Europe/Rome"))
    stamp = now_it.strftime("%d/%m/%Y alle %H:%M")
    reachable = check_feeds_reachable()

    html = index_path.read_text(encoding="utf-8")

    marker_comment = f"<!-- AUTO_BUILD: {stamp} | RSS_OK: {reachable}/{len(FEEDS)} -->"
    if "<!-- AUTO_BUILD:" in html:
        html = re.sub(r"<!-- AUTO_BUILD:.*?-->", marker_comment, html)
    elif "</body>" in html:
        html = html.replace("</body>", f"{marker_comment}\n</body>")

    index_path.write_text(html, encoding="utf-8")
    print(f"Aggiornato index.html ({stamp}, feed verificati: {reachable}/{len(FEEDS)})")

if __name__ == "__main__":
    main()
