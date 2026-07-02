import time
from google_play_scraper import search, app as gp_app

def scrape_play_store(keyword: str, limit: int = 20) -> list[dict]:
    results = []
    try:
        apps = search(keyword, n_hits=limit, lang="en", country="us")
    except Exception as e:
        print(f"[PlayStore] Search failed: {e}")
        return results

    for item in apps:
        try:
            # Fetch detailed info to get developer email/website
            detail = gp_app(item["appId"], lang="en", country="us")
            email = detail.get("developerEmail") or ""
            website = detail.get("developerWebsite") or ""
            results.append({
                "app_name": detail.get("title", ""),
                "developer_name": detail.get("developer", ""),
                "email": email,
                "website": website,
                "platform": "Google Play",
                "app_id": detail.get("appId", ""),
                "genre": detail.get("genre", ""),
                "rating": detail.get("score") or 0,
                "reviews": detail.get("reviews") or 0,
            })
            time.sleep(0.3)  # be polite to the API
        except Exception as e:
            print(f"[PlayStore] Detail fetch failed for {item.get('appId')}: {e}")
            continue

    return results
