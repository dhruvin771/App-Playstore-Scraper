from appstore_metadata_extractor import CombinedExtractor, WBSConfig
import json
import asyncio
import re
from bs4 import BeautifulSoup
import aiohttp

async def extract_version_history_from_html(html: str, app_id: str):
    soup = BeautifulSoup(html, "lxml")
    version_history = []
    json_ld_elem = soup.find("script", type="application/ld+json")
    if json_ld_elem and json_ld_elem.string:
        try:
            json_ld_data = json.loads(json_ld_elem.string)
            if isinstance(json_ld_data, dict):
                if 'softwareVersion' in json_ld_data:
                    version = str(json_ld_data['softwareVersion'])
                    date_published = json_ld_data.get('datePublished', '')
                    version_history.append({
                        "version": version,
                        "release_notes": None,
                        "release_date": date_published
                    })
        except Exception:
            pass
    whats_new_sections = soup.select("section.section--whats-new, div[class*='whats-new'], div[class*='version-history']")
    for section in whats_new_sections:
        try:
            version_text = section.find(string=re.compile(r"Version\s+([\d.]+)", re.IGNORECASE))
            if version_text:
                version_match = re.search(r"Version\s+([\d.]+)", version_text, re.IGNORECASE)
                if version_match:
                    version = version_match.group(1)
                    release_notes = None
                    desc_elem = section.select_one("div.section__description, p, div[class*='description'], div[class*='notes']")
                    if desc_elem:
                        release_notes = desc_elem.get_text(strip=True)
                    date_elem = section.select_one("time, span[class*='date'], p[class*='date']")
                    release_date = None
                    if date_elem:
                        release_date = date_elem.get('datetime') or date_elem.get_text(strip=True)
                    version_history.append({
                        "version": version,
                        "release_notes": release_notes,
                        "release_date": release_date
                    })
        except Exception:
            continue
    version_list = soup.select("div[class*='version-history'], ul[class*='version'], ol[class*='version'], details[class*='version']")
    for version_list_elem in version_list:
        version_items = version_list_elem.select("li, div[class*='item'], div[class*='entry']")
        for item in version_items:
            try:
                version_match = re.search(r"Version\s+([\d.]+)", item.get_text(), re.IGNORECASE)
                if version_match:
                    version = version_match.group(1)
                    release_notes = item.get_text(strip=True)
                    date_match = re.search(r"(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})", release_notes)
                    release_date = date_match.group(1) if date_match else None
                    release_notes = re.sub(r"Version\s+[\d.]+", "", release_notes, flags=re.IGNORECASE).strip()
                    if date_match:
                        release_notes = re.sub(date_match.group(1), "", release_notes).strip()
                    version_history.append({
                        "version": version,
                        "release_notes": release_notes if release_notes else None,
                        "release_date": release_date
                    })
            except Exception:
                continue
    script_tags = soup.find_all("script")
    for script in script_tags:
        try:
            script_content = script.string if script.string else ""
            if not script_content:
                continue
            try:
                data = json.loads(script_content)
                if isinstance(data, dict):
                    for key in ['versionHistory', 'versions', 'whatsNew', 'releaseNotes', 'version']:
                        if key in data:
                            if isinstance(data[key], list):
                                for v in data[key]:
                                    if isinstance(v, dict) and 'version' in v:
                                        version_history.append({
                                            "version": str(v.get('version', '')),
                                            "release_notes": str(v.get('notes', v.get('description', v.get('releaseNotes', '')))),
                                            "release_date": str(v.get('date', v.get('releaseDate', '')))
                                        })
            except json.JSONDecodeError:
                version_matches = re.findall(r'["\']version["\']:\s*["\']([\d.]+)["\']', script_content, re.IGNORECASE)
                for version in version_matches:
                    version_history.append({
                        "version": version,
                        "release_notes": None,
                        "release_date": None
                    })
        except Exception:
            continue
    version_pattern = re.compile(r"Version\s+([\d.]+)", re.IGNORECASE)
    all_version_matches = version_pattern.findall(html)
    for version in set(all_version_matches):
        if not any(v.get('version') == version for v in version_history):
            version_history.append({
                "version": version,
                "release_notes": None,
                "release_date": None
            })
    seen_versions = set()
    unique_history = []
    for v in version_history:
        if v['version'] and v['version'] not in seen_versions:
            seen_versions.add(v['version'])
            unique_history.append(v)
    return unique_history

