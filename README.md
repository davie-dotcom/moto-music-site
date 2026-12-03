# Moto Music Records – Website

Live: https://bucolic-cassata-b706bd.netlify.app

## Wöchentliches Auto-Update (kostenlos)

Jeden Montag läuft eine GitHub Action (`.github/workflows/weekly-update.yml`):

1. holt die Kataloge von **Moto Music**, **No Acting Vibes**, **DeepArt Sounds** und die
   Diskografien von **Dan Piu** und **Dawn Of The Underworld** über die kostenlose Discogs-API,
2. ergänzt neue Releases (mit Cover) in `data/releases.json` und in der Discography-Seite,
3. aktualisiert die Release-Zahlen und die Listen „Latest Releases“ (Startseite, Discography,
   Dan-Piu-Karte) – ersetzt die früheren Bandcamp-„Feeds“, die nie Daten lieferten,
4. committet nur wenn sich etwas geändert hat – Netlify deployt den Commit automatisch.

Ergebnis jedes Laufs: GitHub → Actions → letzter Lauf → *Summary* („Neue Releases“).

## Einmalige Einrichtung (ca. 10 Minuten)

1. **Repo anlegen:** github.com → New repository → z. B. `moto-music-site` (public = unbegrenzt
   gratis Actions; private = 2000 Gratis-Minuten/Monat, ein Lauf braucht ~1 Minute).
   Alle Dateien aus diesem Paket hochladen („Add file → Upload files“, inkl. Ordner `.github`).
2. **Discogs-Token:** discogs.com → Settings → Developers → *Generate new token*.
   Im Repo: Settings → Secrets and variables → Actions → *New repository secret*
   → Name `DISCOGS_TOKEN`, Wert = Token.
3. **Netlify mit dem Repo verbinden:** app.netlify.com → Projekt *bucolic-cassata-b706bd* →
   Project configuration → Build & deploy → *Link repository* → GitHub → Repo wählen.
   Build command leer lassen, Publish directory `.`. Ab dann deployt jeder Commit automatisch.
4. **Test:** Repo → Actions → *Weekly discography update* → *Run workflow*.

## Manuell pflegen

- Texte, Bios, Bilder: direkt in `index.html` bearbeiten (GitHub-Editor reicht).
- Releases korrigieren: in `data/releases.json` den Eintrag ändern – die Discography wird
  beim nächsten Lauf daraus neu geschrieben. **Nicht** die Release-Zeilen zwischen den
  `<!-- DISC:... -->`-Markern direkt bearbeiten, die werden überschrieben.
- Einen Discogs-Eintrag dauerhaft ausschliessen: Katalognummer in `"ignore"` eintragen.
- Weitere Aliase automatisch verfolgen: Discogs-Artist-ID in `ARTISTS` in
  `scripts/update_releases.py` ergänzen.

## Sicherheitsnetz

Das Skript bricht ab, ohne etwas zu ändern, wenn die DIV-Struktur nicht mehr stimmt oder ein
Marker fehlt. Jede Änderung ist ein Git-Commit und lässt sich mit einem Klick zurücksetzen.
