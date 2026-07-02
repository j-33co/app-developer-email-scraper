import time
import re
import requests
from app_store_scraper import AppStore

def _find_email_from_url(url: str) -> str:
    """Try to scrape a contact email from a developer's website."""
    if not url:
        return ""
    try:
        r = requests.get(url, timeout=5, headers={"User-Agent": "Mozilla/5.0"})
        emails = re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", r.text)
        # Filter out common noise
        blacklist = {"example.com", "sentry.io", "w3.org", "schema.org"}
        for e in emails:
            domain = e.split("@")[-1].lower()
            if domain not in blacklist and not domain.startswith("2x."):
                return e
    except Exception:
        pass
    return ""

def scrape_app_store(keyword: str, limit: int = 20) -> list[dict]:
    results = []
    try:
        store = AppStore(country="us", app_name=keyword)
        # app-store-scraper searches by app name; we search by keyword
        import requests as req
        url = (
            f"https://itunes.apple.com/search?term={requests.utils.quote(keyword)}"
            f"&entity=software&limit={limit}&country=us"
        )
        resp = req.get(url, timeout=10)
        items = resp.json().get("results", [])
    except Exception as e:
        print(f"[AppStore] Search failed: {e}")
        return results

    for item in items:
        try:
            seller_url = item.get("sellerUrl") or item.get("supportUrl") or ""
            email = _find_email_from_url(seller_url)
            results.append({
                "app_name": item.get("trackName", ""),
                "developer_name": item.get("sellerName") or item.get("artistName", ""),
                "email": email,
                "website": seller_url,
                "platform": "App Store",
                "app_id": str(item.get("trackId", "")),
                "genre": item.get("primaryGenreName", ""),
                "rating": item.get("averageUserRating") or 0,
                "reviews": item.get("userRatingCount") or 0,
            })
            if seller_url:
                time.sleep(0.5)
        except Exception as e:
            print(f"[AppStore] Item failed: {e}")
            continue

    return results
