#!/usr/bin/env python3
"""Schreibt eine kleine Statusseite (public/index.html) mit Adressen und Zahlen."""
import datetime as dt
import html
import json
import os
import re

base = os.environ.get("PAGES_BASE", "https://stevo2301.github.io/TV")
stats = json.load(open("build/mama.stats.json", encoding="utf-8"))
epg = {}
if os.path.exists("build/mama.epgstats.json"):
    epg = json.load(open("build/mama.epgstats.json", encoding="utf-8"))

programmes = 0
if os.path.exists("public/mama.xml"):
    programmes = len(re.findall(r"<programme ", open("public/mama.xml", encoding="utf-8").read()))

now = dt.datetime.now(dt.timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
rows = [
    ("Stand", now),
    ("Sender in der Playlist", stats["sender"]),
    ("Ersatz-Streams", stats["ersatz_streams"]),
    ("Sender mit EPG-Quelle", epg.get("mit_epg_quelle", "–")),
    ("Sendungen im EPG", programmes),
    ("Aussortiert (Bezahlsender / IP / Sammelseiten)",
     f'{stats["entfernt"]["Bezahlsender"]} / {stats["entfernt"]["IP-Adresse"]} / {stats["entfernt"]["Sammelseite"]}'),
    ("Nicht erreichbar aussortiert", stats["tote_streams"]),
]
table = "\n".join(f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>" for k, v in rows)
page = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TV – Status</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
code{{background:#f2f2f2;padding:.15rem .35rem;border-radius:4px;word-break:break-all}}
td{{padding:.25rem .75rem .25rem 0;vertical-align:top}}</style></head>
<body>
<h1>Französisches Fernsehen</h1>
<p><b>Playlist (M3U):</b><br><code>{base}/mama.m3u</code></p>
<p><b>Programmführer (EPG, XMLTV):</b><br><code>{base}/mama.xml</code><br>
gepackt: <code>{base}/mama.xml.gz</code></p>
<table>{table}</table>
<p>Wird jede Nacht automatisch aktualisiert. Quelle: iptv-org (Streams) und iptv-org/epg (Programmdaten).</p>
</body></html>
"""
os.makedirs("public", exist_ok=True)
open("public/index.html", "w", encoding="utf-8").write(page)
print("index.html geschrieben")
