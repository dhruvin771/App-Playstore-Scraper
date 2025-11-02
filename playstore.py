from gplay_scraper import GPlayScraper

scraper = GPlayScraper(http_client="curl_cffi")

app_id = "com.ludo.king"

scraper.app_print_all(app_id,  lang="en", country="in")

data = scraper.app_analyze(app_id, lang="en", country="us") #get data from here