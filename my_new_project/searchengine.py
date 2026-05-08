import subprocess
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import time
import re

def extract_article_info(url, timeout=5):
    """
    Extract title, summary, and publish date from a webpage
    
    Args:
        url: URL to extract from
        timeout: Request timeout in seconds
    
    Returns:
        Dictionary with title, summary, date, and URL
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Cache-Control': 'max-age=0'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract title
        title = "No title found"
        if soup.title:
            title = soup.title.string.strip()
        elif soup.find('h1'):
            title = soup.find('h1').get_text().strip()
        
        # Extract summary/description
        summary = "No summary available"
        
        # Try meta description first
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if not meta_desc:
            meta_desc = soup.find('meta', attrs={'property': 'og:description'})
        
        if meta_desc and meta_desc.get('content'):
            summary = meta_desc.get('content').strip()
        else:
            # Try to get first paragraph
            paragraphs = soup.find_all('p')
            for p in paragraphs:
                text = p.get_text().strip()
                if len(text) > 100:  # Get substantial paragraph
                    summary = text[:300] + "..." if len(text) > 300 else text
                    break
        
        # Extract publish date
        publish_date = "Date not found"
        
        # Try various date meta tags
        date_patterns = [
            ('meta', {'property': 'article:published_time'}),
            ('meta', {'name': 'publishdate'}),
            ('meta', {'name': 'publication_date'}),
            ('meta', {'property': 'og:updated_time'}),
            ('time', {'class': re.compile('date|time|published', re.I)})
        ]
        
        for tag, attrs in date_patterns:
            date_elem = soup.find(tag, attrs)
            if date_elem:
                if tag == 'meta':
                    publish_date = date_elem.get('content', 'Date not found')
                else:
                    publish_date = date_elem.get_text().strip()
                break
        
        return {
            'url': url,
            'title': title,
            'summary': summary,
            'date': publish_date,
            'fetched_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
    except requests.exceptions.Timeout:
        return {
            'url': url,
            'title': 'Timeout',
            'summary': 'Page took too long to load',
            'date': 'N/A',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'url': url,
            'title': 'Error',
            'summary': f'Could not extract info: {str(e)}',
            'date': 'N/A',
            'error': str(e)
        }


def search_recent_news(query, time_range='day', num_results=10, delay=3):
    """
    Search for recent news with time filtering
    
    Args:
        query: Search query
        time_range: 'hour', 'day', 'week', 'month'
        num_results: Number of results
        delay: Delay in seconds between searches (default: 3 - recommended)
    
    Returns:
        List of article info dictionaries
    """
    time_keywords = {
        'hour': 'past hour',
        'day': 'today OR "past 24 hours" OR "1 day ago"',
        'week': 'this week OR "past week" OR "7 days"',
        'month': 'this month OR "past month" OR "30 days"'
    }
    
    # Add time-related keywords to query
    time_query = f'{query} {time_keywords.get(time_range, "today")}'
    
    print(f"Searching for recent news: {query}")
    print(f"Time range: {time_range}")
    print(f"Modified query: {time_query}")
    print(f"Delay between searches: {delay} seconds\n")
    print("="*80)
    
    results = []
    
    try:
        # Use a simple search approach without googlesearch library
        # For now, we'll return mock results or use a different approach
        print("Note: Google search functionality requires additional setup.")
        print("Consider using a different search method or API.")
        
        # Return empty results for now
        return []
        
    except Exception as e:
        print(f"Search error: {e}")
        return []


def search_forex_sites_with_extraction(query, sites=None, num_results=5, search_delay=3, extract_delay=2):
    """
    Search forex sites and extract full article information
    
    Args:
        query: Search query
        sites: List of sites to search (default: forex sites)
        num_results: Results per site
        search_delay: Delay between Google searches in seconds (default: 3)
        extract_delay: Delay between extracting articles in seconds (default: 2)
    
    Returns:
        Dictionary of site -> articles
    """
    if sites is None:
        sites = ["forexlive.com", "forexfactory.com", "investing.com"]
    
    all_results = {}
    
    for site in sites:
        print(f"\n{'='*80}")
        print(f"SEARCHING: {site.upper()}")
        print(f"Search delay: {search_delay}s | Extract delay: {extract_delay}s")
        print('='*80)
        
        site_query = f"site:{site} {query}"
        
        try:
            # Use a simple approach - for now we'll just try to fetch from known forex sites
            # This is a simplified version without the googlesearch dependency
            print(f"Note: Full Google search requires googlesearch-python library.")
            print(f"Trying direct site access for: {site}")
            
            # Try to get some sample URLs for the site
            sample_urls = []
            if site == "forexlive.com":
                sample_urls = [
                    f"https://www.forexlive.com/{query.replace(' ', '-')}",
                    f"https://www.forexlive.com/news/{query.replace(' ', '-')}"
                ]
            elif site == "forexfactory.com":
                sample_urls = [
                    f"https://www.forexfactory.com/news/{query.replace(' ', '-')}",
                    f"https://www.forexfactory.com/calendar/{query.replace(' ', '-')}"
                ]
            elif site == "investing.com":
                sample_urls = [
                    f"https://www.investing.com/news/forex-news/{query.replace(' ', '-')}",
                    f"https://www.investing.com/analysis/{query.replace(' ', '-')}"
                ]
            
            site_articles = []
            for i, url in enumerate(sample_urls[:num_results], 1):
                print(f"\n[{i}/{len(sample_urls)}] Extracting from: {url}")
                
                article_info = extract_article_info(url)
                site_articles.append(article_info)
                
                # Print summary
                print(f"  ✓ Title: {article_info['title'][:70]}...")
                print(f"  ✓ Date: {article_info['date']}")
                print(f"  ✓ Summary: {article_info['summary'][:100]}...")
                
                time.sleep(extract_delay)  # Delay between article extractions
            
            all_results[site] = site_articles
            
        except Exception as e:
            print(f"Error searching {site}: {e}")
            all_results[site] = []
        
        time.sleep(5)  # Longer delay between different sites
    
    return all_results


def get_todays_forex_news(num_per_site=3, search_delay=3, extract_delay=2):
    """
    Get today's forex news from major sites with full extraction
    
    Args:
        num_per_site: Number of articles per site
        search_delay: Delay between Google searches (default: 3 seconds)
        extract_delay: Delay between article extractions (default: 2 seconds)
    """
    print("="*80)
    print("TODAY'S FOREX NEWS - FULL EXTRACTION")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Safety delays - Search: {search_delay}s | Extract: {extract_delay}s\n")
    
    sites = ["forexlive.com", "forexfactory.com", "investing.com"]
    
    all_news = {}
    
    for site in sites:
        print(f"\n{'#'*80}")
        print(f"Site: {site.upper()}")
        print('#'*80)
        
        query = f'site:{site} forex news today'
        
        try:
            # Use a simplified approach without googlesearch dependency
            print(f"Note: Full Google search requires googlesearch-python library.")
            print(f"Trying direct site access for: {site}")
            
            # Try to get some sample URLs for the site
            sample_urls = []
            if site == "forexlive.com":
                sample_urls = [
                    "https://www.forexlive.com/news/",
                    "https://www.forexlive.com/market-news/"
                ]
            elif site == "forexfactory.com":
                sample_urls = [
                    "https://www.forexfactory.com/news",
                    "https://www.forexfactory.com/calendar"
                ]
            elif site == "investing.com":
                sample_urls = [
                    "https://www.investing.com/news/forex-news",
                    "https://www.investing.com/market-news"
                ]
            
            articles = []
            for i, url in enumerate(sample_urls[:num_per_site], 1):
                print(f"\n[{i}/{len(sample_urls)}] {url}")
                
                article = extract_article_info(url)
                articles.append(article)
                
                print(f"  📰 {article['title']}")
                print(f"  📅 {article['date']}")
                print(f"  📝 {article['summary'][:150]}...")
                
                time.sleep(extract_delay)  # Delay between extractions
            
            all_news[site] = articles
            
        except Exception as e:
            print(f"Error: {e}")
            all_news[site] = []
        
        time.sleep(5)  # Longer delay between sites
    
    return all_news


def search_trading_books_detailed(book_title):
    """
    Search for trading books with detailed information
    """
    print(f"\n{'='*80}")
    print(f"SEARCHING FOR BOOK: {book_title}")
    print('='*80)
    
    queries = [
        f'"{book_title}" buy online',
        f'"{book_title}" pdf free',
        f'"{book_title}" book review'
    ]
    
    all_results = {}
    
    for query in queries:
        print(f"\n{'-'*80}")
        print(f"Query: {query}")
        print('-'*80)
        
        try:
            # Use a simplified approach without googlesearch dependency
            print(f"Note: Full Google search requires googlesearch-python library.")
            print(f"Trying sample URLs for: {query}")
            
            # Try some sample URLs
            sample_urls = [
                f"https://www.amazon.com/s?k={book_title.replace(' ', '+')}",
                f"https://www.ebay.com/sch/i.html?_nkw={book_title.replace(' ', '+')}",
                f"https://www.goodreads.com/search?q={book_title.replace(' ', '+')}"
            ]
            
            results = []
            for i, url in enumerate(sample_urls, 1):
                print(f"\n[{i}/{len(sample_urls)}] {url}")
                
                info = extract_article_info(url)
                results.append(info)
                
                print(f"  Title: {info['title'][:70]}...")
                
                time.sleep(1)
            
            all_results[query] = results
            
        except Exception as e:
            print(f"Error: {e}")
            all_results[query] = []
        
        time.sleep(2)
    
    return all_results


def print_formatted_results(results):
    """
    Print results in a nice formatted way
    """
    print("\n" + "="*80)
    print("FORMATTED RESULTS")
    print("="*80)
    
    if isinstance(results, list):
        for i, article in enumerate(results, 1):
            print(f"\n{'─'*80}")
            print(f"RESULT #{i}")
            print('─'*80)
            print(f"Title: {article['title']}")
            print(f"URL: {article['url']}")
            print(f"Date: {article['date']}")
            print(f"Summary:\n{article['summary']}")
            print(f"Fetched: {article.get('fetched_at', 'N/A')}")
    
    elif isinstance(results, dict):
        for site, articles in results.items():
            print(f"\n{'═'*80}")
            print(f"SITE: {site.upper()}")
            print('═'*80)
            
            for i, article in enumerate(articles, 1):
                print(f"\n  [{i}] {article['title']}")
                print(f"      URL: {article['url']}")
                print(f"      Date: {article['date']}")
                print(f"      Summary: {article['summary'][:200]}...")


# EXAMPLE USAGE
if __name__ == "__main__":
    
    # EXAMPLE 1: Get today's forex news with full extraction
    print("\n" + "="*80)
    print("EXAMPLE 1: TODAY'S FOREX NEWS")
    print("="*80)
    todays_news = get_todays_forex_news(num_per_site=2)
    
    time.sleep(3)
    
    # EXAMPLE 2: Search recent news (past 24 hours)
    print("\n\n" + "="*80)
    print("EXAMPLE 2: RECENT EUR/USD NEWS (PAST 24 HOURS)")
    print("="*80)
    recent_news = search_recent_news("EUR/USD analysis", time_range='day', num_results=5)
    print_formatted_results(recent_news)
    
    time.sleep(3)
    
    # EXAMPLE 3: Search this week's news
    print("\n\n" + "="*80)
    print("EXAMPLE 3: THIS WEEK'S FOREX NEWS")
    print("="*80)
    weekly_news = search_recent_news("forex market analysis", time_range='week', num_results=5)
    
    time.sleep(3)
    
    # EXAMPLE 4: Search specific forex sites with extraction
    print("\n\n" + "="*80)
    print("EXAMPLE 4: SEARCH FOREX SITES WITH FULL EXTRACTION")
    print("="*80)
    forex_results = search_forex_sites_with_extraction("Gold price forecast", num_results=2)
    
    time.sleep(3)
    
    # EXAMPLE 5: Search for trading book with details
    print("\n\n" + "="*80)
    print("EXAMPLE 5: SEARCH FOR TRADING BOOK")
    print("="*80)
    book_results = search_trading_books_detailed("Trading in the Zone")