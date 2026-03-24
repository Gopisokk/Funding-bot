import feedparser
import requests
from bs4 import BeautifulSoup
from config import RSS_FEEDS, FUNDING_KEYWORDS, MAX_ARTICLE_LENGTH

def is_funding_article(title):
    title_lower = title.lower()
    return any(keyword in title_lower for keyword in FUNDING_KEYWORDS)

def get_article_text(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        for element in soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
            
        text = soup.get_text(separator=" ", strip=True)
        return text[:MAX_ARTICLE_LENGTH]
    except Exception as e:
        print(f"Error fetching article {url}: {e}")
        return None

def fetch_all_feeds():
    results = []
    for feed in RSS_FEEDS:
        print(f"Fetching feed: {feed['url']}")
        parsed = feedparser.parse(feed['url'])
        
        for entry in parsed.entries:
            if not hasattr(entry, 'title') or not hasattr(entry, 'link'):
                continue
                
            if is_funding_article(entry.title):
                print(f"Found funding article: {entry.title}")
                text = get_article_text(entry.link)
                if text:
                    results.append({
                        "title": entry.title,
                        "url": entry.link,
                        "country": feed['country'],
                        "text": text
                    })
    return results