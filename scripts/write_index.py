#!/usr/bin/env python3
"""Schreibt eine kleine Statusseite (public/index.html) mit Adressen und Zahlen."""
import datetime as dt
import html
import json
import os
import re
import sys

NAME = sys.argv[1] if len(sys.argv) > 1 else "mama"
OUT = "index.html" if NAME == "mama" else f"{NAME}.html"
TITLE = {"mama": "Französisches Fernsehen", "steven": "Deutsch & Brasilianisch", "kinder": "Kinderfernsehen Deutsch & Französisch"}.get(NAME, NAME)
GROUP_RX = {"mama": "[1234]", "steven": "[1235-6]", "kinder": "[13]"}.get(NAME, "[0-8]")

base = os.environ.get("PAGES_BASE", "https://stevo2301.github.io/TV")
stats = json.load(open(f"build/{NAME}.stats.json", encoding="utf-8"))
epg = {}
if os.path.exists(f"build/{NAME}.epgstats.json"):
    epg = json.load(open(f"build/{NAME}.epgstats.json", encoding="utf-8"))

programmes = 0
per_channel = {}
if os.path.exists(f"public/{NAME}.xml"):
    xml = open(f"public/{NAME}.xml", encoding="utf-8").read()
    for cid in re.findall(r'<programme [^>]*channel="([^"]+)"', xml):
        per_channel[cid] = per_channel.get(cid, 0) + 1
    programmes = sum(per_channel.values())

top_rows = []
m3u = open(f"public/{NAME}.m3u", encoding="utf-8").read()
for tvg_id, group, name in re.findall(r'tvg-id="([^"]*)"[^\n]*group-title="(' + GROUP_RX + r'[^"]*)",([^\n]+)', m3u):
    top_rows.append((group.split(" ")[0], name, per_channel.get(tvg_id, 0)))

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
top_table = "\n".join(
    f"<tr><td>{html.escape(g)}</td><td>{html.escape(n)}</td><td>{c}</td></tr>" for g, n, c in top_rows
)
page = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TV – Status</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
code{{background:#f2f2f2;padding:.15rem .35rem;border-radius:4px;word-break:break-all}}
td{{padding:.25rem .75rem .25rem 0;vertical-align:top}}</style></head>
<body>
<h1>{TITLE}</h1>
<p><b>Playlist (M3U):</b><br><code>{base}/{NAME}.m3u</code></p>
<p><b>Programmführer (EPG, XMLTV):</b><br><code>{base}/{NAME}.xml</code><br>
gepackt: <code>{base}/{NAME}.xml.gz</code></p>
<table>{table}</table>
<h2>Hauptsender und Programmdaten</h2>
<table><tr><td><b>Gruppe</b></td><td><b>Sender</b></td><td><b>Sendungen im EPG</b></td></tr>
{top_table}</table>
<p>Wird jede Nacht automatisch aktualisiert. Quelle: iptv-org (Streams) und iptv-org/epg (Programmdaten).</p>
</body></html>
"""
os.makedirs("public", exist_ok=True)
open(os.path.join("public", OUT), "w", encoding="utf-8").write(page)
print(OUT, "geschrieben")
