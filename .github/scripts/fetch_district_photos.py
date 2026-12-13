#!/usr/bin/env python3
"""Fetch one freely licensed Wikimedia Commons photo for each Sri Lankan district."""
import json, os, re, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DISTRICTS = [
    "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
    "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
    "Mullaitivu", "Vavuniya", "Batticaloa", "Ampara", "Trincomalee",
    "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
    "Monaragala", "Ratnapura", "Kegalle"
]
API = "https://commons.wikimedia.org/w/api.php"
OUT = "assets/districts"
os.makedirs(OUT, exist_ok=True)

def get_json(params):
    url = API + "?" + urlencode(params)
    req = Request(url, headers={"User-Agent": "LankaTripDistrictPhotos/1.0 (GitHub Pages site)"})
    with urlopen(req, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))

def candidates(category):
    data = get_json({
        "action": "query", "format": "json", "generator": "categorymembers",
        "gcmtitle": "Category:" + category, "gcmtype": "file", "gcmlimit": "50",
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": "960"
    })
    pages = list(data.get("query", {}).get("pages", {}).values())
    valid = []
    for page in pages:
        title = page.get("title", "")
        ext = os.path.splitext(title.lower())[1]
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        info = (page.get("imageinfo") or [{}])[0]
        thumb = info.get("thumburl") or info.get("url")
        if not thumb:
            continue
        name = title.lower()
        if any(word in name for word in ("map", "logo", "flag", "coat of arms", "locator", "diagram")):
            continue
        meta = info.get("extmetadata", {})
        valid.append((title, thumb, meta, info.get("descriptionurl", "")))
    return valid

credits = ["LankaTrip district photo credits", "Photos are sourced from Wikimedia Commons. Please retain these credits and license links."]
failed = []
for district in DISTRICTS:
    choices = candidates(district + " District")
    if not choices:
        choices = candidates(district)
    if not choices:
        failed.append(district)
        continue
    title, image_url, meta, page_url = choices[0]
    req = Request(image_url, headers={"User-Agent": "LankaTripDistrictPhotos/1.0"})
    with urlopen(req, timeout=60) as response:
        content = response.read()
    if len(content) < 3000:
        failed.append(district)
        continue
    slug = re.sub(r"[^a-z0-9]+", "-", district.lower()).strip("-")
    ext = os.path.splitext(title.lower())[1]
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    with open(os.path.join(OUT, slug + ext), "wb") as f:
        f.write(content)
    def plain(key):
        return re.sub(r"<[^>]+>", "", (meta.get(key, {}) or {}).get("value", "")).strip()
    author = plain("Artist") or "Unknown"
    license_name = plain("LicenseShortName") or "See source page"
    license_url = plain("LicenseUrl")
    credits.append(f"{district}: {title} | Author: {author} | License: {license_name} {license_url} | Source: {page_url}")
    print(f"Downloaded {district}: {title} ({len(content)} bytes)")
    time.sleep(0.15)

with open(os.path.join(OUT, "ATTRIBUTION.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(credits) + "\n")
if failed:
    print("No suitable Commons image found for: " + ", ".join(failed), file=sys.stderr)
    sys.exit(1)
print(f"Successfully downloaded {len(DISTRICTS)} district images.")