async def extract_reviews_from_html(html: str):
    soup = BeautifulSoup(html, "lxml")
    reviews = []
    review_selectors = [
        {"container": "div[class*='review']", "title": "h3, h4", "author": "span[class*='author'], a[class*='author']", "rating": "figure[class*='rating']", "text": "p, div[class*='text']"},
        {"container": "div[data-testid*='review']", "title": "h3", "author": "span", "rating": "figure", "text": "p"},
        {"container": ".we-customer-review", "title": "h3", "author": ".we-customer-review__user", "rating": "figure", "text": ".we-customer-review__text"},
    ]
    for selector_set in review_selectors:
        review_containers = soup.select(selector_set["container"])
        if review_containers:
            for container in review_containers[:10]:
                try:
                    author_elem = container.select_one(selector_set["author"])
                    author = author_elem.get_text(strip=True) if author_elem else "Unknown"
                    rating_elem = container.select_one(selector_set["rating"])
                    rating = None
                    if rating_elem:
                        stars = rating_elem.select("svg[class*='star'], .star, [aria-label*='star']")
                        if stars:
                            rating = len([s for s in stars if 'filled' in str(s.get('class', [])) or 'full' in str(s.get('class', []))])
                        aria_label = rating_elem.get('aria-label', '')
                        rating_match = re.search(r'(\d+)\s*star', aria_label)
                        if rating_match:
                            rating = int(rating_match.group(1))
                    title_elem = container.select_one(selector_set["title"])
                    title = title_elem.get_text(strip=True) if title_elem else None
                    text_elem = container.select_one(selector_set["text"])
                    content = text_elem.get_text(strip=True) if text_elem else ""
                    date_elem = container.select_one("time, span[class*='date']")
                    date_str = None
                    if date_elem:
                        date_str = date_elem.get('datetime') or date_elem.get_text(strip=True)
                    if author != "Unknown" and content:
                        reviews.append({
                            "author": author,
                            "rating": rating or 5,
                            "title": title,
                            "content": content,
                            "date": date_str
                        })
                except Exception:
                    continue
            if reviews:
                break
    rating_dist = None
    rating_bars = soup.select("div[class*='rating-bar'], .we-histogram__bar")
    if rating_bars:
        dist = {"five_stars": 0, "four_stars": 0, "three_stars": 0, "two_stars": 0, "one_star": 0}
        for i, bar in enumerate(rating_bars[:5]):
            count_text = bar.get_text(strip=True)
            count = re.search(r'(\d+)', count_text)
            if count:
                stars = 5 - i
                if stars == 5:
                    dist["five_stars"] = int(count.group(1))
                elif stars == 4:
                    dist["four_stars"] = int(count.group(1))
                elif stars == 3:
                    dist["three_stars"] = int(count.group(1))
                elif stars == 2:
                    dist["two_stars"] = int(count.group(1))
                elif stars == 1:
                    dist["one_star"] = int(count.group(1))
        rating_dist = dist
    return reviews, rating_dist

async def fetch_page_html(url: str):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers, timeout=30) as response:
            return await response.text()

