"""
Product Price Tracker
Track product prices from e-commerce sites and monitor price changes
Demonstrates: Dynamic scraping, JSON storage, price history, data persistence
"""

import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
import time

class PriceTracker:
    def __init__(self, data_file='price_history.json'):
        self.data_file = data_file
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        self.products = self.load_data()
    
    def load_data(self):
        """Load existing price history from JSON file"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"❌ Error loading data: {e}")
                return {}
        return {}
    
    def save_data(self):
        """Save price history to JSON file"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.products, f, indent=2, ensure_ascii=False)
            print(f"✅ Data saved to {self.data_file}")
        except Exception as e:
            print(f"❌ Error saving data: {e}")
    
    def extract_price(self, price_text):
        """Extract numeric price from text"""
        import re
        # Remove currency symbols and extract numbers
        price = re.sub(r'[^\d.]', '', price_text)
        try:
            return float(price)
        except ValueError:
            return None
    
    def add_product(self, product_id, name, url, selector_type='class', selector_value=''):
        """Add a new product to track"""
        if product_id in self.products:
            print(f"⚠️ Product {product_id} already exists!")
            return False
        
        self.products[product_id] = {
            'name': name,
            'url': url,
            'selector_type': selector_type,
            'selector_value': selector_value,
            'price_history': [],
            'added_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        print(f"✅ Added product: {name}")
        self.save_data()
        return True
    
    def scrape_price(self, product_id):
        """Scrape current price for a product"""
        if product_id not in self.products:
            print(f"❌ Product {product_id} not found!")
            return None
        
        product = self.products[product_id]
        
        try:
            print(f"🔍 Checking price for: {product['name']}...")
            response = requests.get(product['url'], headers=self.headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find price based on selector
            if product['selector_type'] == 'class':
                price_element = soup.find(class_=product['selector_value'])
            elif product['selector_type'] == 'id':
                price_element = soup.find(id=product['selector_value'])
            else:
                price_element = soup.find(product['selector_type'])
            
            if price_element:
                price_text = price_element.get_text(strip=True)
                price = self.extract_price(price_text)
                
                if price:
                    # Add to price history
                    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    product['price_history'].append({
                        'price': price,
                        'timestamp': timestamp
                    })
                    
                    # Check for price drop
                    if len(product['price_history']) > 1:
                        previous_price = product['price_history'][-2]['price']
                        if price < previous_price:
                            drop = previous_price - price
                            percentage = (drop / previous_price) * 100
                            print(f"📉 PRICE DROP! ${previous_price:.2f} → ${price:.2f} (-{percentage:.1f}%)")
                        elif price > previous_price:
                            print(f"📈 Price increased: ${previous_price:.2f} → ${price:.2f}")
                        else:
                            print(f"💲 Price unchanged: ${price:.2f}")
                    else:
                        print(f"💲 Current price: ${price:.2f}")
                    
                    self.save_data()
                    return price
                else:
                    print("❌ Could not extract price from text")
            else:
                print("❌ Price element not found on page")
                
        except Exception as e:
            print(f"❌ Error scraping {product['name']}: {e}")
        
        return None
    
    def track_all(self):
        """Track prices for all products"""
        print(f"\n🚀 Tracking {len(self.products)} product(s)...\n")
        
        for product_id in self.products:
            self.scrape_price(product_id)
            time.sleep(2)  # Rate limiting
            print()
    
    def show_product_history(self, product_id):
        """Display price history for a product"""
        if product_id not in self.products:
            print(f"❌ Product {product_id} not found!")
            return
        
        product = self.products[product_id]
        history = product['price_history']
        
        print(f"\n{'='*60}")
        print(f"📊 PRICE HISTORY: {product['name']}")
        print(f"{'='*60}")
        print(f"🔗 URL: {product['url']}")
        print(f"📅 Added: {product['added_date']}")
        print(f"📈 Total checks: {len(history)}\n")
        
        if not history:
            print("No price history yet.")
            return
        
        # Calculate statistics
        prices = [h['price'] for h in history]
        lowest = min(prices)
        highest = max(prices)
        current = prices[-1]
        
        print(f"Current Price: ${current:.2f}")
        print(f"Lowest Price:  ${lowest:.2f}")
        print(f"Highest Price: ${highest:.2f}\n")
        
        print("Recent Price History:")
        for entry in history[-10:]:  # Show last 10 entries
            print(f"  {entry['timestamp']}: ${entry['price']:.2f}")
    
    def list_products(self):
        """List all tracked products"""
        if not self.products:
            print("\n📦 No products being tracked yet.")
            return
        
        print(f"\n{'='*60}")
        print(f"📦 TRACKED PRODUCTS ({len(self.products)})")
        print(f"{'='*60}\n")
        
        for product_id, product in self.products.items():
            history = product['price_history']
            current_price = history[-1]['price'] if history else "N/A"
            checks = len(history)
            
            print(f"ID: {product_id}")
            print(f"Name: {product['name']}")
            print(f"Current Price: ${current_price:.2f}" if isinstance(current_price, float) else f"Current Price: {current_price}")
            print(f"Total Checks: {checks}")
            print()
    
    def remove_product(self, product_id):
        """Remove a product from tracking"""
        if product_id in self.products:
            name = self.products[product_id]['name']
            del self.products[product_id]
            self.save_data()
            print(f"🗑️ Removed product: {name}")
            return True
        else:
            print(f"❌ Product {product_id} not found!")
            return False


def main():
    tracker = PriceTracker()
    
    print("💰 Product Price Tracker")
    print("="*60)
    
    while True:
        print("\n📋 Menu:")
        print("1. Add product to track")
        print("2. Track all products now")
        print("3. View product history")
        print("4. List all products")
        print("5. Remove product")
        print("6. Exit")
        
        choice = input("\nChoose option (1-6): ").strip()
        
        if choice == '1':
            product_id = input("Enter product ID (e.g., prod1): ").strip()
            name = input("Enter product name: ").strip()
            url = input("Enter product URL: ").strip()
            print("\nSelector type options: class, id, tag")
            selector_type = input("Enter selector type: ").strip()
            selector_value = input("Enter selector value: ").strip()
            
            tracker.add_product(product_id, name, url, selector_type, selector_value)
        
        elif choice == '2':
            tracker.track_all()
        
        elif choice == '3':
            product_id = input("Enter product ID: ").strip()
            tracker.show_product_history(product_id)
        
        elif choice == '4':
            tracker.list_products()
        
        elif choice == '5':
            product_id = input("Enter product ID to remove: ").strip()
            tracker.remove_product(product_id)
        
        elif choice == '6':
            print("\n👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid option!")


if __name__ == "__main__":
    main()