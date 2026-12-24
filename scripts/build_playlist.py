#!/usr/bin/env python3
"""Baut eine gefilterte M3U-Playlist aus den Daten von iptv-org.

Aufruf:  python scripts/build_playlist.py config/mama.json public
Erzeugt: public/<name>.m3u und build/<name>.ids.json (Kanal-IDs fuer den EPG)
"""
import concurrent.futures as cf
import ipaddress
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

API_URLS = [
    "https://iptv-org.github.io/api/{}.json",
    "https://raw.githubusercontent.com/iptv-org/api/gh-pages/{}.json",
]
PAGES_BASE = os.environ.get("PAGES_BASE", "https://stevo2301.github.io/TV")
DATA_DIR = os.environ.get("IPTV_DATA_DIR")  # optional: lokale JSON-Dateien (Tests)
CHECK_STREAMS = os.environ.get("CHECK_STREAMS", "1") == "1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def load(name):
    if DATA_DIR:
        with open(os.path.join(DATA_DIR, name + ".json"), encoding="utf-8") as f:
            return json.load(f)
    last = None
    for tpl in API_URLS:
        try:
            req = urllib.request.Request(tpl.format(name), headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:  # naechste Quelle versuchen
            last = e
    raise RuntimeError(f"{name}.json nicht ladbar: {last}")


def is_raw_ip(host):
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def quality_num(q):
    m = re.match(r"(\d+)", q or "")
    return int(m.group(1)) if m else 0


def check(stream):
    """True = behalten. Nur eindeutige Fehler fuehren zum Aussortieren
    (Server unbekannt, Verbindung abgelehnt, 404/410). 403 & Timeouts bleiben,
    weil viele Streams nur aus Europa erreichbar sind (GitHub laeuft in den USA)."""
    headers = {"User-Agent": stream.get("user_agent") or UA}
    if stream.get("referrer"):
        headers["Referer"] = stream["referrer"]
    try:
        req = urllib.request.Request(stream["url"], headers=headers)
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read(512)
        return True
    except urllib.error.HTTPError as e:
        return e.code not in (404, 410)
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, socket.gaierror):
            return False
        if isinstance(reason, ConnectionRefusedError):
            return False
        return True
    except Exception:
        return True


