"""
Job Listings Aggregator
Aggregate job listings from multiple job boards based on search criteria
Demonstrates: Multi-page scraping, data filtering, CSV/JSON export
"""

import requests
from bs4 import BeautifulSoup
import csv
import json
from datetime import datetime
import time
import re

class JobAggregator:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        self.jobs = []
    
    def clean_text(self, text):
        """Clean and normalize text"""
        if not text:
            return ""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    def scrape_remoteok(self, job_title, limit=10):
        """Scrape jobs from RemoteOK (example structure)"""
        print(f"🔍 Searching RemoteOK for '{job_title}'...")
        
        try:
            url = f"https://remoteok.com/remote-{job_title.replace(' ', '-')}-jobs"
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            job_listings = soup.find_all('tr', class_='job')[:limit]
            
            for job in job_listings:
                try:
                    # Extract job details
                    position_elem = job.find('h2', itemprop='title')
                    company_elem = job.find('h3', itemprop='name')
                    location_elem = job.find('div', class_='location')
                    link_elem = job.find('a', class_='preventLink')
                    
                    if position_elem and company_elem:
                        position = self.clean_text(position_elem.get_text())
                        company = self.clean_text(company_elem.get_text())
                        location = self.clean_text(location_elem.get_text()) if location_elem else "Remote"
                        link = f"https://remoteok.com{link_elem['href']}" if link_elem else url
                        
                        self.jobs.append({
                            'title': position,
                            'company': company,
                            'location': location,
                            'source': 'RemoteOK',
                            'link': link,
                            'salary': 'Not specified',
                            'posted_date': 'Recently',
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
                
                except Exception as e:
                    continue
            
            print(f"✅ Found {len(job_listings)} jobs from RemoteOK")
            
        except Exception as e:
            print(f"❌ Error scraping RemoteOK: {e}")
    
    def scrape_weworkremotely(self, job_title, limit=10):
        """Scrape jobs from WeWorkRemotely (example structure)"""
        print(f"🔍 Searching WeWorkRemotely for '{job_title}'...")
        
        try:
            url = "https://weworkremotely.com/categories/remote-programming-jobs"
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            job_listings = soup.find_all('li', class_='feature')[:limit]
            
            for job in job_listings:
                try:
                    title_elem = job.find('span', class_='title')
                    company_elem = job.find('span', class_='company')
                    location_elem = job.find('span', class_='region')
                    link_elem = job.find('a')
                    
                    if title_elem and company_elem:
                        title = self.clean_text(title_elem.get_text())
                        company = self.clean_text(company_elem.get_text())
                        location = self.clean_text(location_elem.get_text()) if location_elem else "Remote"
                        link = f"https://weworkremotely.com{link_elem['href']}" if link_elem else url
                        
                        # Filter by job title
                        if job_title.lower() in title.lower():
                            self.jobs.append({
                                'title': title,
                                'company': company,
                                'location': location,
                                'source': 'WeWorkRemotely',
                                'link': link,
                                'salary': 'Not specified',
                                'posted_date': 'Recently',
                                'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            })
                
                except Exception as e:
                    continue
            
            print(f"✅ Scraped WeWorkRemotely")
            
        except Exception as e:
            print(f"❌ Error scraping WeWorkRemotely: {e}")
    
    def remove_duplicates(self):
        """Remove duplicate job listings"""
        seen = set()
        unique_jobs = []
        
        for job in self.jobs:
            # Create a unique identifier
            identifier = (job['title'].lower(), job['company'].lower())
            
            if identifier not in seen:
                seen.add(identifier)
                unique_jobs.append(job)
        
        duplicates_removed = len(self.jobs) - len(unique_jobs)
        self.jobs = unique_jobs
        
        if duplicates_removed > 0:
            print(f"🧹 Removed {duplicates_removed} duplicate(s)")
    
    def filter_jobs(self, keyword=None, location=None):
        """Filter jobs by keyword or location"""
        filtered = self.jobs
        
        if keyword:
            filtered = [job for job in filtered 
                       if keyword.lower() in job['title'].lower() 
                       or keyword.lower() in job['company'].lower()]
        
        if location:
            filtered = [job for job in filtered 
                       if location.lower() in job['location'].lower()]
        
        return filtered
    
    def sort_jobs(self, by='posted_date', reverse=True):
        """Sort jobs by specified field"""
        try:
            self.jobs.sort(key=lambda x: x.get(by, ''), reverse=reverse)
            print(f"✅ Sorted by {by}")
        except Exception as e:
            print(f"❌ Error sorting: {e}")
    
    def display_jobs(self, jobs=None):
        """Display job listings in terminal"""
        jobs_to_display = jobs if jobs is not None else self.jobs
        
        if not jobs_to_display:
            print("\n❌ No jobs found!")
            return
        
        print(f"\n{'='*80}")
        print(f"💼 JOB LISTINGS ({len(jobs_to_display)} jobs)")
        print(f"{'='*80}\n")
        
        for i, job in enumerate(jobs_to_display, 1):
            print(f"{i}. {job['title']}")
            print(f"   🏢 Company: {job['company']}")
            print(f"   📍 Location: {job['location']}")
            print(f"   💰 Salary: {job['salary']}")
            print(f"   📅 Posted: {job['posted_date']}")
            print(f"   🌐 Source: {job['source']}")
            print(f"   🔗 Link: {job['link']}")
            print()
    
    def save_to_csv(self, filename='job_listings.csv'):
        """Save jobs to CSV file"""
        if not self.jobs:
            print("❌ No jobs to save!")
            return
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['title', 'company', 'location', 'salary', 
                            'posted_date', 'source', 'link', 'scraped_at']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                
                writer.writeheader()
                writer.writerows(self.jobs)
            
            print(f"✅ Saved {len(self.jobs)} jobs to {filename}")
            
        except Exception as e:
            print(f"❌ Error saving to CSV: {e}")
    
    def save_to_json(self, filename='job_listings.json'):
        """Save jobs to JSON file"""
        if not self.jobs:
            print("❌ No jobs to save!")
            return
        
        try:
            with open(filename, 'w', encoding='utf-8') as file:
                json.dump(self.jobs, file, indent=2, ensure_ascii=False)
            
            print(f"✅ Saved {len(self.jobs)} jobs to {filename}")
            
        except Exception as e:
            print(f"❌ Error saving to JSON: {e}")
    
    def search(self, job_title, location=None):
        """Main search function"""
        print(f"\n🚀 Searching for '{job_title}' jobs...\n")
        
        # Scrape from multiple sources
        self.scrape_remoteok(job_title)
        time.sleep(2)
        
        self.scrape_weworkremotely(job_title)
        time.sleep(2)
        
        # Clean up results
        self.remove_duplicates()
        
        # Apply location filter if specified
        if location:
            filtered = self.filter_jobs(location=location)
            print(f"\n📍 Filtered by location: {location}")
            return filtered
        
        return self.jobs


def main():
    aggregator = JobAggregator()
    
    print("💼 Job Listings Aggregator")
    print("="*60)
    
    # Get search criteria
    job_title = input("\nEnter job title to search: ").strip()
    if not job_title:
        job_title = "python developer"
        print(f"Using default: {job_title}")
    
    location = input("Enter location (or press Enter for all): ").strip()
    
    # Search jobs
    results = aggregator.search(job_title, location if location else None)
    
    # Display results
    aggregator.display_jobs()
    
    # Export options
    print("\n💾 Export Options:")
    print("1. Save to CSV")
    print("2. Save to JSON")
    print("3. Both")
    print("4. Skip")
    
    export_choice = input("\nChoose export option (1-4): ").strip()
    
    if export_choice == '1':
        aggregator.save_to_csv()
    elif export_choice == '2':
        aggregator.save_to_json()
    elif export_choice == '3':
        aggregator.save_to_csv()
        aggregator.save_to_json()
    
    print("\n✨ Job search completed!")


if __name__ == "__main__":
    main()