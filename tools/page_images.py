"""Write olp/data/page_images.json: for each page of the pinned transcription that the Uncovering Cicada wiki has an
image of, the wiki's file name and image URL. Only links are stored; the images stay on the wiki and the site's
reader loads them from there. Run: python3 -I tools/page_images.py

Mapping (checked by rune counts per section and by eye): the community numbers the unsolved block's images 0.jpg to
57.jpg. Their page 50 has no runes (a grid of numbers), so this site's pages 15-64 are their 0-49, pages 65-69 are their
51-55, and pages 70-71 (An End, Parable) are their 56-57. The wiki has no consistent set for the first 15 pages."""
import json, os, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://uncovering-cicada.fandom.com/api.php"
WIKI = "https://uncovering-cicada.fandom.com/wiki/"

def theirs(page):
    if 15 <= page <= 64: return page - 15
    if 65 <= page <= 71: return page - 14
    return None

def main():
    pages = {p: theirs(p) for p in range(72) if theirs(p) is not None}
    urls = {}
    names = sorted({f"File:{n}.jpg" for n in pages.values()})
    for i in range(0, len(names), 50):
        q = urllib.parse.urlencode({"action": "query", "prop": "imageinfo", "iiprop": "url", "format": "json", "titles": "|".join(names[i:i + 50])})
        req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "open-liber-primus page-image index (stdlib urllib)"})
        for p in json.load(urllib.request.urlopen(req, timeout=30))["query"]["pages"].values():
            if p.get("imageinfo"): urls[p["title"]] = p["imageinfo"][0]["url"]
    out = {}
    for page, n in sorted(pages.items()):
        name = f"File:{n}.jpg"
        if name in urls: out[str(page)] = {"theirs": n, "file": WIKI + urllib.parse.quote(name), "url": urls[name]}
    path = os.path.join(ROOT, "olp", "data", "page_images.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"source": "Uncovering Cicada wiki, page images of the Liber Primus (Liber Primus Unsolved Pages)",
                   "pages": out}, f, indent=1); f.write("\n")
    print(f"wrote {path}: {len(out)} pages")

if __name__ == "__main__":
    main()
