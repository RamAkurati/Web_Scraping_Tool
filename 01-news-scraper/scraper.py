"""
Enhanced News Headlines Scraper
Scrapes news headlines from multiple reliable sources with improved error handling
Features: Multiple sources, concurrent scraping, JSON/CSV export, retry logic, progress tracking
"""

import requests
from bs4 import BeautifulSoup
import csv
import json
from datetime import datetime
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class NewsScraper:
    def __init__(self, max_articles_per_source=15, timeout=15):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        self.articles = []
        self.max_articles = max_articles_per_source
        self.timeout = timeout
        self.sources_scraped = 0
        self.sources_failed = 0
    
    def make_request(self, url: str, retries=2) -> requests.Response:
        """Make HTTP request with retry logic"""
        for attempt in range(retries):
            try:
                response = requests.get(url, headers=self.headers, timeout=self.timeout)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                if attempt == retries - 1:
                    raise
                logger.warning(f"Retry {attempt + 1}/{retries} for {url}")
                time.sleep(2)
    
    def scrape_hackernews(self):
        """Scrape headlines from Hacker News (Very reliable)"""
        logger.info("📰 Scraping Hacker News...")
        try:
            url = "https://news.ycombinator.com"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            stories = soup.find_all('span', class_='titleline', limit=self.max_articles)
            
            for story in stories:
                link_tag = story.find('a')
                if link_tag:
                    title = link_tag.get_text(strip=True)
                    link = link_tag.get('href', '')
                    
                    # Handle relative URLs
                    if link.startswith('item?id='):
                        link = f"https://news.ycombinator.com/{link}"
                    
                    self.articles.append({
                        'source': 'Hacker News',
                        'title': title,
                        'link': link,
                        'category': 'Technology',
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
            
            logger.info(f"✅ Found {len(stories)} articles from Hacker News")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Hacker News: {e}")
            self.sources_failed += 1
    
    def scrape_github_trending(self):
        """Scrape trending repositories from GitHub"""
        logger.info("📰 Scraping GitHub Trending...")
        try:
            url = "https://github.com/trending"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            repos = soup.find_all('article', class_='Box-row', limit=self.max_articles)
            
            for repo in repos:
                h2_tag = repo.find('h2')
                if h2_tag:
                    link_tag = h2_tag.find('a')
                    if link_tag:
                        title = link_tag.get('href', '').strip('/')
                        link = f"https://github.com{link_tag.get('href', '')}"
                        
                        # Get description
                        desc_tag = repo.find('p', class_='col-9')
                        description = desc_tag.get_text(strip=True) if desc_tag else ''
                        
                        self.articles.append({
                            'source': 'GitHub Trending',
                            'title': title,
                            'link': link,
                            'category': 'Development',
                            'description': description[:100] + '...' if len(description) > 100 else description,
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
            
            logger.info(f"✅ Found {len(repos)} repos from GitHub Trending")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping GitHub Trending: {e}")
            self.sources_failed += 1
    
    def scrape_dev_to(self):
        """Scrape articles from DEV Community"""
        logger.info("📰 Scraping DEV Community...")
        try:
            url = "https://dev.to"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            articles = soup.find_all('div', class_='crayons-story', limit=self.max_articles)
            
            for article in articles:
                title_tag = article.find('h3', class_='crayons-story__title')
                if title_tag:
                    link_tag = title_tag.find('a')
                    if link_tag:
                        title = link_tag.get_text(strip=True)
                        link = link_tag.get('href', '')
                        if not link.startswith('http'):
                            link = f"https://dev.to{link}"
                        
                        # Get tags
                        tags_div = article.find('div', class_='crayons-story__tags')
                        tags = tags_div.get_text(strip=True) if tags_div else ''
                        
                        self.articles.append({
                            'source': 'DEV Community',
                            'title': title,
                            'link': link,
                            'category': 'Programming',
                            'tags': tags,
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
            
            logger.info(f"✅ Found {len(articles)} articles from DEV Community")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping DEV Community: {e}")
            self.sources_failed += 1
    
    def scrape_product_hunt(self):
        """Scrape products from Product Hunt"""
        logger.info("📰 Scraping Product Hunt...")
        try:
            url = "https://www.producthunt.com"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Product Hunt structure may vary, looking for common patterns
            products = soup.find_all('a', attrs={'data-test': 'post-url'}, limit=self.max_articles)
            
            for product in products:
                title = product.get_text(strip=True)
                link = product.get('href', '')
                if link and not link.startswith('http'):
                    link = f"https://www.producthunt.com{link}"
                
                if title:
                    self.articles.append({
                        'source': 'Product Hunt',
                        'title': title,
                        'link': link,
                        'category': 'Products',
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
            
            logger.info(f"✅ Found {len(products)} products from Product Hunt")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Product Hunt: {e}")
            self.sources_failed += 1
    
    def scrape_reddit_programming(self):
        """Scrape top posts from r/programming"""
        logger.info("📰 Scraping Reddit r/programming...")
        try:
            url = "https://old.reddit.com/r/programming"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            posts = soup.find_all('div', class_='thing', limit=self.max_articles)
            
            for post in posts:
                title_tag = post.find('a', class_='title')
                if title_tag:
                    title = title_tag.get_text(strip=True)
                    link = title_tag.get('href', '')
                    
                    # Get score
                    score_tag = post.find('div', class_='score')
                    score = score_tag.get_text(strip=True) if score_tag else 'N/A'
                    
                    self.articles.append({
                        'source': 'Reddit r/programming',
                        'title': title,
                        'link': link,
                        'category': 'Programming',
                        'score': score,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
            
            logger.info(f"✅ Found {len(posts)} posts from Reddit r/programming")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Reddit: {e}")
            self.sources_failed += 1
    
    def scrape_lobsters(self):
        """Scrape stories from Lobsters (Reliable tech news aggregator)"""
        logger.info("📰 Scraping Lobsters...")
        try:
            url = "https://lobste.rs"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            stories = soup.find_all('div', class_='story_liner', limit=self.max_articles)
            
            for story in stories:
                link_tag = story.find('a', class_='u-url')
                if link_tag:
                    title = link_tag.get_text(strip=True)
                    link = link_tag.get('href', '')
                    
                    # Get tags
                    tags = [tag.get_text(strip=True) for tag in story.find_all('a', class_='tag')]
                    
                    self.articles.append({
                        'source': 'Lobsters',
                        'title': title,
                        'link': link,
                        'category': 'Technology',
                        'tags': ', '.join(tags),
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
            
            logger.info(f"✅ Found {len(stories)} stories from Lobsters")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Lobsters: {e}")
            self.sources_failed += 1
    
    def scrape_all_concurrent(self):
        """Scrape all sources concurrently using ThreadPoolExecutor"""
        logger.info("🚀 Starting concurrent scraping...\n")
        
        scrapers = [
            self.scrape_hackernews,
            self.scrape_github_trending,
            self.scrape_dev_to,
            self.scrape_lobsters,
            self.scrape_reddit_programming,
        ]
        
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(scraper): scraper.__name__ for scraper in scrapers}
            
            for future in as_completed(futures):
                scraper_name = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"❌ {scraper_name} failed: {e}")
    
    def save_to_csv(self, filename='news_headlines.csv'):
        """Save scraped articles to CSV file with consistent formatting"""
        if not self.articles:
            logger.warning("❌ No articles to save!")
            return
        
        try:
            # Define consistent column order
            fieldnames = ['#', 'source', 'category', 'title', 'link', 'tags', 'score', 'description', 'scraped_at']
            
            with open(filename, 'w', newline='', encoding='utf-8-sig') as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                
                # Write rows with consistent formatting
                for idx, article in enumerate(self.articles, 1):
                    row = {
                        '#': idx,
                        'source': article.get('source', ''),
                        'category': article.get('category', 'General'),
                        'title': article.get('title', ''),
                        'link': article.get('link', ''),
                        'tags': article.get('tags', ''),
                        'score': article.get('score', ''),
                        'description': article.get('description', ''),
                        'scraped_at': article.get('scraped_at', '')
                    }
                    writer.writerow(row)
            
            logger.info(f"✅ Saved {len(self.articles)} articles to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Error saving to CSV: {e}")
    
    def save_to_csv_grouped(self, filename='news_headlines_grouped.csv'):
        """Save scraped articles to CSV grouped by source with separators"""
        if not self.articles:
            logger.warning("❌ No articles to save!")
            return
        
        try:
            fieldnames = ['#', 'source', 'category', 'title', 'link', 'tags', 'score', 'description', 'scraped_at']
            
            with open(filename, 'w', newline='', encoding='utf-8-sig') as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                
                # Sort articles by source
                from itertools import groupby
                sorted_articles = sorted(self.articles, key=lambda x: x['source'])
                
                global_idx = 1
                for source, articles in groupby(sorted_articles, key=lambda x: x['source']):
                    articles_list = list(articles)
                    
                    # Add source header row
                    writer.writerow({
                        '#': '',
                        'source': f'═══ {source} ({len(articles_list)} articles) ═══',
                        'category': '',
                        'title': '',
                        'link': '',
                        'tags': '',
                        'score': '',
                        'description': '',
                        'scraped_at': ''
                    })
                    
                    # Write articles for this source
                    for article in articles_list:
                        row = {
                            '#': global_idx,
                            'source': article.get('source', ''),
                            'category': article.get('category', 'General'),
                            'title': article.get('title', ''),
                            'link': article.get('link', ''),
                            'tags': article.get('tags', ''),
                            'score': article.get('score', ''),
                            'description': article.get('description', ''),
                            'scraped_at': article.get('scraped_at', '')
                        }
                        writer.writerow(row)
                        global_idx += 1
                    
                    # Add blank separator row
                    writer.writerow({k: '' for k in fieldnames})
            
            logger.info(f"✅ Saved {len(self.articles)} articles (grouped) to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Error saving grouped CSV: {e}")
    
    def save_to_excel(self, filename='news_headlines.xlsx'):
        """Save scraped articles to Excel with formatting (requires openpyxl)"""
        if not self.articles:
            logger.warning("❌ No articles to save!")
            return
        
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "News Headlines"
            
            # Define headers
            headers = ['#', 'Source', 'Category', 'Title', 'Link', 'Tags', 'Score', 'Description', 'Scraped At']
            ws.append(headers)
            
            # Style header row
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            # Sort articles by source
            from itertools import groupby
            sorted_articles = sorted(self.articles, key=lambda x: x['source'])
            
            row_idx = 2
            for source, articles in groupby(sorted_articles, key=lambda x: x['source']):
                articles_list = list(articles)
                
                # Add source separator row
                ws.append(['', f'═══ {source} ({len(articles_list)} articles) ═══', '', '', '', '', '', '', ''])
                separator_row = ws[row_idx]
                separator_fill = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
                separator_font = Font(bold=True, size=10)
                
                for cell in separator_row:
                    cell.fill = separator_fill
                    cell.font = separator_font
                
                row_idx += 1
                
                # Add articles
                for idx, article in enumerate(articles_list, 1):
                    ws.append([
                        row_idx - 1,
                        article.get('source', ''),
                        article.get('category', 'General'),
                        article.get('title', ''),
                        article.get('link', ''),
                        article.get('tags', ''),
                        article.get('score', ''),
                        article.get('description', ''),
                        article.get('scraped_at', '')
                    ])
                    
                    # Make links clickable
                    link_cell = ws.cell(row=row_idx, column=5)
                    link_cell.hyperlink = article.get('link', '')
                    link_cell.font = Font(color="0563C1", underline="single")
                    
                    row_idx += 1
            
            # Adjust column widths
            ws.column_dimensions['A'].width = 5
            ws.column_dimensions['B'].width = 20
            ws.column_dimensions['C'].width = 15
            ws.column_dimensions['D'].width = 60
            ws.column_dimensions['E'].width = 50
            ws.column_dimensions['F'].width = 30
            ws.column_dimensions['G'].width = 10
            ws.column_dimensions['H'].width = 40
            ws.column_dimensions['I'].width = 20
            
            # Enable filters
            ws.auto_filter.ref = f"A1:I{row_idx - 1}"
            
            # Freeze header row
            ws.freeze_panes = "A2"
            
            wb.save(filename)
            logger.info(f"✅ Saved {len(self.articles)} articles to {filename} (Excel format)")
            
        except ImportError:
            logger.warning("⚠️  openpyxl not installed. Skipping Excel export. Install with: pip install openpyxl")
        except Exception as e:
            logger.error(f"❌ Error saving to Excel: {e}")
    
    def save_to_json(self, filename='news_headlines.json'):
        """Save scraped articles to JSON file"""
        if not self.articles:
            logger.warning("❌ No articles to save!")
            return
        
        try:
            with open(filename, 'w', encoding='utf-8') as file:
                json.dump(self.articles, file, indent=2, ensure_ascii=False)
            
            logger.info(f"✅ Saved {len(self.articles)} articles to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Error saving to JSON: {e}")
    
    def display_articles(self):
        """Display scraped articles in the terminal"""
        if not self.articles:
            logger.warning("\n❌ No articles found!")
            return
        
        print(f"\n{'='*100}")
        print(f"📰 SCRAPED NEWS HEADLINES ({len(self.articles)} articles from {self.sources_scraped} sources)")
        print(f"{'='*100}\n")
        
        # Group by source
        from itertools import groupby
        sorted_articles = sorted(self.articles, key=lambda x: x['source'])
        
        for source, articles in groupby(sorted_articles, key=lambda x: x['source']):
            articles_list = list(articles)
            print(f"\n📌 {source} ({len(articles_list)} articles)")
            print("-" * 100)
            
            for i, article in enumerate(articles_list, 1):
                print(f"\n{i}. {article['title']}")
                print(f"   🔗 {article['link']}")
                if 'tags' in article and article['tags']:
                    print(f"   🏷️  {article['tags']}")
                if 'score' in article:
                    print(f"   ⬆️  {article['score']}")
                print(f"   🕒 {article['scraped_at']}")
    
    def get_statistics(self):
        """Display scraping statistics"""
        print(f"\n{'='*100}")
        print("📊 SCRAPING STATISTICS")
        print(f"{'='*100}")
        print(f"✅ Sources successfully scraped: {self.sources_scraped}")
        print(f"❌ Sources failed: {self.sources_failed}")
        print(f"📰 Total articles collected: {len(self.articles)}")
        
        # Articles per source
        from collections import Counter
        source_counts = Counter(article['source'] for article in self.articles)
        print(f"\n📊 Articles per source:")
        for source, count in source_counts.most_common():
            print(f"   • {source}: {count}")
    
    def run(self, save_csv=True, save_json=True, save_csv_grouped=True, display=True):
        """Run the complete scraping process"""
        start_time = time.time()
        
        logger.info("🚀 Starting Enhanced News Scraper...\n")
        
        # Scrape all sources concurrently
        self.scrape_all_concurrent()
        
        # Display results
        if display:
            self.display_articles()
        
        # Show statistics
        self.get_statistics()
        
        # Save results
        if save_csv:
            self.save_to_csv()
        if save_csv_grouped:
            self.save_to_csv_grouped()
        if save_json:
            self.save_to_json()
        
        elapsed_time = time.time() - start_time
        logger.info(f"\n✨ Scraping completed in {elapsed_time:.2f} seconds!")


def main():
    # Create scraper instance with custom settings
    scraper = NewsScraper(max_articles_per_source=15, timeout=15)
    
    # Run with all options enabled
    scraper.run(save_csv=True, save_json=True, save_csv_grouped=True, display=True)


if __name__ == "__main__":
    main()