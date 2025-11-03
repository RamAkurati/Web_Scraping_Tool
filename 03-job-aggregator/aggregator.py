
"""
Job Listings Aggregator — API-driven version
- Uses public JSON endpoints to retrieve live job listings
- Sources: RemoteOK API, WorkAtAStartup API (YC jobs), Greenhouse boards (example: github),
  Arbeitnow public API
- Features: concurrent fetching, filtering, de-duplication, CSV/JSON/Excel export
"""

import requests
import csv
import json
import time
import re
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote_plus

# Logging configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("JobAggregator")

class JobAggregator:
    def __init__(self, timeout: int = 15, max_workers: int = 4):
        """
        Initialize aggregator.
        :param timeout: request timeout in seconds
        :param max_workers: number of concurrent workers for fetching
        """
        self.headers = {
            'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                           'AppleWebKit/537.36 (KHTML, like Gecko) '
                           'Chrome/120.0.0.0 Safari/537.36'),
            'Accept': 'application/json, text/plain, */*'
        }
        self.timeout = timeout
        self.max_workers = max_workers
        self.jobs = []
        self.sources_scraped = 0
        self.sources_failed = 0

    # -------------------------
    # Utilities
    # -------------------------
    @staticmethod
    def clean_text(text: str) -> str:
        """Normalize text: collapse whitespace and remove strange characters."""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', str(text)).strip()
        # keep basic punctuation
        text = re.sub(r'[^\w\s\-\.,$/():@%#&]', '', text)
        return text

    @staticmethod
    def extract_salary(text: str) -> str:
        """Try to extract simple salary patterns from a string."""
        if not text:
            return "Not specified"
        patterns = [
            r'\$[\d,]+\s*-\s*\$[\d,]+',  # $50,000 - $80,000
            r'\$[\d,]+k?\s*-\s*\$[\d,]+k?',  # $50k - $80k
            r'[\d,]+\s*-\s*[\d,]+\s*USD',  # 50,000 - 80,000 USD
            r'\b[£€]\s?[\d,]+'  # £ or € currencies
        ]
        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                return m.group()
        return "Not specified"

    def make_request(self, url: str, retries: int = 2, params: dict = None, headers: dict = None):
        """
        Make an HTTP GET request with simple retry logic.
        Returns requests.Response on success, raises on final failure.
        """
        headers_to_use = headers or self.headers
        for attempt in range(retries):
            try:
                resp = requests.get(url, headers=headers_to_use, timeout=self.timeout, params=params)
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                logger.warning(f"Request failed ({attempt + 1}/{retries}) for {url}: {e}")
                if attempt == retries - 1:
                    raise
                time.sleep(1.5)

    # -------------------------
    # Source fetchers (API-based)
    # -------------------------
    def scrape_remoteok(self, job_title: str, limit: int = 50):
        """
        Use RemoteOK public API: https://remoteok.com/api
        The API returns a JSON array; first element may be metadata.
        """
        logger.info(f"🔍 Fetching RemoteOK API for '{job_title}'")
        url = "https://remoteok.com/api"
        try:
            resp = self.make_request(url)
            data = resp.json()
            # data[0] usually contains metadata; actual jobs start at index 1
            entries = data[1:] if isinstance(data, list) and len(data) > 1 else data
            added = 0
            for job in entries:
                if added >= limit:
                    break
                title = self.clean_text(job.get('position') or job.get('title') or '')
                if not title:
                    continue
                # filter by job_title keyword inclusion
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company') or '')
                    location = self.clean_text(job.get('location') or job.get('tags') or 'Remote')
                    link = job.get('url') or job.get('apply_url') or f"https://remoteok.com/remote-jobs/{job.get('id','')}"
                    salary = self.clean_text(job.get('salary') or job.get('salary_raw') or '')
                    tags = ', '.join(job.get('tags', [])) if isinstance(job.get('tags'), list) else str(job.get('tags') or '')
                    posted = job.get('date') or job.get('created_at') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or 'Unknown',
                        'location': location or 'Remote',
                        'source': 'RemoteOK',
                        'link': link,
                        'salary': salary or self.extract_salary(tags),
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ RemoteOK: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ RemoteOK fetch failed: {e}")
            self.sources_failed += 1

    def scrape_workatastartup(self, job_title: str, limit: int = 50):
        """
        WorkAtAStartup (Y Combinator) public JSON API:
        https://www.workatastartup.com/api/v1/jobs
        """
        logger.info(f"🔍 Fetching WorkAtAStartup API for '{job_title}'")
        url = "https://www.workatastartup.com/api/v1/jobs"
        try:
            resp = self.make_request(url)
            data = resp.json()
            added = 0
            for job in data:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company_name') or job.get('company') or 'YC Startup')
                    location = self.clean_text(job.get('location') or 'Remote')
                    job_id = job.get('id') or job.get('slug') or ''
                    link = f"https://www.workatastartup.com/jobs/{job_id}" if job_id else job.get('url') or ''
                    salary = job.get('compensation') or ''
                    tags = 'Startup,YC'
                    posted = job.get('created_at') or job.get('date') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company,
                        'location': location,
                        'source': 'WorkAtAStartup',
                        'link': link,
                        'salary': salary if salary else 'Varies',
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ WorkAtAStartup: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ WorkAtAStartup fetch failed: {e}")
            self.sources_failed += 1

    def scrape_greenhouse_board(self, company_board: str, job_title: str, limit: int = 50):
        """
        Generic Greenhouse boards endpoint for a given 'company_board' slug:
        Example: https://boards-api.greenhouse.io/v1/boards/github/jobs
        """
        logger.info(f"🔍 Fetching Greenhouse board '{company_board}' for '{job_title}'")
        url = f"https://boards-api.greenhouse.io/v1/boards/{company_board}/jobs"
        try:
            resp = self.make_request(url)
            data = resp.json()
            added = 0
            for job in data:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('departments') and company_board or company_board.capitalize())
                    location = self.clean_text(job.get('location') or {}).get('name') if isinstance(job.get('location'), dict) else job.get('location') or 'Remote'
                    link = job.get('absolute_url') or ''
                    posted = job.get('updated_at') or job.get('created_at') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or company_board,
                        'location': location or 'Remote',
                        'source': f'Greenhouse:{company_board}',
                        'link': link,
                        'salary': 'Competitive',
                        'tags': ', '.join([d.get('name') for d in job.get('departments', [])]) if job.get('departments') else '',
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ Greenhouse({company_board}): added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ Greenhouse board '{company_board}' failed: {e}")
            self.sources_failed += 1

    def scrape_arbeitnow(self, job_title: str, limit: int = 50):
        """
        Arbeitnow public job API:
        https://www.arbeitnow.com/api/job-board-api
        Response structure may include 'data' which is a list of jobs.
        """
        logger.info(f"🔍 Fetching Arbeitnow API for '{job_title}'")
        url = "https://www.arbeitnow.com/api/job-board-api"
        try:
            resp = self.make_request(url)
            data = resp.json()
            entries = data.get('data') or data.get('jobs') or data
            added = 0
            for job in entries:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company') or '')
                    location = self.clean_text(job.get('location') or 'Remote')
                    link = job.get('url') or job.get('slug') or ''
                    salary = job.get('salary') or 'Not specified'
                    tags = ', '.join(job.get('tags')) if isinstance(job.get('tags'), list) else job.get('tags') or ''
                    posted = job.get('created_at') or job.get('date') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or 'Unknown',
                        'location': location,
                        'source': 'Arbeitnow',
                        'link': link,
                        'salary': salary,
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ Arbeitnow: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ Arbeitnow fetch failed: {e}")
            self.sources_failed += 1

    # -------------------------
    # Aggregation / concurrency
    # -------------------------
    def scrape_all_concurrent(self, job_title: str, limit_per_source: int = 50, greenhouse_boards: list = None):
        """
        Launch all API fetchers concurrently. greenhouse_boards is a list of company slugs such as ['github', 'stripe'].
        """
        logger.info(f"🚀 Starting concurrent fetch for '{job_title}' (workers={self.max_workers})")
        greenhouse_boards = greenhouse_boards or ['github']  # default to GitHub board as example

        # Create a list of callables
        tasks = [
            lambda: self.scrape_remoteok(job_title, limit=limit_per_source),
            lambda: self.scrape_workatastartup(job_title, limit=limit_per_source),
            lambda: self.scrape_arbeitnow(job_title, limit=limit_per_source),
        ]
        # Add greenhouse board tasks
        for board in greenhouse_boards:
            tasks.append(lambda board=board: self.scrape_greenhouse_board(board, job_title, limit=limit_per_source))

        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            futures = {ex.submit(task): task for task in tasks}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"❌ Task failed: {e}")

    # -------------------------
    # Post-process: dedupe/filter/sort/export
    # -------------------------
    def remove_duplicates(self):
        """Remove duplicates by (title, company, link)"""
        seen = set()
        unique_jobs = []
        for job in self.jobs:
            identifier = (
                job.get('title', '').lower().strip(),
                job.get('company', '').lower().strip(),
                job.get('link', '').strip()
            )
            if identifier not in seen:
                seen.add(identifier)
                unique_jobs.append(job)
        duplicates_removed = len(self.jobs) - len(unique_jobs)
        self.jobs = unique_jobs
        if duplicates_removed:
            logger.info(f"🧹 Removed {duplicates_removed} duplicate(s)")

    def filter_jobs(self, keyword: str = None, location: str = None, min_salary: str = None):
        """
        Filter jobs by keyword in title/company/tags and by location substring.
        Note: min_salary not parsed into numeric; left as future exercise.
        """
        results = self.jobs
        if keyword:
            k = keyword.lower()
            results = [j for j in results if k in j.get('title', '').lower()
                       or k in j.get('company', '').lower()
                       or k in j.get('tags', '').lower()]
            logger.info(f"🔍 Filtered by keyword '{keyword}': {len(results)} jobs")
        if location:
            l = location.lower()
            results = [j for j in results if l in j.get('location', '').lower()]
            logger.info(f"📍 Filtered by location '{location}': {len(results)} jobs")
        return results

    def sort_jobs(self, by: str = 'company', reverse: bool = False):
        """Sort in-place by field (default: company)."""
        try:
            self.jobs.sort(key=lambda x: (x.get(by) or '').lower(), reverse=reverse)
            logger.info(f"✅ Sorted jobs by {by}")
        except Exception as e:
            logger.error(f"❌ Sorting failed: {e}")

    # -------------------------
    # Output utilities
    # -------------------------
    def get_statistics(self):
        """Print basic statistics to stdout."""
        print("\n" + "="*80)
        print("📊 JOB SEARCH STATISTICS")
        print("="*80)
        print(f"✅ Sources scraped successfully: {self.sources_scraped}")
        print(f"❌ Sources failed: {self.sources_failed}")
        print(f"💼 Total jobs found: {len(self.jobs)}")
        if self.jobs:
            from collections import Counter
            source_counts = Counter(job['source'] for job in self.jobs)
            print("\n📊 Jobs per source:")
            for s, c in source_counts.most_common():
                print(f"  • {s}: {c}")
            remote_count = sum(1 for job in self.jobs if 'remote' in job.get('location', '').lower())
            print(f"\n🏠 Remote jobs: {remote_count}/{len(self.jobs)}")

    def display_jobs(self, jobs: list = None, limit: int = None):
        """Print job listings grouped by source to stdout."""
        jobs_to_display = jobs if jobs is not None else self.jobs
        if limit:
            jobs_to_display = jobs_to_display[:limit]
        if not jobs_to_display:
            logger.warning("❌ No jobs to display.")
            return
        print("\n" + "="*80)
        print(f"💼 JOB LISTINGS ({len(jobs_to_display)} jobs)")
        print("="*80)
        from itertools import groupby
        sorted_jobs = sorted(jobs_to_display, key=lambda x: x.get('source', ''))
        for source, group in groupby(sorted_jobs, key=lambda x: x.get('source', '')):
            group_list = list(group)
            print(f"\n📌 {source} ({len(group_list)} jobs)\n" + "-"*60)
            for i, job in enumerate(group_list, 1):
                print(f"{i}. {job.get('title')}")
                print(f"   🏢 Company: {job.get('company')}")
                print(f"   📍 Location: {job.get('location')}")
                print(f"   💰 Salary: {job.get('salary')}")
                if job.get('tags'):
                    print(f"   🏷️  Tags: {job.get('tags')}")
                print(f"   🔗 {job.get('link')}\n")

    def save_to_csv(self, filename: str = 'job_listings.csv'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        fieldnames = ['#', 'title', 'company', 'location', 'salary', 'tags', 'posted_date', 'source', 'link', 'scraped_at']
        try:
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                for idx, job in enumerate(self.jobs, 1):
                    row = job.copy()
                    row['#'] = idx
                    writer.writerow(row)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
        except Exception as e:
            logger.error(f"❌ CSV save failed: {e}")

    def save_to_json(self, filename: str = 'job_listings.json'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.jobs, f, indent=2, ensure_ascii=False)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
        except Exception as e:
            logger.error(f"❌ JSON save failed: {e}")

    def save_to_excel(self, filename: str = 'job_listings.xlsx'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Job Listings"
            headers = ['#', 'Title', 'Company', 'Location', 'Salary', 'Tags', 'Posted Date', 'Source', 'Link', 'Scraped At']
            ws.append(headers)
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center')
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
                link_cell = ws.cell(row=idx+1, column=9)
                if job.get('link'):
                    link_cell.hyperlink = job.get('link')
                    link_cell.font = Font(color="0563C1", underline="single")
            # Adjust widths
            ws.column_dimensions['A'].width = 5
            ws.column_dimensions['B'].width = 40
            ws.column_dimensions['C'].width = 25
            ws.column_dimensions['D'].width = 20
            ws.column_dimensions['E'].width = 18
            ws.column_dimensions['F'].width = 30
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = f"A1:J{len(self.jobs) + 1}"
            wb.save(filename)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename} (Excel)")
        except ImportError:
            logger.warning("⚠️ openpyxl not installed. Install with: pip install openpyxl")
        except Exception as e:
            logger.error(f"❌ Excel save failed: {e}")

    # -------------------------
    # Single-entry API search wrapper
    # -------------------------
    def search(self, job_title: str, location: str = None, greenhouse_boards: list = None, limit_per_source: int = 50):
        """
        Execute a search across configured APIs.
        :param job_title: search keyword (case-insensitive substring match)
        :param location: optional location filter (applied after aggregation)
        :param greenhouse_boards: list of greenhouse company slugs to include
        :param limit_per_source: max jobs to collect per source
        :return: list of job dicts
        """
        start = time.time()
        # reset state
        self.jobs = []
        self.sources_scraped = 0
        self.sources_failed = 0

        # Scrape concurrently
        self.scrape_all_concurrent(job_title, limit_per_source, greenhouse_boards)

        # Post-processing
        self.remove_duplicates()
        self.sort_jobs(by='company')

        filtered = self.jobs
        if location:
            filtered = self.filter_jobs(location=location)
        elapsed = time.time() - start
        logger.info(f"⏱️ Search completed in {elapsed:.2f}s")
        return filtered

# -------------------------
# CLI runner
# -------------------------
def main():
    print("💼 Enhanced Job Listings Aggregator (API-driven)")
    print("="*70)
    aggregator = JobAggregator()

    job_title = input("\n🔍 Enter job title to search (default: 'software engineer'): ").strip()
    if not job_title:
        job_title = "software engineer"
        print(f"Using default job title: {job_title}")

    location = input("📍 Enter location filter (or press Enter for any): ").strip() or None

    # Optionally allow user to query extra greenhouse boards
    board_input = input("🏷️  Enter comma-separated Greenhouse boards to include (e.g., 'github,stripe') or press Enter to use 'github': ").strip()
    greenhouse_boards = [b.strip() for b in board_input.split(',') if b.strip()] if board_input else ['github']

    print("\n🚀 Searching... (this may take a few seconds)")
    results = aggregator.search(job_title, location=location, greenhouse_boards=greenhouse_boards, limit_per_source=50)

    # Show stats and results
    aggregator.get_statistics()

    show = input("\n📺 Display jobs now? (y/N): ").strip().lower()
    if show == 'y':
        aggregator.display_jobs(results, limit=200)

    print("\n💾 Export options:\n1) CSV\n2) JSON\n3) Excel (openpyxl)\n4) All\n5) Skip")
    choice = input("Choose (1-5): ").strip()
    if choice == '1':
        aggregator.save_to_csv()
    elif choice == '2':
        aggregator.save_to_json()
    elif choice == '3':
        aggregator.save_to_excel()
    elif choice == '4':
        aggregator.save_to_csv()
        aggregator.save_to_json()
        aggregator.save_to_excel()

    print("\n✨ Done. Good hunting, Kenpachi Zaraki ⚔️")

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Enhanced Job Listings Aggregator — API-driven version
- Uses public JSON endpoints to retrieve live job listings
- Sources: RemoteOK API, WorkAtAStartup API (YC jobs), Greenhouse boards (example: github),
  Arbeitnow public API
- Features: concurrent fetching, filtering, de-duplication, CSV/JSON/Excel export
"""

import requests
import csv
import json
import time
import re
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote_plus

# Logging configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("JobAggregator")

class JobAggregator:
    def __init__(self, timeout: int = 15, max_workers: int = 4):
        """
        Initialize aggregator.
        :param timeout: request timeout in seconds
        :param max_workers: number of concurrent workers for fetching
        """
        self.headers = {
            'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                           'AppleWebKit/537.36 (KHTML, like Gecko) '
                           'Chrome/120.0.0.0 Safari/537.36'),
            'Accept': 'application/json, text/plain, */*'
        }
        self.timeout = timeout
        self.max_workers = max_workers
        self.jobs = []
        self.sources_scraped = 0
        self.sources_failed = 0

    # -------------------------
    # Utilities
    # -------------------------
    @staticmethod
    def clean_text(text: str) -> str:
        """Normalize text: collapse whitespace and remove strange characters."""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', str(text)).strip()
        # keep basic punctuation
        text = re.sub(r'[^\w\s\-\.,$/():@%#&]', '', text)
        return text

    @staticmethod
    def extract_salary(text: str) -> str:
        """Try to extract simple salary patterns from a string."""
        if not text:
            return "Not specified"
        patterns = [
            r'\$[\d,]+\s*-\s*\$[\d,]+',  # $50,000 - $80,000
            r'\$[\d,]+k?\s*-\s*\$[\d,]+k?',  # $50k - $80k
            r'[\d,]+\s*-\s*[\d,]+\s*USD',  # 50,000 - 80,000 USD
            r'\b[£€]\s?[\d,]+'  # £ or € currencies
        ]
        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                return m.group()
        return "Not specified"

    def make_request(self, url: str, retries: int = 2, params: dict = None, headers: dict = None):
        """
        Make an HTTP GET request with simple retry logic.
        Returns requests.Response on success, raises on final failure.
        """
        headers_to_use = headers or self.headers
        for attempt in range(retries):
            try:
                resp = requests.get(url, headers=headers_to_use, timeout=self.timeout, params=params)
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                logger.warning(f"Request failed ({attempt + 1}/{retries}) for {url}: {e}")
                if attempt == retries - 1:
                    raise
                time.sleep(1.5)

    # -------------------------
    # Source fetchers (API-based)
    # -------------------------
    def scrape_remoteok(self, job_title: str, limit: int = 50):
        """
        Use RemoteOK public API: https://remoteok.com/api
        The API returns a JSON array; first element may be metadata.
        """
        logger.info(f"🔍 Fetching RemoteOK API for '{job_title}'")
        url = "https://remoteok.com/api"
        try:
            resp = self.make_request(url)
            data = resp.json()
            # data[0] usually contains metadata; actual jobs start at index 1
            entries = data[1:] if isinstance(data, list) and len(data) > 1 else data
            added = 0
            for job in entries:
                if added >= limit:
                    break
                title = self.clean_text(job.get('position') or job.get('title') or '')
                if not title:
                    continue
                # filter by job_title keyword inclusion
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company') or '')
                    location = self.clean_text(job.get('location') or job.get('tags') or 'Remote')
                    link = job.get('url') or job.get('apply_url') or f"https://remoteok.com/remote-jobs/{job.get('id','')}"
                    salary = self.clean_text(job.get('salary') or job.get('salary_raw') or '')
                    tags = ', '.join(job.get('tags', [])) if isinstance(job.get('tags'), list) else str(job.get('tags') or '')
                    posted = job.get('date') or job.get('created_at') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or 'Unknown',
                        'location': location or 'Remote',
                        'source': 'RemoteOK',
                        'link': link,
                        'salary': salary or self.extract_salary(tags),
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ RemoteOK: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ RemoteOK fetch failed: {e}")
            self.sources_failed += 1

    def scrape_workatastartup(self, job_title: str, limit: int = 50):
        """
        WorkAtAStartup (Y Combinator) public JSON API:
        https://www.workatastartup.com/api/v1/jobs
        """
        logger.info(f"🔍 Fetching WorkAtAStartup API for '{job_title}'")
        url = "https://www.workatastartup.com/api/v1/jobs"
        try:
            resp = self.make_request(url)
            data = resp.json()
            added = 0
            for job in data:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company_name') or job.get('company') or 'YC Startup')
                    location = self.clean_text(job.get('location') or 'Remote')
                    job_id = job.get('id') or job.get('slug') or ''
                    link = f"https://www.workatastartup.com/jobs/{job_id}" if job_id else job.get('url') or ''
                    salary = job.get('compensation') or ''
                    tags = 'Startup,YC'
                    posted = job.get('created_at') or job.get('date') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company,
                        'location': location,
                        'source': 'WorkAtAStartup',
                        'link': link,
                        'salary': salary if salary else 'Varies',
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ WorkAtAStartup: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ WorkAtAStartup fetch failed: {e}")
            self.sources_failed += 1

    def scrape_greenhouse_board(self, company_board: str, job_title: str, limit: int = 50):
        """
        Generic Greenhouse boards endpoint for a given 'company_board' slug:
        Example: https://boards-api.greenhouse.io/v1/boards/github/jobs
        """
        logger.info(f"🔍 Fetching Greenhouse board '{company_board}' for '{job_title}'")
        url = f"https://boards-api.greenhouse.io/v1/boards/{company_board}/jobs"
        try:
            resp = self.make_request(url)
            data = resp.json()
            added = 0
            for job in data:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('departments') and company_board or company_board.capitalize())
                    location = self.clean_text(job.get('location') or {}).get('name') if isinstance(job.get('location'), dict) else job.get('location') or 'Remote'
                    link = job.get('absolute_url') or ''
                    posted = job.get('updated_at') or job.get('created_at') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or company_board,
                        'location': location or 'Remote',
                        'source': f'Greenhouse:{company_board}',
                        'link': link,
                        'salary': 'Competitive',
                        'tags': ', '.join([d.get('name') for d in job.get('departments', [])]) if job.get('departments') else '',
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ Greenhouse({company_board}): added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ Greenhouse board '{company_board}' failed: {e}")
            self.sources_failed += 1

    def scrape_arbeitnow(self, job_title: str, limit: int = 50):
        """
        Arbeitnow public job API:
        https://www.arbeitnow.com/api/job-board-api
        Response structure may include 'data' which is a list of jobs.
        """
        logger.info(f"🔍 Fetching Arbeitnow API for '{job_title}'")
        url = "https://www.arbeitnow.com/api/job-board-api"
        try:
            resp = self.make_request(url)
            data = resp.json()
            entries = data.get('data') or data.get('jobs') or data
            added = 0
            for job in entries:
                if added >= limit:
                    break
                title = self.clean_text(job.get('title') or '')
                if not title:
                    continue
                if job_title.lower() in title.lower():
                    company = self.clean_text(job.get('company') or '')
                    location = self.clean_text(job.get('location') or 'Remote')
                    link = job.get('url') or job.get('slug') or ''
                    salary = job.get('salary') or 'Not specified'
                    tags = ', '.join(job.get('tags')) if isinstance(job.get('tags'), list) else job.get('tags') or ''
                    posted = job.get('created_at') or job.get('date') or 'Recently'
                    self.jobs.append({
                        'title': title,
                        'company': company or 'Unknown',
                        'location': location,
                        'source': 'Arbeitnow',
                        'link': link,
                        'salary': salary,
                        'tags': tags,
                        'posted_date': posted,
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    added += 1
            logger.info(f"✅ Arbeitnow: added {added} jobs")
            self.sources_scraped += 1
        except Exception as e:
            logger.error(f"❌ Arbeitnow fetch failed: {e}")
            self.sources_failed += 1

    # -------------------------
    # Aggregation / concurrency
    # -------------------------
    def scrape_all_concurrent(self, job_title: str, limit_per_source: int = 50, greenhouse_boards: list = None):
        """
        Launch all API fetchers concurrently. greenhouse_boards is a list of company slugs such as ['github', 'stripe'].
        """
        logger.info(f"🚀 Starting concurrent fetch for '{job_title}' (workers={self.max_workers})")
        greenhouse_boards = greenhouse_boards or ['github']  # default to GitHub board as example

        # Create a list of callables
        tasks = [
            lambda: self.scrape_remoteok(job_title, limit=limit_per_source),
            lambda: self.scrape_workatastartup(job_title, limit=limit_per_source),
            lambda: self.scrape_arbeitnow(job_title, limit=limit_per_source),
        ]
        # Add greenhouse board tasks
        for board in greenhouse_boards:
            tasks.append(lambda board=board: self.scrape_greenhouse_board(board, job_title, limit=limit_per_source))

        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            futures = {ex.submit(task): task for task in tasks}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"❌ Task failed: {e}")

    # -------------------------
    # Post-process: dedupe/filter/sort/export
    # -------------------------
    def remove_duplicates(self):
        """Remove duplicates by (title, company, link)"""
        seen = set()
        unique_jobs = []
        for job in self.jobs:
            identifier = (
                job.get('title', '').lower().strip(),
                job.get('company', '').lower().strip(),
                job.get('link', '').strip()
            )
            if identifier not in seen:
                seen.add(identifier)
                unique_jobs.append(job)
        duplicates_removed = len(self.jobs) - len(unique_jobs)
        self.jobs = unique_jobs
        if duplicates_removed:
            logger.info(f"🧹 Removed {duplicates_removed} duplicate(s)")

    def filter_jobs(self, keyword: str = None, location: str = None, min_salary: str = None):
        """
        Filter jobs by keyword in title/company/tags and by location substring.
        Note: min_salary not parsed into numeric; left as future exercise.
        """
        results = self.jobs
        if keyword:
            k = keyword.lower()
            results = [j for j in results if k in j.get('title', '').lower()
                       or k in j.get('company', '').lower()
                       or k in j.get('tags', '').lower()]
            logger.info(f"🔍 Filtered by keyword '{keyword}': {len(results)} jobs")
        if location:
            l = location.lower()
            results = [j for j in results if l in j.get('location', '').lower()]
            logger.info(f"📍 Filtered by location '{location}': {len(results)} jobs")
        return results

    def sort_jobs(self, by: str = 'company', reverse: bool = False):
        """Sort in-place by field (default: company)."""
        try:
            self.jobs.sort(key=lambda x: (x.get(by) or '').lower(), reverse=reverse)
            logger.info(f"✅ Sorted jobs by {by}")
        except Exception as e:
            logger.error(f"❌ Sorting failed: {e}")

    # -------------------------
    # Output utilities
    # -------------------------
    def get_statistics(self):
        """Print basic statistics to stdout."""
        print("\n" + "="*80)
        print("📊 JOB SEARCH STATISTICS")
        print("="*80)
        print(f"✅ Sources scraped successfully: {self.sources_scraped}")
        print(f"❌ Sources failed: {self.sources_failed}")
        print(f"💼 Total jobs found: {len(self.jobs)}")
        if self.jobs:
            from collections import Counter
            source_counts = Counter(job['source'] for job in self.jobs)
            print("\n📊 Jobs per source:")
            for s, c in source_counts.most_common():
                print(f"  • {s}: {c}")
            remote_count = sum(1 for job in self.jobs if 'remote' in job.get('location', '').lower())
            print(f"\n🏠 Remote jobs: {remote_count}/{len(self.jobs)}")

    def display_jobs(self, jobs: list = None, limit: int = None):
        """Print job listings grouped by source to stdout."""
        jobs_to_display = jobs if jobs is not None else self.jobs
        if limit:
            jobs_to_display = jobs_to_display[:limit]
        if not jobs_to_display:
            logger.warning("❌ No jobs to display.")
            return
        print("\n" + "="*80)
        print(f"💼 JOB LISTINGS ({len(jobs_to_display)} jobs)")
        print("="*80)
        from itertools import groupby
        sorted_jobs = sorted(jobs_to_display, key=lambda x: x.get('source', ''))
        for source, group in groupby(sorted_jobs, key=lambda x: x.get('source', '')):
            group_list = list(group)
            print(f"\n📌 {source} ({len(group_list)} jobs)\n" + "-"*60)
            for i, job in enumerate(group_list, 1):
                print(f"{i}. {job.get('title')}")
                print(f"   🏢 Company: {job.get('company')}")
                print(f"   📍 Location: {job.get('location')}")
                print(f"   💰 Salary: {job.get('salary')}")
                if job.get('tags'):
                    print(f"   🏷️  Tags: {job.get('tags')}")
                print(f"   🔗 {job.get('link')}\n")

    def save_to_csv(self, filename: str = 'job_listings.csv'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        fieldnames = ['#', 'title', 'company', 'location', 'salary', 'tags', 'posted_date', 'source', 'link', 'scraped_at']
        try:
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                for idx, job in enumerate(self.jobs, 1):
                    row = job.copy()
                    row['#'] = idx
                    writer.writerow(row)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
        except Exception as e:
            logger.error(f"❌ CSV save failed: {e}")

    def save_to_json(self, filename: str = 'job_listings.json'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.jobs, f, indent=2, ensure_ascii=False)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename}")
        except Exception as e:
            logger.error(f"❌ JSON save failed: {e}")

    def save_to_excel(self, filename: str = 'job_listings.xlsx'):
        if not self.jobs:
            logger.warning("❌ No jobs to save")
            return
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Job Listings"
            headers = ['#', 'Title', 'Company', 'Location', 'Salary', 'Tags', 'Posted Date', 'Source', 'Link', 'Scraped At']
            ws.append(headers)
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center')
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
                link_cell = ws.cell(row=idx+1, column=9)
                if job.get('link'):
                    link_cell.hyperlink = job.get('link')
                    link_cell.font = Font(color="0563C1", underline="single")
            # Adjust widths
            ws.column_dimensions['A'].width = 5
            ws.column_dimensions['B'].width = 40
            ws.column_dimensions['C'].width = 25
            ws.column_dimensions['D'].width = 20
            ws.column_dimensions['E'].width = 18
            ws.column_dimensions['F'].width = 30
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = f"A1:J{len(self.jobs) + 1}"
            wb.save(filename)
            logger.info(f"✅ Saved {len(self.jobs)} jobs to {filename} (Excel)")
        except ImportError:
            logger.warning("⚠️ openpyxl not installed. Install with: pip install openpyxl")
        except Exception as e:
            logger.error(f"❌ Excel save failed: {e}")

    # -------------------------
    # Single-entry API search wrapper
    # -------------------------
    def search(self, job_title: str, location: str = None, greenhouse_boards: list = None, limit_per_source: int = 50):
        """
        Execute a search across configured APIs.
        :param job_title: search keyword (case-insensitive substring match)
        :param location: optional location filter (applied after aggregation)
        :param greenhouse_boards: list of greenhouse company slugs to include
        :param limit_per_source: max jobs to collect per source
        :return: list of job dicts
        """
        start = time.time()
        # reset state
        self.jobs = []
        self.sources_scraped = 0
        self.sources_failed = 0

        # Scrape concurrently
        self.scrape_all_concurrent(job_title, limit_per_source, greenhouse_boards)

        # Post-processing
        self.remove_duplicates()
        self.sort_jobs(by='company')

        filtered = self.jobs
        if location:
            filtered = self.filter_jobs(location=location)
        elapsed = time.time() - start
        logger.info(f"⏱️ Search completed in {elapsed:.2f}s")
        return filtered

# -------------------------
# CLI runner
# -------------------------
def main():
    print("💼 Enhanced Job Listings Aggregator (API-driven)")
    print("="*70)
    aggregator = JobAggregator()

    job_title = input("\n🔍 Enter job title to search (default: 'software engineer'): ").strip()
    if not job_title:
        job_title = "software engineer"
        print(f"Using default job title: {job_title}")

    location = input("📍 Enter location filter (or press Enter for any): ").strip() or None

    # Optionally allow user to query extra greenhouse boards
    board_input = input("🏷️  Enter comma-separated Greenhouse boards to include (e.g., 'github,stripe') or press Enter to use 'github': ").strip()
    greenhouse_boards = [b.strip() for b in board_input.split(',') if b.strip()] if board_input else ['github']

    print("\n🚀 Searching... (this may take a few seconds)")
    results = aggregator.search(job_title, location=location, greenhouse_boards=greenhouse_boards, limit_per_source=50)

    # Show stats and results
    aggregator.get_statistics()

    show = input("\n📺 Display jobs now? (y/N): ").strip().lower()
    if show == 'y':
        aggregator.display_jobs(results, limit=200)

    print("\n💾 Export options:\n1) CSV\n2) JSON\n3) Excel (openpyxl)\n4) All\n5) Skip")
    choice = input("Choose (1-5): ").strip()
    if choice == '1':
        aggregator.save_to_csv()
    elif choice == '2':
        aggregator.save_to_json()
    elif choice == '3':
        aggregator.save_to_excel()
    elif choice == '4':
        aggregator.save_to_csv()
        aggregator.save_to_json()
        aggregator.save_to_excel()

    print("\n✨ Done. Good hunting.")

if __name__ == "__main__":
    main()
