#!/usr/bin/env python3
"""Erzeugt eine eigene channels.xml fuer den iptv-org EPG-Grabber.

Aufruf: python scripts/build_epg_channels.py build/mama.ids.json <pfad/zu/epg> build/mama.channels.xml
Pro Sender wird genau eine Quelle gewaehlt (bevorzugt franzoesische/schweizer Seiten
mit Status "gruen" laut SITES.md). Die xmltv_id wird auf die tvg-id der Playlist gesetzt,
damit Player Sender und Programm zuordnen koennen.
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

PREFERRED_SITES = [
    "programme-tv.net", "tv.sfr.fr", "chaines-tv.orange.fr",
    "tv-programme.telecablesat.fr", "rts.ch", "tv.blue.ch", "france.tv",
    "mon-programme-tv.be", "canalplus.com", "tvhebdo.com",
]
# Quellen, die von GitHub aus erfahrungsgemaess nichts liefern, ganz hinten einsortieren
LAST_RESORT_SITES = ["teleboy.ch"]
# Sender, deren Programm in iptv-org/epg unter einer anderen ID gefuehrt wird
ALIASES = {
    "CanalAlphaJura.ch": "CanalAlphaJU.ch",
    "CanalAlphaNeuchatel.ch": "CanalAlphaNE.ch",
}


def green_sites(epg_dir):
    path = os.path.join(epg_dir, "SITES.md")
    ok = set()
    if not os.path.exists(path):
        return None
    for line in open(path, encoding="utf-8"):
        m = re.search(r'<a href="sites/([^"]+)">', line)
        if m and "🟢" in line:
            ok.add(m.group(1))
    return ok


def main():
    ids_path, epg_dir, out_path = sys.argv[1:4]
    preferred = PREFERRED_SITES
    if len(sys.argv) > 4:
        # Optional: eigene Reihenfolge der Quellen aus der Playlist-Konfiguration
        cfg = json.load(open(sys.argv[4], encoding="utf-8"))
        preferred = cfg.get("epg_preferred_sites", PREFERRED_SITES)
    wanted = json.load(open(ids_path, encoding="utf-8"))
    green = green_sites(epg_dir)

    exact, base = {}, {}
    for f in glob.glob(os.path.join(epg_dir, "sites", "*", "*.channels.xml")):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for ch in root.iter("channel"):
            xid = (ch.get("xmltv_id") or "").strip()
            site = ch.get("site")
            if not xid or not site:
                continue
            if green is not None and site not in green:
                continue
            item = (site, ch.get("site_id"), ch.get("lang") or "", (ch.text or "").strip())
            exact.setdefault(xid, []).append(item)
            base.setdefault(xid.split("@")[0], []).append(item)

    def rank(item):
        site, _, lang, _ = item
        if site in preferred:
            pref = preferred.index(site)
        elif site in LAST_RESORT_SITES:
            pref = 999
        else:
            pref = len(preferred)
        return (pref, lang != "fr", site)

    lines, found, missing = [], 0, []
    for tvg_id in wanted:
        feed = tvg_id.split("@")[1] if "@" in tvg_id else ""
        b = tvg_id.split("@")[0]
        opts = list(exact.get(tvg_id) or [])
        if not opts and not re.search(r"plus\d|\+\d", feed, re.I):
            # Fallback auf den Sender ohne Feed (nicht fuer zeitversetzte "+1"-Feeds)
            opts = list(base.get(b) or [])
        opts += base.get(ALIASES.get(b, ""), [])
        if not opts:
            missing.append(tvg_id)
            continue
        site, site_id, lang, name = sorted(opts, key=rank)[0]
        lines.append(
            f"  <channel site={quoteattr(site)} lang={quoteattr(lang)} "
            f"xmltv_id={quoteattr(tvg_id)} site_id={quoteattr(site_id)}>{escape(name)}</channel>"
        )
        found += 1

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<channels>\n')
        f.write("\n".join(lines) + "\n</channels>\n")
    stats = {"mit_epg_quelle": found, "ohne_epg_quelle": len(missing)}
    with open(out_path.replace(".channels.xml", ".epgstats.json"), "w", encoding="utf-8") as f:
        json.dump({**stats, "ohne_epg_liste": missing}, f, indent=1)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
