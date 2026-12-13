#!/usr/bin/env python3
"""Fetch one freely licensed Wikimedia Commons photo for each Sri Lankan district."""
import json, os, re, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

DISTRICTS = [
    "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
    "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
    "Mullaitivu", "Vavuniya", "Batticaloa", "Ampara", "Trincomalee",
    "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
    "Monaragala", "Ratnapura", "Kegalle"
]
PREFERRED_FILES = {
    "Mullaitivu": "File:Chalai beach Mullaitivu.jpg",
    "Mannar": "File:Mannar Island Sri Lanka.jpg",
    "Kurunegala": "File:Ethagala Kurunegala.jpg",
    "Trincomalee": "File:Nilaveli Beach Sri Lanka.jpg",
    "Colombo": "File:A view of Colombo's skyline from the Lotus Tower.jpg",
    "Jaffna": "File:Jaffna Fort Srilanka.jpg",
    "Batticaloa": "File:Batticaloa view.jpg",
    "Puttalam": "File:SL Puttalam asv2020-01 img4 Lagoon.jpg",
    "Badulla": "File:Dunhinda Falls.jpg",
    "Monaragala": "File:Hada river, Galabedda, Monaragala.jpg",
}
API = "https://commons.wikimedia.org/w/api.php"
OUT = "assets/districts"
os.makedirs(OUT, exist_ok=True)

def get_json(params):
    params = dict(params)
    params["maxlag"] = "5"
    url = API + "?" + urlencode(params)
    for attempt in range(8):
        req = Request(url, headers={"User-Agent": "LankaTripDistrictPhotos/1.0 (educational travel website; contact via GitHub repository)"})
        try:
            with urlopen(req, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise
            retry_after = exc.headers.get("Retry-After")
            wait = int(retry_after) if retry_after and retry_after.isdigit() else min(20 * (attempt + 1), 120)
            print(f"Wikimedia rate limit/server response {exc.code}; waiting {wait}s before retry.", flush=True)
            time.sleep(wait)
        except URLError:
            if attempt == 7:
                raise
            wait = min(15 * (attempt + 1), 90)
            print(f"Network issue; waiting {wait}s before retry.", flush=True)
            time.sleep(wait)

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
        if ext not in (".jpg", ".jpeg"):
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
    time.sleep(8)  # Respect Wikimedia Commons API request limits.
    return valid

def preferred_candidate(title):
    data = get_json({
        "action": "query", "format": "json", "titles": title,
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": "960"
    })
    pages = list(data.get("query", {}).get("pages", {}).values())
    if not pages or "missing" in pages[0]:
        raise RuntimeError("Preferred Commons file not found: " + title)
    info = (pages[0].get("imageinfo") or [{}])[0]
    url = info.get("thumburl") or info.get("url")
    if not url:
        raise RuntimeError("Preferred Commons file has no image URL: " + title)
    return title, url, info.get("extmetadata", {}), info.get("descriptionurl", "")

credits = ["LankaTrip district photo credits", "Photos are sourced from Wikimedia Commons. Please retain these credits and license links."]
failed = []
for district in DISTRICTS:
    if district in PREFERRED_FILES:
        title, image_url, meta, page_url = preferred_candidate(PREFERRED_FILES[district])
    else:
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
    ext = ".jpg"
    with open(os.path.join(OUT, slug + ext), "wb") as f:
        f.write(content)
    def plain(key):
        value = re.sub(r"<[^>]+>", "", (meta.get(key, {}) or {}).get("value", ""))
        return re.sub(r"\s+", " ", value).strip()
    author = plain("Artist") or "Wikimedia Commons contributor"
    # Never copy email addresses, phone numbers or obvious postal/contact details
    # from Commons metadata into the public repository attribution file.
    if (re.search(r"@", author) or
        re.search(r"(?:\+?\d[\d\s().-]{7,}\d)", author) or
        re.search(r"\b(address|street|road|avenue|postcode|postal|telephone|phone|email)\b", author, re.I) or
        len(author) > 120):
        author = "Wikimedia Commons contributor"
    license_name = plain("LicenseShortName") or "See source page"
    license_url = plain("LicenseUrl")
    credits.append(f"{district}: {title} | Author: {author} | License: {license_name} {license_url} | Source: {page_url}")
    print(f"Downloaded {district}: {title} ({len(content)} bytes)", flush=True)
    time.sleep(2)

with open(os.path.join(OUT, "ATTRIBUTION.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(credits) + "\n")
if failed:
    print("No suitable Commons image found for: " + ", ".join(failed), file=sys.stderr)
    sys.exit(1)
print(f"Successfully downloaded {len(DISTRICTS)} district images.")