def main():
    cfg_path, out_dir = sys.argv[1], sys.argv[2]
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)

    channels = {c["id"]: c for c in load("channels")}
    feeds = load("feeds")
    streams = load("streams")
    logos = load("logos")

    main_feed, feed_langs = {}, {}
    for fd in feeds:
        feed_langs[(fd["channel"], fd["id"])] = set(fd.get("languages") or [])
        if fd.get("is_main"):
            main_feed[fd["channel"]] = fd["id"]

    logo = {}
    for lg in logos:
        if lg.get("in_use", True) and lg["channel"] not in logo:
            logo[lg["channel"]] = lg["url"]

    # Streams ohne Kanal-ID, die ueber ihren Titel aufgenommen werden (z. B. GolfPass)
    title_rules = []
    for ts in cfg.get("title_streams", []):
        channels[ts["id"]] = {"id": ts["id"], "name": ts["name"], "is_nsfw": False, "closed": None}
        title_rules.append((re.compile(ts["match_title"], re.I), ts["id"]))
    if title_rules:
        for s in streams:
            if s.get("channel"):
                continue
            for rx, pid in title_rules:
                if rx.search(s.get("title") or ""):
                    s["channel"] = pid
                    break

    # Abschnitte: jeder hat eigene Filter (Sprache/Land), Gruppen und eine Restgruppe.
    # Alte Konfigurationen ohne "sections" bilden genau einen Abschnitt.
    sections = cfg.get("sections") or [{
        "languages": cfg.get("languages", []),
        "groups": cfg["groups"],
        "rest_group": cfg["rest_group"],
    }]
    all_groups = [g for sec in sections for g in sec["groups"]]
    wanted_ids = [cid for g in all_groups for cid in g["channels"]]
    wanted_section = {}
    for i, sec in enumerate(sections):
        for g in sec["groups"]:
            for cid in g["channels"]:
                wanted_section.setdefault(cid, i)

    def section_of(cid, feed):
        if cid in wanted_section:
            return wanted_section[cid]
        fl = feed_langs.get((cid, feed), set())
        country = channels[cid].get("country")
        for i, sec in enumerate(sections):
            if sec.get("languages") and not (fl & set(sec["languages"])):
                continue
            if sec.get("countries") and country not in sec["countries"]:
                continue
            if sec.get("categories") and not (set(channels[cid].get("categories") or []) & set(sec["categories"])):
                continue
            return i
        return None
    excl_ids = set(cfg.get("exclude_channels", []))
    excl_pat = re.compile("|".join(cfg.get("exclude_name_patterns", [])) or r"$^", re.I)
    excl_hosts = cfg.get("exclude_hosts", [])

    removed = {"Bezahlsender": 0, "IP-Adresse": 0, "Sammelseite": 0, "Ungültig": 0}
    candidates = []
    for s in streams:
        cid = s.get("channel")
        if not cid or cid not in channels:
            continue
        ch = channels[cid]
        if ch.get("is_nsfw") or ch.get("closed"):
            continue
        feed = s.get("feed") or main_feed.get(cid)
        sec_idx = section_of(cid, feed)
        if sec_idx is None:
            continue
        if cid not in wanted_ids and (
            cid in excl_ids or excl_pat.search(ch["name"]) or excl_pat.search(s.get("title") or "")
        ):
            removed["Bezahlsender"] += 1
            continue
        host = (urlparse(s["url"]).hostname or "").lower()
        if not host:
            removed["Ungültig"] += 1
            continue
        if cfg.get("exclude_raw_ip_hosts") and is_raw_ip(host):
            removed["IP-Adresse"] += 1
            continue
        if any(host == h or host.endswith("." + h) for h in excl_hosts):
            removed["Sammelseite"] += 1
            continue
        blocked = False
        for h, rule in cfg.get("restricted_hosts", {}).items():
            if (host == h or host.endswith("." + h)) and cid not in rule["allow_channels"]:
                blocked = True
        if blocked:
            removed["Bezahlsender"] += 1
            continue
        s = dict(s)
        s["_feed"] = feed
        s["_section"] = sec_idx
        candidates.append(s)

    dead = 0
    if CHECK_STREAMS:
        with cf.ThreadPoolExecutor(max_workers=32) as ex:
            ok = list(ex.map(check, candidates))
        dead = ok.count(False)
        candidates = [s for s, k in zip(candidates, ok) if k]

    def score(s):
        labels = s.get("labels") or []
        return (
            "Geo-blocked" not in labels,
            "Not 24/7" not in labels,
            s["_feed"] == main_feed.get(s["channel"]),
            quality_num(s.get("quality")),
        )

    by_channel = {}
    for s in candidates:
        by_channel.setdefault(s["channel"], []).append(s)
    for lst in by_channel.values():
        lst.sort(key=score, reverse=True)

    def entry(s, group, backup=False):
        cid = s["channel"]
        if cid.startswith("x:"):
            tvg_id = ""
        else:
            tvg_id = f"{cid}@{s['_feed']}" if s["_feed"] else cid
        title = channels[cid]["name"]
        if backup:
            extras = ([s["quality"]] if s.get("quality") else []) + list(s.get("labels") or [])
            if extras:
                title = f"{title} ({', '.join(extras)})"
        lines = [
            f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{channels[cid]["name"]}" '
            f'tvg-logo="{logo.get(cid, "")}" group-title="{group}",{title}'
        ]
        if s.get("user_agent"):
            lines.append(f"#EXTVLCOPT:http-user-agent={s['user_agent']}")
        if s.get("referrer"):
            lines.append(f"#EXTVLCOPT:http-referrer={s['referrer']}")
        lines.append(s["url"])
        return tvg_id, lines

    out, tvg_ids, missing, placed, order = [], [], [], set(), []
    for i, sec in enumerate(sections):
        for g in sec["groups"]:
            for cid in g["channels"]:
                if cid in by_channel and cid not in placed:
                    tid, lines = entry(by_channel[cid][0], g["title"])
                    out += lines
                    tvg_ids.append(tid)
                    placed.add(cid)
                    order.append(cid)
                elif cid not in by_channel:
                    missing.append(cid)
        rest_i = sorted(
            (c for c, lst in by_channel.items() if c not in placed and lst[0]["_section"] == i),
            key=lambda c: channels[c]["name"].lower(),
        )
        for cid in rest_i:
            tid, lines = entry(by_channel[cid][0], sec["rest_group"])
            out += lines
            tvg_ids.append(tid)
            placed.add(cid)
            order.append(cid)

    backups = 0
    for cid in order:
        for s in by_channel.get(cid, [])[1:]:
            tid, lines = entry(s, cfg["backup_group"], backup=True)
            out += lines
            tvg_ids.append(tid)
            backups += 1

    os.makedirs(out_dir, exist_ok=True)
    os.makedirs("build", exist_ok=True)
    epg_url = f"{PAGES_BASE}/{cfg['name']}.xml"
    with open(os.path.join(out_dir, cfg["name"] + ".m3u"), "w", encoding="utf-8") as f:
        f.write(f'#EXTM3U x-tvg-url="{epg_url}" url-tvg="{epg_url}"\n')
        f.write("\n".join(out) + "\n")
    with open(os.path.join("build", cfg["name"] + ".ids.json"), "w", encoding="utf-8") as f:
        json.dump(sorted(t for t in set(tvg_ids) if t), f, indent=1)

    stats = {
        "sender": len(placed),
        "ersatz_streams": backups,
        "entfernt": removed,
        "tote_streams": dead,
        "fehlende_wunschsender": missing,
    }
    with open(os.path.join("build", cfg["name"] + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=1, ensure_ascii=False)
    print(json.dumps(stats, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
