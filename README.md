# TV

Automatisch erzeugte IPTV-Playlist mit Programmführer (EPG) für französischsprachiges Fernsehen.

| Was | Adresse |
|---|---|
| Playlist (M3U) | https://stevo2301.github.io/TV/mama.m3u |
| EPG (XMLTV) | https://stevo2301.github.io/TV/mama.xml |
| EPG gepackt | https://stevo2301.github.io/TV/mama.xml.gz |
| Status | https://stevo2301.github.io/TV/ |

## So funktioniert es

Jede Nacht um 03:17 Uhr (MEZ) läuft `.github/workflows/update.yml`:

1. `scripts/build_playlist.py` lädt die Senderdaten von [iptv-org](https://github.com/iptv-org/iptv), nimmt alle französischsprachigen Sender und sortiert sie nach `config/mama.json`:
   1. Frankreich – beliebteste Sender (Marktanteil 2025 laut Médiamétrie)
   2. Schweiz
   3. International (TV5Monde, France 24)
   4. alle weiteren französischsprachigen Sender
   9. Ersatz-Streams
2. Aussortiert werden Bezahlsender, Streams von nackten IP-Adressen, bekannte Sammelseiten und Streams, deren Server nicht mehr existiert.
3. `scripts/build_epg_channels.py` wählt pro Sender eine Programmquelle aus [iptv-org/epg](https://github.com/iptv-org/epg), danach lädt der Grabber drei Tage Programm.
4. Alles wird über GitHub Pages veröffentlicht.

## Sender ändern

In `config/mama.json` die Listen unter `groups` anpassen (IDs wie `TF1.fr`, siehe iptv-org). Nach dem Speichern läuft die Aktualisierung automatisch.

## Hinweis

Die Streams stammen aus der öffentlichen Sammlung von iptv-org. Für Herkunft und Rechte der einzelnen Streams übernimmt dieses Repository keine Gewähr.
