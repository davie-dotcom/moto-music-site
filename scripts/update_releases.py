#!/usr/bin/env python3
"""Weekly Moto Music discography update.

Pulls the catalogues of Moto Music, No Acting Vibes and DeepArt Sounds plus the
Dan Piu artist discographies from the free Discogs API, adds releases that are
not on the website yet (with cover), regenerates the discography blocks in
index.html and updates the release counts.

Env:
  DISCOGS_TOKEN  personal access token (free, discogs.com/settings/developers)
  OFFLINE_FIXTURES  optional path to a JSON file with mocked API responses (tests)
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "releases.json")
INDEX = os.path.join(ROOT, "index.html")

LABELS = {  # section -> (discogs label id, accepted catalogue prefixes)
    "moto": (12756, ("moto", "mm")),
    "nav": (11199, ("noact", "nav", "pop")),
    "das": (460260, ("das",)),
}
ARTISTS = [77730, 14827810]  # Dan Piu, Dawn Of The Underworld (add more alias IDs here)
OWN_LABELS = {"moto music", "no acting vibes", "deepartsounds"}
HEADER_PATTERNS = {  # section -> regex for "N releases" counters on the page
    "moto": r"(Est\. 1993 &middot; Zurich &middot; )(\d+)( [Rr]eleases)",
    "nav": r"(Est\. 1992 &middot; Zurich &middot; )(\d+)( [Rr]eleases)",
}
UA = "MotoMusicSiteUpdater/1.0 +https://bucolic-cassata-b706bd.netlify.app"


# ---------------------------------------------------------------- helpers
def api(path):
    fixtures = os.environ.get("OFFLINE_FIXTURES")
    if fixtures:
        return json.load(open(fixtures)).get(path, {})
    url = "https://api.discogs.com" + path
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Authorization": "Discogs token=" + os.environ["DISCOGS_TOKEN"],
    })
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(1.2)  # stay well under the 60 req/min limit
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print(f"  retry {attempt + 1} for {path}: {e}", file=sys.stderr)
            time.sleep(5)
    raise RuntimeError("Discogs API failed for " + path)


def paged(path):
    page, out = 1, []
    while True:
        sep = "&" if "?" in path else "?"
        data = api(f"{path}{sep}per_page=100&page={page}")
        out += data.get("releases", [])
        if page >= data.get("pagination", {}).get("pages", 1):
            return out
        page += 1


def cat_key(catno):
    """'dAS 006CD' -> 'das006', 'MM 010' -> 'moto010', 'NAV 97-05' -> 'nav97'."""
    s = re.sub(r"[^a-z0-9]", "", (catno or "").lower())
    m = re.match(r"([a-z]+)(\d+)", s)
    if not m:
        return s
    prefix = {"mm": "moto"}.get(m.group(1), m.group(1))
    return prefix + m.group(2).zfill(3)


def title_key(t):
    t = html.unescape(t or "").lower()
    t = re.sub(r"\b(e\.?p\.?|lp|ep)\b", "", t)
    return re.sub(r"[^a-z0-9]", "", t)


def esc(s):
    return html.escape(html.unescape(s or ""), quote=False).replace('"', "&quot;")


def fmt_of(r):
    f = r.get("format") or ""
    return esc(f.replace('"', '"')) if f else "Release"


def pretty_cat(section, catno):
    if section == "das":
        m = re.match(r"(?i)d\s*a\s*s\s*0*(\d+)\s*(.*)", catno)
        if m:
            return f"DAS {int(m.group(1)):03d}" + (f" {m.group(2).upper()}" if m.group(2) else "")
    if section == "moto":
        m = re.match(r"(?i)(?:moto|mm)\s*0*(\d+)", catno)
        if m:
            return f"MOTO {int(m.group(1)):03d}"
    return catno.upper()


# ---------------------------------------------------------------- update
def collect_new(db):
    rel = db["releases"]
    seen_ids = set(db.get("seen_discogs_ids", []))
    ignore = {cat_key(c) for c in db.get("ignore", [])}
    have_cat = {cat_key(r["cat"]) for r in rel if r["sec"] != "dp"}
    have_title = {title_key(r["title"]) for r in rel}
    added = []

    for sec, (label_id, prefixes) in LABELS.items():
        for r in paged(f"/labels/{label_id}/releases"):
            key = cat_key(r.get("catno"))
            if r["id"] in seen_ids or key in ignore:
                continue
            if not key.startswith(prefixes) or key in have_cat:
                continue
            entry = dict(sec=sec, cat=pretty_cat(sec, r["catno"]), title=esc(r["title"]),
                         artist=esc(re.sub(r"\s*\(\d+\)", "", r.get("artist", ""))), alias="",
                         year=str(r.get("year") or ""), fmt=fmt_of(r), img=r.get("thumb", ""),
                         note="", discogs_id=r["id"])
            rel.append(entry); added.append(entry)
            have_cat.add(key); have_title.add(title_key(r["title"])); seen_ids.add(r["id"])

    for artist_id in ARTISTS:
        for r in paged(f"/artists/{artist_id}/releases?sort=year&sort_order=desc"):
            if r.get("role") != "Main" or r["id"] in seen_ids:
                continue
            label = (r.get("label") or "").split(",")[0].strip()
            if label.lower() in OWN_LABELS:
                continue
            tk = title_key(r["title"])
            if tk in have_title:
                continue
            cat = esc(label) + (f" &middot; {esc(r['catno'])}" if r.get("catno") else "")
            entry = dict(sec="dp", cat=cat, title=esc(r["title"]),
                         artist=esc(re.sub(r"\s*\(\d+\)", "", r.get("artist") or "Dan Piu")), alias="",
                         year=str(r.get("year") or ""), fmt=fmt_of(r), img=r.get("thumb", ""),
                         note="", discogs_id=r["id"])
            first_dp = next((i for i, x in enumerate(rel) if x["sec"] == "dp"), len(rel))
            rel.insert(first_dp, entry); added.append(entry)  # newest on top
            have_title.add(tk); seen_ids.add(r["id"])

    db["seen_discogs_ids"] = sorted(seen_ids)
    return added


def sort_key(r):
    if r["sec"] == "dp":
        return (-int(re.sub(r"\D", "", r["year"]) or 0),)
    m = re.search(r"(\d+)", r["cat"])
    return (int(m.group(1)) if m else 9999, r["cat"])


ROW = ('<div style="display:flex;align-items:stretch;border-bottom:1px solid rgba(255,255,255,.04);min-height:120px;'
       'background:var(--bg2);transition:background .15s;" onmouseover="this.style.background=\'var(--bg3)\'" '
       'onmouseout="this.style.background=\'var(--bg2)\';"><div style="width:120px;min-width:120px;overflow:hidden;'
       'flex-shrink:0;background:var(--bg3);"><img src="{img}" alt="{title} cover" loading="lazy" '
       'onerror="this.style.display=\'none\'" style="width:120px;height:120px;object-fit:cover;display:block;"></div>'
       '<div style="display:flex;flex-direction:column;justify-content:center;gap:3px;flex:1;padding:10px 14px;'
       'border-left:1px solid var(--b);"><div style="font-size:9px;letter-spacing:2px;color:var(--a2);'
       'text-transform:uppercase;">{cat}</div><div style="font-family:var(--sf);font-size:17px;font-weight:300;'
       'color:var(--cr);line-height:1.2;">{title}</div><div style="font-size:9px;color:var(--mid);">{artist}{alias}</div>'
       '<div style="font-size:11px;color:var(--dim);">{year}</div><div style="font-size:9px;color:var(--dim);'
       'margin-top:2px;">{note}</div></div></div>\n')


def render(r):
    alias = (f'<span style="font-size:8px;color:var(--a2);"> = {r["alias"]}</span>' if r["alias"] else "")
    note = r["fmt"] + (" &middot; " + r["note"] if r["note"] else "")
    return ROW.format(img=r["img"], title=r["title"], cat=r["cat"], artist=r["artist"],
                      alias=alias, year=r["year"], note=note)


def write_html(db):
    page = open(INDEX, encoding="utf-8").read()
    for sec in ("moto", "nav", "das", "dp"):
        rows = [r for r in db["releases"] if r["sec"] == sec]  # keep curated order
        body = "".join(render(r) for r in rows)
        page, n = re.subn(rf"(<!-- DISC:{sec}:start -->\n).*?(<!-- DISC:{sec}:end -->)",
                          lambda m: m.group(1) + body + m.group(2), page, flags=re.S)
        if n != 1:
            raise SystemExit(f"marker for {sec} not found exactly once")
        if sec in HEADER_PATTERNS:
            page = re.sub(HEADER_PATTERNS[sec], lambda m: m.group(1) + str(len(rows)) + m.group(3), page)
    # integrity checks before writing
    if page.count("<div") != page.count("</div>"):
        raise SystemExit("div balance broken - aborting")
    open(INDEX, "w", encoding="utf-8").write(page)


FEED_URLS = {  # must match the RF list in the page script
    "moto": ("https://motomusiczurich.bandcamp.com/feed", "https://motomusiczurich.bandcamp.com"),
    "nav": ("https://noactingvibes.bandcamp.com/feed", "https://noactingvibes.bandcamp.com"),
    "das": ("https://deepartsounds.bandcamp.com/feed", "https://deepartsounds.bandcamp.com"),
    "dp": ("https://danpiu.bandcamp.com/feed", "https://danpiu.bandcamp.com"),
}


def build_latest(db, per_section=4):
    """Static replacement for the dead Bandcamp feeds: newest releases per section."""
    out = {}
    for sec, (feed, fallback) in FEED_URLS.items():
        rows = [(i, r) for i, r in enumerate(db["releases"]) if r["sec"] == sec]
        # label sections: later catalogue = newer; Dan Piu list: newest first already
        rows.sort(key=lambda x: (int(re.sub(r"\D", "", x[1]["year"])[:4] or 0), x[0] if sec != "dp" else -x[0]),
                  reverse=True)
        items = []
        for _, r in rows[:per_section]:
            link = (f"https://www.discogs.com/release/{r['discogs_id']}" if r.get("discogs_id") else
                    r.get("link") or fallback)
            items.append({"title": html.unescape(r["title"]), "link": link,
                          "pubDate": re.sub(r"\D", "", r["year"])[:4], "thumbnail": r["img"]})
        out[feed] = items
    return out


def write_latest(db):
    page = open(INDEX, encoding="utf-8").read()
    data = json.dumps(build_latest(db), ensure_ascii=False).replace("</", "<\\/")
    block = f"<script>window.MM_LATEST={data};</script>\n"
    page, n = re.subn(r"(<!-- LATEST:start -->\n).*?(<!-- LATEST:end -->)",
                      lambda m: m.group(1) + block + m.group(2), page, flags=re.S)
    if n != 1:
        raise SystemExit("LATEST marker not found exactly once")
    open(INDEX, "w", encoding="utf-8").write(page)


def main():
    if not os.environ.get("DISCOGS_TOKEN") and not os.environ.get("OFFLINE_FIXTURES"):
        msg = ("### Kein DISCOGS_TOKEN gesetzt\nRepo → Settings → Secrets and variables → Actions → "
               "`DISCOGS_TOKEN` anlegen (Token: discogs.com/settings/developers). Lauf übersprungen.\n")
        print(msg)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(msg)
        return
    db = json.load(open(DATA, encoding="utf-8"))
    added = collect_new(db)
    json.dump(db, open(DATA, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    write_html(db)
    write_latest(db)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = [f"- {html.unescape(a['cat'])}: {html.unescape(a['artist'])} – {html.unescape(a['title'])} ({a['year']})" for a in added]
    report = "### Neue Releases\n" + ("\n".join(lines) if lines else "Keine neuen Releases gefunden.") + "\n"
    print(report)
    if summary:
        open(summary, "a").write(report)


if __name__ == "__main__":
    main()
