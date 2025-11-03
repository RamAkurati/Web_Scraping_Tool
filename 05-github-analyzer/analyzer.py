"""
GitHub Repository Analyzer
Analyze GitHub repositories for statistics, contributors, and trends
Demonstrates: API authentication, rate limiting, complex data structures
"""

import requests
import json
from datetime import datetime
import time
import os

class GitHubAnalyzer:
    def __init__(self, token=None):
        """
        Initialize with GitHub Personal Access Token (optional but recommended)
        Create token at: https://github.com/settings/tokens
        """
        self.token = token or os.getenv('GITHUB_TOKEN')
        self.base_url = "https://api.github.com"
        self.headers = {
            'Accept': 'application/vnd.github.v3+json'
        }
        
        if self.token:
            self.headers['Authorization'] = f'token {self.token}'
            print("✅ Using authenticated requests (higher rate limit)")
        else:
            print("⚠️  Using unauthenticated requests (60 requests/hour limit)")
    
    def get_rate_limit(self):
        """Check current API rate limit status"""
        try:
            url = f"{self.base_url}/rate_limit"
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            core = data['rate']
            
            remaining = core['remaining']
            limit = core['limit']
            reset_time = datetime.fromtimestamp(core['reset'])
            
            print(f"\n📊 API Rate Limit: {remaining}/{limit} remaining")
            print(f"⏰ Resets at: {reset_time.strftime('%Y-%m-%d %H:%M:%S')}")
            
            return remaining
            
        except Exception as e:
            print(f"❌ Error checking rate limit: {e}")
            return None
    
    def get_repository_info(self, owner, repo):
        """Get basic repository information"""
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}"
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            repo_info = {
                'name': data['name'],
                'full_name': data['full_name'],
                'owner': data['owner']['login'],
                'description': data['description'],
                'url': data['html_url'],
                'stars': data['stargazers_count'],
                'watchers': data['watchers_count'],
                'forks': data['forks_count'],
                'open_issues': data['open_issues_count'],
                'language': data['language'],
                'created_at': data['created_at'],
                'updated_at': data['updated_at'],
                'size': data['size'],
                'default_branch': data['default_branch'],
                'license': data['license']['name'] if data['license'] else 'No license'
            }
            
            return repo_info
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                print(f"❌ Repository '{owner}/{repo}' not found!")
            else:
                print(f"❌ HTTP Error: {e}")
        except Exception as e:
            print(f"❌ Error fetching repository: {e}")
        
        return None
    
    def get_contributors(self, owner, repo, limit=10):
        """Get top contributors to a repository"""
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/contributors"
            params = {'per_page': limit}
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            contributors = []
            for contributor in data:
                contributors.append({
                    'username': contributor['login'],
                    'contributions': contributor['contributions'],
                    'profile_url': contributor['html_url'],
                    'avatar_url': contributor['avatar_url']
                })
            
            return contributors
            
        except Exception as e:
            print(f"❌ Error fetching contributors: {e}")
            return []
    
    def get_languages(self, owner, repo):
        """Get programming languages used in repository"""
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/languages"
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Calculate percentages
            total_bytes = sum(data.values())
            languages = []
            
            for lang, bytes_count in data.items():
                percentage = (bytes_count / total_bytes) * 100
                languages.append({
                    'language': lang,
                    'bytes': bytes_count,
                    'percentage': percentage
                })
            
            # Sort by percentage
            languages.sort(key=lambda x: x['percentage'], reverse=True)
            
            return languages
            
        except Exception as e:
            print(f"❌ Error fetching languages: {e}")
            return []
    
    def get_recent_commits(self, owner, repo, limit=10):
        """Get recent commits"""
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/commits"
            params = {'per_page': limit}
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            commits = []
            for commit in data:
                commits.append({
                    'sha': commit['sha'][:7],
                    'author': commit['commit']['author']['name'],
                    'message': commit['commit']['message'].split('\n')[0],
                    'date': commit['commit']['author']['date']
                })
            
            return commits
            
        except Exception as e:
            print(f"❌ Error fetching commits: {e}")
            return []
    
    def get_open_issues(self, owner, repo, limit=10):
        """Get open issues"""
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/issues"
            params = {'state': 'open', 'per_page': limit}
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            issues = []
            for issue in data:
                # Skip pull requests
                if 'pull_request' not in issue:
                    issues.append({
                        'number': issue['number'],
                        'title': issue['title'],
                        'author': issue['user']['login'],
                        'created_at': issue['created_at'],
                        'comments': issue['comments'],
                        'labels': [label['name'] for label in issue['labels']]
                    })
            
            return issues
            
        except Exception as e:
            print(f"❌ Error fetching issues: {e}")
            return []
    
    def display_repository_analysis(self, owner, repo):
        """Display comprehensive repository analysis"""
        print(f"\n{'='*80}")
        print(f"🔍 ANALYZING: {owner}/{repo}")
        print(f"{'='*80}\n")
        
        # Get repository info
        print("📦 Fetching repository information...")
        repo_info = self.get_repository_info(owner, repo)
        if not repo_info:
            return
        
        print(f"\n📊 REPOSITORY STATISTICS")
        print(f"{'='*80}")
        print(f"Name: {repo_info['name']}")
        print(f"Description: {repo_info['description']}")
        print(f"Owner: {repo_info['owner']}")
        print(f"⭐ Stars: {repo_info['stars']:,}")
        print(f"👁️  Watchers: {repo_info['watchers']:,}")
        print(f"🔱 Forks: {repo_info['forks']:,}")
        print(f"🐛 Open Issues: {repo_info['open_issues']:,}")
        print(f"💾 Size: {repo_info['size']:,} KB")
        print(f"📅 Created: {repo_info['created_at']}")
        print(f"🔄 Last Updated: {repo_info['updated_at']}")
        print(f"📜 License: {repo_info['license']}")
        
        time.sleep(1)  # Rate limiting
        
        # Get languages
        print(f"\n💻 PROGRAMMING LANGUAGES")
        print(f"{'='*80}")
        languages = self.get_languages(owner, repo)
        for lang in languages[:5]:
            bar = '█' * int(lang['percentage'] / 2)
            print(f"{lang['language']:<15} {lang['percentage']:>5.1f}% {bar}")
        
        time.sleep(1)
        
        # Get contributors
        print(f"\n👥 TOP CONTRIBUTORS")
        print(f"{'='*80}")
        contributors = self.get_contributors(owner, repo, 5)
        for i, contributor in enumerate(contributors, 1):
            print(f"{i}. {contributor['username']:<20} {contributor['contributions']:>5} contributions")
        
        time.sleep(1)
        
        # Get recent commits
        print(f"\n📝 RECENT COMMITS")
        print(f"{'='*80}")
        commits = self.get_recent_commits(owner, repo, 5)
        for commit in commits:
            print(f"{commit['sha']} - {commit['author']}")
            print(f"  {commit['message']}")
            print(f"  {commit['date']}\n")
        
        time.sleep(1)
        
        # Get open issues
        print(f"\n🐛 OPEN ISSUES")
        print(f"{'='*80}")
        issues = self.get_open_issues(owner, repo, 5)
        if issues:
            for issue in issues:
                labels = ', '.join(issue['labels']) if issue['labels'] else 'No labels'
                print(f"#{issue['number']} - {issue['title']}")
                print(f"  Author: {issue['author']} | Comments: {issue['comments']} | Labels: {labels}\n")
        else:
            print("No open issues!")
    
    def save_analysis(self, owner, repo, filename=None):
        """Save analysis to JSON file"""
        if not filename:
            filename = f"{owner}_{repo}_analysis.json"
        
        try:
            repo_info = self.get_repository_info(owner, repo)
            if not repo_info:
                return
            
            analysis = {
                'repository': repo_info,
                'languages': self.get_languages(owner, repo),
                'contributors': self.get_contributors(owner, repo, 20),
                'recent_commits': self.get_recent_commits(owner, repo, 20),
                'open_issues': self.get_open_issues(owner, repo, 20),
                'analyzed_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(analysis, f, indent=2, ensure_ascii=False)
            
            print(f"\n✅ Analysis saved to {filename}")
            
        except Exception as e:
            print(f"❌ Error saving analysis: {e}")


def main():
    print("🔍 GitHub Repository Analyzer")
    print("="*80)
    
    # Optional: Use GitHub token for higher rate limits
    token = input("\nEnter GitHub token (optional, press Enter to skip): ").strip()
    
    analyzer = GitHubAnalyzer(token if token else None)
    
    # Check rate limit
    analyzer.get_rate_limit()
    
    while True:
        print("\n📋 Menu:")
        print("1. Analyze repository")
        print("2. Save analysis to JSON")
        print("3. Check rate limit")
        print("4. Exit")
        
        choice = input("\nChoose option (1-4): ").strip()
        
        if choice == '1':
            repo_input = input("\nEnter repository (format: owner/repo): ").strip()
            
            if '/' in repo_input:
                owner, repo = repo_input.split('/', 1)
                analyzer.display_repository_analysis(owner, repo)
            else:
                print("❌ Invalid format! Use: owner/repo")
        
        elif choice == '2':
            repo_input = input("\nEnter repository (format: owner/repo): ").strip()
            
            if '/' in repo_input:
                owner, repo = repo_input.split('/', 1)
                filename = input("Enter filename (or press Enter for default): ").strip()
                analyzer.save_analysis(owner, repo, filename if filename else None)
            else:
                print("❌ Invalid format! Use: owner/repo")
        
        elif choice == '3':
            analyzer.get_rate_limit()
        
        elif choice == '4':
            print("\n👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid option!")


if __name__ == "__main__":
    main()