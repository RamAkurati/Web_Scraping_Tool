"""
Weather Data Collector
Collect weather data using OpenWeatherMap API and create reports
Demonstrates: API integration, JSON parsing, data visualization
"""

import requests
import json
from datetime import datetime
import os

class WeatherCollector:
    def __init__(self, api_key=None):
        """
        Initialize with OpenWeatherMap API key
        Get free API key from: https://openweathermap.org/api
        """
        self.api_key = api_key or os.getenv('OPENWEATHER_API_KEY')
        self.base_url = "http://api.openweathermap.org/data/2.5"
        self.weather_history = []
    
    def get_current_weather(self, city):
        """Get current weather for a city"""
        if not self.api_key:
            print("❌ API key required! Get one from https://openweathermap.org/api")
            return None
        
        try:
            url = f"{self.base_url}/weather"
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric'  # Use Celsius
            }
            
            print(f"🔍 Fetching weather for {city}...")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            weather_info = {
                'city': data['name'],
                'country': data['sys']['country'],
                'temperature': data['main']['temp'],
                'feels_like': data['main']['feels_like'],
                'temp_min': data['main']['temp_min'],
                'temp_max': data['main']['temp_max'],
                'humidity': data['main']['humidity'],
                'pressure': data['main']['pressure'],
                'weather': data['weather'][0]['main'],
                'description': data['weather'][0]['description'],
                'wind_speed': data['wind']['speed'],
                'clouds': data['clouds']['all'],
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            self.weather_history.append(weather_info)
            return weather_info
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                print("❌ Invalid API key!")
            elif e.response.status_code == 404:
                print(f"❌ City '{city}' not found!")
            else:
                print(f"❌ HTTP Error: {e}")
        except Exception as e:
            print(f"❌ Error fetching weather: {e}")
        
        return None
    
    def get_forecast(self, city, days=5):
        """Get weather forecast for upcoming days"""
        if not self.api_key:
            print("❌ API key required!")
            return None
        
        try:
            url = f"{self.base_url}/forecast"
            params = {
                'q': city,
                'appid': self.api_key,
                'units': 'metric',
                'cnt': days * 8  # 8 data points per day (3-hour intervals)
            }
            
            print(f"🔍 Fetching {days}-day forecast for {city}...")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            forecast_list = []
            for item in data['list']:
                forecast_list.append({
                    'datetime': item['dt_txt'],
                    'temperature': item['main']['temp'],
                    'weather': item['weather'][0]['main'],
                    'description': item['weather'][0]['description'],
                    'humidity': item['main']['humidity'],
                    'wind_speed': item['wind']['speed']
                })
            
            return {
                'city': data['city']['name'],
                'country': data['city']['country'],
                'forecast': forecast_list
            }
            
        except Exception as e:
            print(f"❌ Error fetching forecast: {e}")
            return None
    
    def display_current_weather(self, weather):
        """Display current weather in a formatted way"""
        if not weather:
            return
        
        print(f"\n{'='*60}")
        print(f"🌤️  CURRENT WEATHER: {weather['city']}, {weather['country']}")
        print(f"{'='*60}")
        print(f"🌡️  Temperature: {weather['temperature']}°C (Feels like {weather['feels_like']}°C)")
        print(f"📊 Min/Max: {weather['temp_min']}°C / {weather['temp_max']}°C")
        print(f"☁️  Weather: {weather['weather']} - {weather['description']}")
        print(f"💧 Humidity: {weather['humidity']}%")
        print(f"🎚️  Pressure: {weather['pressure']} hPa")
        print(f"💨 Wind Speed: {weather['wind_speed']} m/s")
        print(f"☁️  Cloudiness: {weather['clouds']}%")
        print(f"🕐 Updated: {weather['timestamp']}")
        print(f"{'='*60}\n")
    
    def display_forecast(self, forecast_data):
        """Display weather forecast"""
        if not forecast_data:
            return
        
        print(f"\n{'='*60}")
        print(f"📅 WEATHER FORECAST: {forecast_data['city']}, {forecast_data['country']}")
        print(f"{'='*60}\n")
        
        # Group by day
        current_date = None
        for item in forecast_data['forecast']:
            date = item['datetime'].split()[0]
            time = item['datetime'].split()[1]
            
            if date != current_date:
                print(f"\n📆 {date}")
                print("-" * 60)
                current_date = date
            
            print(f"  {time}: {item['temperature']}°C - {item['description']}")
    
    def get_weather_emoji(self, weather):
        """Get emoji for weather condition"""
        weather_emojis = {
            'Clear': '☀️',
            'Clouds': '☁️',
            'Rain': '🌧️',
            'Drizzle': '🌦️',
            'Thunderstorm': '⛈️',
            'Snow': '❄️',
            'Mist': '🌫️',
            'Fog': '🌫️',
            'Haze': '🌫️'
        }
        return weather_emojis.get(weather, '🌤️')
    
    def save_to_json(self, filename='weather_data.json'):
        """Save weather history to JSON"""
        if not self.weather_history:
            print("❌ No weather data to save!")
            return
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.weather_history, f, indent=2)
            print(f"✅ Saved {len(self.weather_history)} record(s) to {filename}")
        except Exception as e:
            print(f"❌ Error saving data: {e}")
    
    def compare_cities(self, cities):
        """Compare weather across multiple cities"""
        print(f"\n{'='*60}")
        print(f"🌍 WEATHER COMPARISON")
        print(f"{'='*60}\n")
        
        results = []
        for city in cities:
            weather = self.get_current_weather(city)
            if weather:
                results.append(weather)
        
        if not results:
            print("❌ No weather data retrieved!")
            return
        
        # Display comparison
        print(f"{'City':<20} {'Temp':<10} {'Weather':<15} {'Humidity'}")
        print("-" * 60)
        
        for w in results:
            emoji = self.get_weather_emoji(w['weather'])
            print(f"{w['city']:<20} {w['temperature']:>6.1f}°C  {emoji} {w['weather']:<12} {w['humidity']:>3}%")


