"""
Enhanced Job Listings Aggregator
Aggregate job listings from multiple job boards with advanced filtering
Features: Multi-source scraping, smart filtering, concurrent fetching, Excel export
"""

import requests
from bs4 import BeautifulSoup
import csv
import json
from datetime import datetime
import time
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from urllib.parse import quote_plus

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class JobAggregator:
    def __init__(self, timeout=15):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        self.jobs = []
        self.timeout = timeout
        self.sources_scraped = 0
        self.sources_failed = 0
    
    def clean_text(self, text):
        """Clean and normalize text"""
        if not text:
            return ""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s\-\.,$/()]', '', text)
        return text
    
    def extract_salary(self, text):
        """Extract salary information from text"""
        if not text:
            return "Not specified"
        
        # Look for salary patterns
        salary_patterns = [
            r'\$[\d,]+\s*-\s*\$[\d,]+',  # $50,000 - $80,000
            r'\$[\d,]+k?\s*-\s*\$[\d,]+k?',  # $50k - $80k
            r'[\d,]+\s*-\s*[\d,]+\s*USD',  # 50,000 - 80,000 USD
        ]
        
        for pattern in salary_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group()
        
        return "Not specified"
    
    def make_request(self, url, retries=2):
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
    
    def scrape_remoteok(self, job_title, limit=15):
        """Scrape jobs from RemoteOK"""
        logger.info(f"🔍 Searching RemoteOK for '{job_title}'...")
        
        try:
            # RemoteOK uses a simple URL structure
            search_term = job_title.replace(' ', '-').lower()
            url = f"https://remoteok.com/remote-{search_term}-jobs"
            
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # RemoteOK uses <tr> tags with class 'job'
            job_listings = soup.find_all('tr', class_='job')[:limit]
            
            for job in job_listings:
                try:
                    position_elem = job.find('h2', itemprop='title')
                    company_elem = job.find('h3', itemprop='name')
                    location_elem = job.find('div', class_='location')
                    tags = job.find_all('div', class_='tag')
                    link_elem = job.find('a', class_='preventLink')
                    
                    if position_elem and company_elem:
                        position = self.clean_text(position_elem.get_text())
                        company = self.clean_text(company_elem.get_text())
                        location = self.clean_text(location_elem.get_text()) if location_elem else "Remote"
                        job_tags = ', '.join([self.clean_text(tag.get_text()) for tag in tags[:5]])
                        link = f"https://remoteok.com{link_elem['href']}" if link_elem and link_elem.get('href') else url
                        
                        # Try to extract salary from tags or description
                        salary_text = ' '.join([tag.get_text() for tag in tags])
                        salary = self.extract_salary(salary_text)
                        
                        self.jobs.append({
                            'title': position,
                            'company': company,
                            'location': location,
                            'source': 'RemoteOK',
                            'link': link,
                            'salary': salary,
                            'tags': job_tags,
                            'posted_date': 'Recently',
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
                
                except Exception as e:
                    continue
            
            logger.info(f"✅ Found {len(job_listings)} jobs from RemoteOK")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping RemoteOK: {e}")
            self.sources_failed += 1
    
    def scrape_stackoverflow_jobs(self, job_title, limit=15):
        """Scrape jobs from Stack Overflow Jobs RSS feed"""
        logger.info(f"🔍 Searching Stack Overflow for '{job_title}'...")
        
        try:
            # Use RSS feed for easier parsing
            search_term = quote_plus(job_title)
            url = f"https://stackoverflow.com/jobs/feed?q={search_term}&r=true"
            
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'xml')
            
            items = soup.find_all('item')[:limit]
            
            for item in items:
                try:
                    title = self.clean_text(item.find('title').get_text()) if item.find('title') else 'N/A'
                    link = item.find('link').get_text() if item.find('link') else ''
                    description = item.find('description').get_text() if item.find('description') else ''
                    
                    # Extract location from description or categories
                    location_elem = item.find('location')
                    location = self.clean_text(location_elem.get_text()) if location_elem else 'Remote'
                    
                    # Extract categories as tags
                    categories = item.find_all('category')
                    tags = ', '.join([cat.get_text() for cat in categories[:5]])
                    
                    self.jobs.append({
                        'title': title,
                        'company': 'Various',
                        'location': location,
                        'source': 'Stack Overflow',
                        'link': link,
                        'salary': self.extract_salary(description),
                        'tags': tags,
                        'posted_date': 'Recently',
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                
                except Exception as e:
                    continue
            
            logger.info(f"✅ Found {len(items)} jobs from Stack Overflow")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Stack Overflow: {e}")
            self.sources_failed += 1
    
    def scrape_github_jobs(self, job_title, limit=15):
        """Scrape jobs from GitHub Jobs-like boards"""
        logger.info(f"🔍 Searching GitHub Careers for '{job_title}'...")
        
        try:
            # GitHub's career page
            url = "https://github.com/about/careers"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for job listings
            job_listings = soup.find_all('a', class_='Link--primary')[:limit]
            
            for job_link in job_listings:
                try:
                    title = self.clean_text(job_link.get_text())
                    link = job_link.get('href', '')
                    
                    if link and not link.startswith('http'):
                        link = f"https://github.com{link}"
                    
                    # Filter by job title relevance
                    if any(keyword in title.lower() for keyword in job_title.lower().split()):
                        self.jobs.append({
                            'title': title,
                            'company': 'GitHub',
                            'location': 'Remote/Hybrid',
                            'source': 'GitHub Careers',
                            'link': link,
                            'salary': 'Competitive',
                            'tags': 'Tech, Remote',
                            'posted_date': 'Recently',
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
                
                except Exception as e:
                    continue
            
            logger.info(f"✅ Scraped GitHub Careers")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping GitHub Careers: {e}")
            self.sources_failed += 1
    
    def scrape_ycombinator_jobs(self, job_title, limit=15):
        """Scrape jobs from Y Combinator Work at a Startup"""
        logger.info(f"🔍 Searching Y Combinator for '{job_title}'...")
        
        try:
            url = "https://www.workatastartup.com/jobs"
            response = self.make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find job listings (structure may vary)
            job_cards = soup.find_all('div', class_='job')[:limit]
            
            if not job_cards:
                # Try alternative selectors
                job_cards = soup.find_all('a', href=re.compile(r'/jobs/'))[:limit]
            
            for job in job_cards:
                try:
                    title_elem = job.find('h3') or job.find('div', class_='title')
                    company_elem = job.find('div', class_='company') or job.find('span', class_='company')
                    
                    if title_elem:
                        title = self.clean_text(title_elem.get_text())
                        company = self.clean_text(company_elem.get_text()) if company_elem else 'YC Startup'
                        
                        # Get link
                        link_elem = job.find('a') if job.name != 'a' else job
                        link = link_elem.get('href', '') if link_elem else ''
                        if link and not link.startswith('http'):
                            link = f"https://www.workatastartup.com{link}"
                        
                        # Filter by relevance
                        if any(keyword in title.lower() for keyword in job_title.lower().split()):
                            self.jobs.append({
                                'title': title,
                                'company': company,
                                'location': 'Startup',
                                'source': 'Y Combinator',
                                'link': link or url,
                                'salary': 'Startup Equity',
                                'tags': 'Startup, YC',
                                'posted_date': 'Recently',
                                'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            })
                
                except Exception as e:
                    continue
            
            logger.info(f"✅ Scraped Y Combinator")
            self.sources_scraped += 1
            
        except Exception as e:
            logger.error(f"❌ Error scraping Y Combinator: {e}")
            self.sources_failed += 1
    
    def scrape_all_concurrent(self, job_title):
        """Scrape all sources concurrently"""
        logger.info(f"🚀 Starting concurrent job search for '{job_title}'...\n")
        
        scrapers = [
            lambda: self.scrape_remoteok(job_title),
            lambda: self.scrape_github_jobs(job_title),
            lambda: self.scrape_ycombinator_jobs(job_title),
        ]
        
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(scraper): scraper for scraper in scrapers}
            
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"❌ Scraper failed: {e}")
    
    def remove_duplicates(self):
        """Remove duplicate job listings"""
        seen = set()
        unique_jobs = []
        
        for job in self.jobs:
            # Create a unique identifier
            identifier = (
                job['title'].lower().strip(),
                job['company'].lower().strip()
            )
            
            if identifier not in seen:
                seen.add(identifier)
                unique_jobs.append(job)
        
        duplicates_removed = len(self.jobs) - len(unique_jobs)
        self.jobs = unique_jobs
        
        if duplicates_removed > 0:
            logger.info(f"🧹 Removed {duplicates_removed} duplicate(s)")
    
    def filter_jobs(self, keyword=None, location=None, min_salary=None):
        """Filter jobs by keyword, location, or salary"""
        filtered = self.jobs
        
        if keyword:
            keyword_lower = keyword.lower()
            filtered = [
                job for job in filtered 
                if keyword_lower in job['title'].lower() 
                or keyword_lower in job['company'].lower()
                or keyword_lower in job.get('tags', '').lower()
            ]
            logger.info(f"🔍 Filtered by keyword '{keyword}': {len(filtered)} jobs")
        
        if location:
            location_lower = location.lower()
            filtered = [
                job for job in filtered 
                if location_lower in job['location'].lower()
            ]
            logger.info(f"📍 Filtered by location '{location}': {len(filtered)} jobs")
        
        return filtered
    
    def sort_jobs(self, by='company', reverse=False):
        """Sort jobs by specified field"""
        try:
            self.jobs.sort(key=lambda x: x.get(by, '').lower(), reverse=reverse)
            logger.info(f"✅ Sorted by {by}")
        except Exception as e:
            logger.error(f"❌ Error sorting: {e}")
    
    def get_statistics(self):
        """Display job search statistics"""
        print(f"\n{'='*100}")
        print("📊 JOB SEARCH STATISTICS")
        print(f"{'='*100}")
        print(f"✅ Sources successfully scraped: {self.sources_scraped}")
        print(f"❌ Sources failed: {self.sources_failed}")
        print(f"💼 Total jobs found: {len(self.jobs)}")
        
        if self.jobs:
            # Jobs per source
            from collections import Counter
            source_counts = Counter(job['source'] for job in self.jobs)
            print(f"\n📊 Jobs per source:")
            for source, count in source_counts.most_common():
                print(f"   • {source}: {count}")
            
            # Remote vs On-site
            remote_count = sum(1 for job in self.jobs if 'remote' in job['location'].lower())
            print(f"\n🏠 Remote jobs: {remote_count}/{len(self.jobs)}")
    
    def display_jobs(self, jobs=None, limit=None):
        """Display job listings in terminal"""
        jobs_to_display = jobs if jobs is not None else self.jobs
        
        if limit:
            jobs_to_display = jobs_to_display[:limit]
        
        if not jobs_to_display:
            logger.warning("\n❌ No jobs found!")
            return
        
        print(f"\n{'='*100}")
        print(f"💼 JOB LISTINGS ({len(jobs_to_display)} jobs)")
        print(f"{'='*100}\n")
        
        # Group by source
        from itertools import groupby
        sorted_jobs = sorted(jobs_to_display, key=lambda x: x['source'])
        
        for source, jobs in groupby(sorted_jobs, key=lambda x: x['source']):
            jobs_list = list(jobs)
            print(f"\n📌 {source} ({len(jobs_list)} jobs)")
            print("-" * 100)
            
            for i, job in enumerate(jobs_list, 1):
                print(f"\n{i}. {job['title']}")
                print(f"   🏢 Company: {job['company']}")
                print(f"   📍 Location: {job['location']}")
                print(f"   💰 Salary: {job['salary']}")
                if job.get('tags'):
                    print(f"   🏷️  Tags: {job['tags']}")
                print(f"   🔗 {job['link']}")
    
    def save_to_csv(self, filename='job_listings.csv'):
        """Save jobs to CSV file"""
        if not self.jobs:
            logger.warning("❌ No jobs to save!")
            return
        
        try:
            fieldnames = ['#', 'title', 'company', 'location', 'salary', 'tags',
                         'posted_date', 'source', 'link', 'scraped_at']
            
            with open(filename, 'w', newline='', encoding='utf-8-sig') as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                
                for idx, job in enumerate(self.jobs, 1):
                    job['#'] = idx
                    writer.writerow(job)
            
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Error saving to CSV: {e}")
    
    def save_to_json(self, filename='job_listings.json'):
        """Save jobs to JSON file"""
        if not self.jobs:
            logger.warning("❌ No jobs to save!")
            return
        
        try:
            with open(filename, 'w', encoding='utf-8') as file:
                json.dump(self.jobs, file, indent=2, ensure_ascii=False)
            
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
            
        except Exception as e:
            logger.error(f"❌ Error saving to JSON: {e}")
    
    def save_to_excel(self, filename='job_listings.xlsx'):
        """Save jobs to Excel with formatting"""
        if not self.jobs:
            logger.warning("❌ No jobs to save!")
            return
        
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Job Listings"
            
            # Headers
            headers = ['#', 'Title', 'Company', 'Location', 'Salary', 'Tags', 
                      'Posted Date', 'Source', 'Link', 'Scraped At']
            ws.append(headers)
            
            # Style header
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            # Add data
            for idx, job in enumerate(self.jobs, 1):
                ws.append([
                    idx,
                    job.get('title', ''),
                    job.get('company', ''),
                    job.get('location', ''),
                    job.get('salary', ''),
                    job.get('tags', ''),
                    job.get('posted_date', ''),
                    job.get('source', ''),
                    job.get('link', ''),
                    job.get('scraped_at', '')
                ])
                
                # Make links clickable
                link_cell = ws.cell(row=idx+1, column=9)
                link_cell.hyperlink = job.get('link', '')
                link_cell.font = Font(color="0563C1", underline="single")
            
            # Adjust columns
            ws.column_dimensions['A'].width = 5
            ws.column_dimensions['B'].width = 50
            ws.column_dimensions['C'].width = 25
            ws.column_dimensions['D'].width = 20
            ws.column_dimensions['E'].width = 20
            ws.column_dimensions['F'].width = 30
            ws.column_dimensions['G'].width = 15
            ws.column_dimensions['H'].width = 20
            ws.column_dimensions['I'].width = 50
            ws.column_dimensions['J'].width = 20
            
            # Add filters
            ws.auto_filter.ref = f"A1:J{len(self.jobs)+1}"
            ws.freeze_panes = "A2"
            
            wb.save(filename)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename} (Excel)")
            
        except ImportError:
            logger.warning("⚠️  openpyxl not installed. Install with: pip install openpyxl")
        except Exception as e:
            logger.error(f"❌ Error saving to Excel: {e}")
    
    def search(self, job_title, location=None):
        """Main search function"""
        start_time = time.time()
        
        # Scrape all sources
        self.scrape_all_concurrent(job_title)
        
        # Clean up
        self.remove_duplicates()
        self.sort_jobs(by='company')
        
        # Apply filters
        if location:
            filtered = self.filter_jobs(location=location)
            return filtered
        
        elapsed_time = time.time() - start_time
        logger.info(f"\n⏱️  Search completed in {elapsed_time:.2f} seconds")
        
        return self.jobs


def main():
    print("💼 Enhanced Job Listings Aggregator")
    print("="*60)
    
    # Initialize aggregator
    aggregator = JobAggregator()
    
    # Get search criteria
    job_title = input("\n🔍 Enter job title to search: ").strip()
    if not job_title:
        job_title = "software engineer"
        print(f"Using default: {job_title}")
    
    location = input("📍 Enter location filter (or press Enter for all): ").strip()
    
    # Search jobs
    results = aggregator.search(job_title, location if location else None)
    
    # Show statistics
    aggregator.get_statistics()
    
    # Display results
    print("\n" + "="*60)
    display_choice = input("\n📺 Display all jobs? (y/n): ").strip().lower()
    if display_choice == 'y':
        aggregator.display_jobs()
    
    # Export options
    print("\n💾 Export Options:")
    print("1. Save to CSV")
    print("2. Save to JSON")
    print("3. Save to Excel (requires openpyxl)")
    print("4. Save all formats")
    print("5. Skip")
    
    export_choice = input("\nChoose export option (1-5): ").strip()
    
    if export_choice == '1':
        aggregator.save_to_csv()
    elif export_choice == '2':
        aggregator.save_to_json()
    elif export_choice == '3':
        aggregator.save_to_excel()
    elif export_choice == '4':
        aggregator.save_to_csv()
        aggregator.save_to_json()
        aggregator.save_to_excel()
    
    print("\n✨ Job search completed!")


if __name__ == "__main__":
    main()