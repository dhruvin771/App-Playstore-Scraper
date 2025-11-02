# App Store and Play Store Scraper

This is a Python scraper that gets detailed app information from both Apple App Store and Google Play Store. Use it to extract app details like ratings, reviews, descriptions, pricing, and more.

## What It Does

The scraper can extract comprehensive information from both major mobile app stores:

- App name, description, and developer information
- Ratings, reviews, and rating distribution
- Version history and release notes
- Screenshots and app icons
- Pricing and in-app purchase details
- Technical specifications and requirements
- Privacy policy and support links

## Requirements

- Python 3.7 or higher

## Installation

Install all required packages using pip:

```bash
pip install -r requirements.txt
```

## How to Use

### Apple App Store Scraper

Run the script to extract all details from an App Store app:

```bash
python appstore.py
```

The script extracts data from the URL specified in the code and saves everything to `appstore_full_details.json`.

To scrape a different app, change the URL in `appstore.py` at line 367:

```python
url = "https://apps.apple.com/in/app/your-app-name/id123456789"
```

The output JSON file contains complete app metadata including core identifiers, basic info, categories, pricing, version history, ratings, reviews, screenshots, and technical details.

### Google Play Store Scraper

Run the script to get and analyze Play Store app details:

```bash
python playstore.py
```

The script prints all app information to the console and stores analyzed data in the `data` variable for further use.

To scrape a different app, change the app ID in `playstore.py` at line 5:

```python
app_id = "com.your.app.name"
```

You can also modify the language and country parameters on lines 7 and 9:

```python
scraper.app_print_all(app_id, lang="en", country="in")
data = scraper.app_analyze(app_id, lang="en", country="us")
```

## Output Files

**App Store Scraper:**
- Creates `appstore_full_details.json` with complete app metadata in structured JSON format

**Play Store Scraper:**
- Prints formatted app details to console
- Returns analyzed data that you can use programmatically

## What Each Scraper Extracts

**App Store Scraper (`appstore.py`):**
- Uses official metadata extraction APIs
- Parses HTML page to get reviews and version history
- Extracts all screenshots (iPhone and iPad)
- Gets in-app purchase listings
- Retrieves privacy policy details
- Gets developer information and related apps

**Play Store Scraper (`playstore.py`):**
- Uses gplay-scraper library
- Gets app details, ratings, and descriptions
- Analyzes app metadata
- Supports multiple languages and countries

## Troubleshooting

**Import errors:**
Make sure all packages are installed correctly:

```bash
pip install -r requirements.txt
```

**Windows encoding issues:**
The App Store scraper handles Unicode characters automatically on Windows.

**No reviews found:**
Some reviews are loaded dynamically with JavaScript. The scraper extracts what's available in the HTML. For complete reviews, browser automation may be required.

**Rate limiting:**
When scraping multiple apps, be mindful of rate limits. Add delays between requests if needed.

## Important Notes

- Internet connection is required
- Some dynamically loaded content may not be captured
- Respect app store terms of service when scraping
- The scrapers work best with publicly available app pages