def main():
    print("🌤️  Weather Data Collector")
    print("="*60)
    
    # Note: Users need to provide their own API key
    api_key = input("\nEnter your OpenWeatherMap API key (or press Enter to skip): ").strip()
    
    if not api_key:
        print("\n⚠️  No API key provided!")
        print("📝 To use this tool, get a free API key from:")
        print("   https://openweathermap.org/api")
        print("\nDemo mode: showing example structure without real data")
        return
    
    collector = WeatherCollector(api_key)
    
    while True:
        print("\n📋 Menu:")
        print("1. Get current weather")
        print("2. Get weather forecast")
        print("3. Compare multiple cities")
        print("4. Save weather history")
        print("5. Exit")
        
        choice = input("\nChoose option (1-5): ").strip()
        
        if choice == '1':
            city = input("Enter city name: ").strip()
            if city:
                weather = collector.get_current_weather(city)
                collector.display_current_weather(weather)
        
        elif choice == '2':
            city = input("Enter city name: ").strip()
            days = input("Number of days (1-5, default 5): ").strip()
            days = int(days) if days.isdigit() and 1 <= int(days) <= 5 else 5
            
            if city:
                forecast = collector.get_forecast(city, days)
                collector.display_forecast(forecast)
        
        elif choice == '3':
            cities_input = input("Enter city names (comma-separated): ").strip()
            cities = [city.strip() for city in cities_input.split(',') if city.strip()]
            
            if cities:
                collector.compare_cities(cities)
        
        elif choice == '4':
            filename = input("Enter filename (default: weather_data.json): ").strip()
            filename = filename if filename else 'weather_data.json'
            collector.save_to_json(filename)
        
        elif choice == '5':
            print("\n👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid option!")


if __name__ == "__main__":
    main()