async def extract_all_appstore_details(url):
    config = WBSConfig()
    extractor = CombinedExtractor(config)
    result = await extractor.extract(url)
    if not result.success:
        print(f"Extraction failed: {result.errors}")
        return None
    metadata = result.metadata
    app_id = metadata.app_id
    print("📝 Attempting to extract reviews and version history from page HTML...")
    reviews_list = []
    rating_dist_from_html = None
    version_history_from_html = []
    try:
        html = await fetch_page_html(url)
        reviews_list, rating_dist_from_html = await extract_reviews_from_html(html)
        if reviews_list:
            print(f"✅ Found {len(reviews_list)} reviews in HTML")
        else:
            print("⚠️  No reviews found in HTML (may be loaded dynamically via JavaScript)")
        version_history_from_html = await extract_version_history_from_html(html, app_id)
        if version_history_from_html:
            print(f"✅ Found {len(version_history_from_html)} versions in history")
        else:
            print("⚠️  No version history found in HTML")
    except Exception as e:
        print(f"⚠️  Could not extract reviews/version history: {e}")
        reviews_list = []
        rating_dist_from_html = None
        version_history_from_html = []
    all_details = {}
    all_details["core_identifiers"] = {
        "app_id": metadata.app_id,
        "bundle_id": getattr(metadata, 'bundle_id', None),
        "url": str(metadata.url) if hasattr(metadata, 'url') else None,
    }
    all_details["basic_info"] = {
        "name": getattr(metadata, 'name', None) or getattr(metadata, 'title', None),
        "subtitle": getattr(metadata, 'subtitle', None),
        "developer_name": getattr(metadata, 'developer_name', None) or getattr(metadata, 'developer', None),
        "developer_id": getattr(metadata, 'developer_id', None),
        "developer_url": str(getattr(metadata, 'developer_url', None)) if getattr(metadata, 'developer_url', None) else None,
    }
    all_details["categories"] = {
        "primary_category": getattr(metadata, 'primary_category', None) or getattr(metadata, 'category', None),
        "primary_category_id": getattr(metadata, 'primary_category_id', None) or getattr(metadata, 'category_id', None),
        "all_categories": getattr(metadata, 'categories', []),
        "category_ids": getattr(metadata, 'category_ids', []),
    }
    iap_list = getattr(metadata, 'in_app_purchase_list', [])
    iap_list_serialized = []
    for iap in iap_list:
        if hasattr(iap, 'model_dump'):
            iap_list_serialized.append(iap.model_dump())
        elif isinstance(iap, dict):
            iap_list_serialized.append(iap)
        else:
            iap_list_serialized.append(str(iap))
    all_details["pricing"] = {
        "price": getattr(metadata, 'price', None),
        "formatted_price": getattr(metadata, 'formatted_price', None),
        "currency": getattr(metadata, 'currency', None),
        "has_in_app_purchases": getattr(metadata, 'in_app_purchases', False),
        "in_app_purchases": iap_list_serialized,
    }
    version_history = getattr(metadata, 'version_history', [])
    if version_history_from_html:
        version_history_to_use = version_history_from_html
    elif version_history:
        version_history_to_use = [
            v.model_dump() if hasattr(v, 'model_dump') else (v if isinstance(v, dict) else str(v))
            for v in version_history
        ]
    else:
        version_history_to_use = []
    version_history_serialized = version_history_to_use
    all_details["version_info"] = {
        "current_version": getattr(metadata, 'current_version', None) or getattr(metadata, 'version', None),
        "version_date": getattr(metadata, 'current_version_release_date', None) or getattr(metadata, 'version_date', None),
        "release_notes": getattr(metadata, 'release_notes', None) or getattr(metadata, 'whats_new', None),
        "version_history": version_history_serialized,
        "version_history_count": len(version_history_serialized),
        "initial_release_date": getattr(metadata, 'initial_release_date', None),
        "last_updated": getattr(metadata, 'last_updated', None),
    }
    all_details["content"] = {
        "description": getattr(metadata, 'description', None),
        "content_rating": getattr(metadata, 'content_rating', None) or getattr(metadata, 'age_rating', None),
        "content_advisories": getattr(metadata, 'content_advisories', []),
    }
    all_details["languages"] = {
        "language_codes": getattr(metadata, 'language_codes', []),
        "languages": getattr(metadata, 'languages', []),
    }
    rating_dist = getattr(metadata, 'rating_distribution', None)
    rating_dist_serialized = rating_dist.model_dump() if rating_dist and hasattr(rating_dist, 'model_dump') else rating_dist
    metadata_reviews = getattr(metadata, 'reviews', [])
    if not reviews_list and metadata_reviews:
        reviews_list = metadata_reviews
    if rating_dist_from_html and not rating_dist_serialized:
        rating_dist_serialized = rating_dist_from_html
    elif rating_dist_from_html and rating_dist_serialized:
        rating_dist_serialized = rating_dist_serialized if isinstance(rating_dist_serialized, dict) else rating_dist_serialized.model_dump()
        rating_dist_serialized = {**rating_dist_serialized, **rating_dist_from_html}
    reviews_serialized = reviews_list if isinstance(reviews_list, list) and reviews_list else [
        review.model_dump() if hasattr(review, 'model_dump') else (review if isinstance(review, dict) else str(review))
        for review in metadata_reviews
    ]
    all_details["ratings"] = {
        "average_rating": getattr(metadata, 'average_rating', None) or getattr(metadata, 'rating', None),
        "rating_count": getattr(metadata, 'rating_count', None),
        "average_rating_current_version": getattr(metadata, 'average_rating_current_version', None),
        "rating_count_current_version": getattr(metadata, 'rating_count_current_version', None),
        "rating_distribution": rating_dist_serialized,
        "reviews": reviews_serialized,
        "reviews_count": len(reviews_serialized),
        "note": "Reviews may be limited due to dynamic JavaScript loading. Full reviews require browser automation." if len(reviews_serialized) == 0 else None,
    }
    all_details["media"] = {
        "icon_url": str(getattr(metadata, 'icon_url', None)) if getattr(metadata, 'icon_url', None) else None,
        "icon_urls": {k: str(v) for k, v in getattr(metadata, 'icon_urls', {}).items()} if hasattr(metadata, 'icon_urls') else {},
        "screenshots": [str(url) for url in getattr(metadata, 'screenshots', [])],
        "ipad_screenshots": [str(url) for url in getattr(metadata, 'ipad_screenshots', [])],
    }
    all_details["support_links"] = {
        "app_support_url": str(getattr(metadata, 'app_support_url', None)) if getattr(metadata, 'app_support_url', None) else None,
        "privacy_policy_url": str(getattr(metadata, 'privacy_policy_url', None)) if getattr(metadata, 'privacy_policy_url', None) else None,
        "developer_website_url": str(getattr(metadata, 'developer_website_url', None)) if getattr(metadata, 'developer_website_url', None) else None,
        "support_url": str(getattr(metadata, 'support_url', None)) if getattr(metadata, 'support_url', None) else None,
        "marketing_url": str(getattr(metadata, 'marketing_url', None)) if getattr(metadata, 'marketing_url', None) else None,
    }
    all_details["technical"] = {
        "file_size_bytes": getattr(metadata, 'file_size_bytes', None),
        "file_size_formatted": getattr(metadata, 'file_size_formatted', None) or getattr(metadata, 'size', None),
        "minimum_os_version": getattr(metadata, 'minimum_os_version', None),
        "supported_devices": getattr(metadata, 'supported_devices', []),
    }
    all_details["features"] = {
        "features_list": getattr(metadata, 'features', []),
        "is_game_center_enabled": getattr(metadata, 'is_game_center_enabled', False),
        "is_vpp_device_based_licensing_enabled": getattr(metadata, 'is_vpp_device_based_licensing_enabled', False),
    }
    privacy = getattr(metadata, 'privacy', None)
    if privacy:
        all_details["privacy"] = {
            "data_used_to_track": [item.model_dump() if hasattr(item, 'model_dump') else item for item in privacy.data_used_to_track] if hasattr(privacy, 'data_used_to_track') else [],
            "data_linked_to_you": [item.model_dump() if hasattr(item, 'model_dump') else item for item in privacy.data_linked_to_you] if hasattr(privacy, 'data_linked_to_you') else [],
            "data_not_linked_to_you": [item.model_dump() if hasattr(item, 'model_dump') else item for item in privacy.data_not_linked_to_you] if hasattr(privacy, 'data_not_linked_to_you') else [],
            "privacy_details_url": str(privacy.privacy_details_url) if hasattr(privacy, 'privacy_details_url') and privacy.privacy_details_url else None,
        }
    else:
        all_details["privacy"] = None
    developer_apps = getattr(metadata, 'developer_apps', [])
    similar_apps = getattr(metadata, 'similar_apps', [])
    all_details["related_content"] = {
        "developer_apps": [
            app.model_dump() if hasattr(app, 'model_dump') else (app if isinstance(app, dict) else str(app))
            for app in developer_apps
        ],
        "similar_apps": [
            app.model_dump() if hasattr(app, 'model_dump') else (app if isinstance(app, dict) else str(app))
            for app in similar_apps
        ],
        "rankings": getattr(metadata, 'rankings', {}),
    }
    all_details["metadata"] = {
        "data_source": getattr(metadata, 'data_source', None),
        "extracted_at": getattr(metadata, 'extracted_at', None) or getattr(metadata, 'scraped_at', None),
        "extraction_method": getattr(result, 'extraction_method', None),
        "extraction_duration_seconds": getattr(result, 'extraction_duration_seconds', 0),
    }
    return all_details

async def main():
    url = "https://apps.apple.com/in/app/ludo-king/id993090598"
    print(f"Extracting all App Store details from: {url}\n")
    print("=" * 80)
    all_details = await extract_all_appstore_details(url)
    if all_details:
        print(json.dumps(all_details, indent=2, default=str))
        with open("appstore_full_details.json", "w", encoding="utf-8") as f:
            json.dump(all_details, f, indent=2, default=str)
        print("\n" + "=" * 80)
        print("✅ Extraction complete! Full details saved to 'appstore_full_details.json'")
        print(f"📊 Data source: {all_details['metadata']['data_source']}")
        print(f"⏱️  Extraction time: {all_details['metadata']['extraction_duration_seconds']:.2f}s")
    else:
        print("❌ Failed to extract app details")

if __name__ == "__main__":
    asyncio.run(main())
