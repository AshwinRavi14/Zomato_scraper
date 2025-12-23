import json
import csv
import time
import os
import random
import re
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, ElementClickInterceptedException
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

# --- Configuration ---
POSSIBLE_INPUTS = [
    "erode_hotels.txt",
    os.path.join("WebScrapingData", "erode_hotels.txt"),
    os.path.join("e:\\Zomato Scraper\\WebScrapingData\\erode_hotels.txt")
]
OUTPUT_DIR = "zomato_data"
HOTELS_CSV = os.path.join(OUTPUT_DIR, "hotels.csv")
REVIEWS_CSV = os.path.join(OUTPUT_DIR, "reviews.csv")
MENU_CSV = os.path.join(OUTPUT_DIR, "menu.csv")
FINAL_JSON = os.path.join(OUTPUT_DIR, "final_data.json")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# --- Selenium driver setup ---
def setup_driver():
    options = Options()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(20)
    return driver

# --- Scroll to load all lazy elements ---
def scroll_page(driver, pause=1):
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(3):  # Limit scrolls to 3 iterations
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause + random.random()*1.5)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

# --- Extract menu from JSON state ---
def extract_menu_from_json(json_data):
    menu_items = []
    
    def recursive_search(obj):
        if isinstance(obj, dict):
            if 'name' in obj and 'price' in obj:
                if 'timing' not in obj and 'aggregate_rating' not in obj:
                    menu_items.append({
                        "item": obj['name'],
                        "price": str(obj['price']),
                        "category": obj.get('category_name', 'General')
                    })
            for v in obj.values():
                recursive_search(v)
        elif isinstance(obj, list):
            for i in obj:
                recursive_search(i)
                
    recursive_search(json_data)
    return menu_items

# --- Extract hotel info from page (ROBUST VERSION) ---
def extract_hotel_info(driver):
    """Extract restaurant info using window.__PRELOADED_STATE__ JSON"""
    
    name = "N/A"
    address = "N/A"
    contact = "N/A"
    dining_rating = "N/A"
    delivery_rating = "N/A"
    
    try:
        html = driver.page_source
        match = re.search(r'window\.__PRELOADED_STATE__\s*=\s*JSON\.parse\((.*)\);', html, re.DOTALL)
        if match:
            json_inner = match.group(1)
            first_pass = json.loads(json_inner)
            state_json = json.loads(first_pass) if isinstance(first_pass, str) else first_pass
            
            # Navigate JSON to find restaurant info
            pages = state_json.get('pages', {})
            for page_key, page_data in pages.items():
                if isinstance(page_data, dict):
                    sections = page_data.get('sections', {})
                    for section_key, section_data in sections.items():
                        if isinstance(section_data, dict):
                            res_info = section_data.get('resInfo', {}) or section_data.get('info', {})
                            if res_info and isinstance(res_info, dict):
                                name = res_info.get('name', name)
                                
                                # Address
                                addr_obj = res_info.get('address', {})
                                if isinstance(addr_obj, dict):
                                    address = addr_obj.get('address', address)
                                elif isinstance(addr_obj, str):
                                    address = addr_obj
                                
                                # Contact
                                contact_obj = res_info.get('contact', {})
                                if isinstance(contact_obj, dict):
                                    contact = contact_obj.get('phoneNumber', contact) or contact_obj.get('phone', contact)
                                elif isinstance(contact_obj, str):
                                    contact = contact_obj
                                
                                # Ratings
                                rating_obj = res_info.get('rating', {})
                                if isinstance(rating_obj, dict):
                                    dining_obj = rating_obj.get('dining', {})
                                    delivery_obj = rating_obj.get('delivery', {})
                                    if isinstance(dining_obj, dict):
                                        dining_rating = str(dining_obj.get('rating', dining_rating))
                                    if isinstance(delivery_obj, dict):
                                        delivery_rating = str(delivery_obj.get('rating', delivery_rating))
                                
                                if name != "N/A":
                                    break
                    if name != "N/A":
                        break
    except Exception as e:
        print(f"    JSON extraction warning: {e}")
    
    # Fallback to H1 for name
    if name == "N/A":
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        h1 = soup.find('h1')
        if h1:
            name = h1.text.strip()
    
    return {
        "hotel_name": name,
        "address": address,
        "contact": contact,
        "ratings": {
            "dining": dining_rating,
            "delivery": delivery_rating
        }
    }

# --- Main scraper ---
def run_scraper():
    # Find input file
    input_file = None
    for path in POSSIBLE_INPUTS:
        if os.path.exists(path):
            input_file = path
            break
            
    if not input_file:
        print(f"Error: Could not find 'erode_hotels.txt'")
        return
    
    driver = setup_driver()
    
    print("Opening Zomato for Login...")
    driver.get("https://www.zomato.com")
    print("Please manually log in to Zomato in the browser window.")
    input("After logging in, press Enter to continue...")
    
    print("Setting location to Erode...")
    driver.get("https://www.zomato.com/erode")
    time.sleep(3)
    print("Location set. Starting scraper...")

    all_data = []

    # Initialize CSVs
    with open(HOTELS_CSV, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(['url','hotel_name','address','contact','dining_rating','delivery_rating'])
    with open(REVIEWS_CSV, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(['hotel_name','user_name','rating','date','review_text','hotel_url'])
    with open(MENU_CSV, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(['hotel_name','item','price','category','hotel_url'])

    with open(input_file, 'r', encoding='utf-8') as f:
        urls = [line.strip() for line in f if line.strip()]

    for idx, raw_url in enumerate(urls, start=1):
        # Clean URL
        url = raw_url.strip()
        if url.endswith('/order'):
            url = url[:-6]
        
        print(f"[{idx}/{len(urls)}] Processing {url}")
        try:
            driver.get(url)
        except Exception as e:
            print(f"  Skipping malformed URL: {e}")
            continue
            
        scroll_page(driver)
        
        try:
            hotel_info = extract_hotel_info(driver)

            # Extract menu
            menu_items = []
            try:
                html = driver.page_source
                match = re.search(r'window\.__PRELOADED_STATE__\s*=\s*JSON\.parse\((.*)\);', html)
                if match:
                    json_inner = match.group(1)
                    first_pass = json.loads(json_inner)
                    state_json = json.loads(first_pass) if isinstance(first_pass, str) else first_pass
                    menu_items = extract_menu_from_json(state_json)
            except Exception as e:
                print(f"    Menu extraction warning: {e}")
            
            # Write menu CSV
            with open(MENU_CSV, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                for item in menu_items:
                    w.writerow([hotel_info['hotel_name'], item['item'], item['price'], item['category'], url])

            reviews = []

            # Write hotel CSV
            with open(HOTELS_CSV, 'a', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow([url, hotel_info['hotel_name'], hotel_info['address'], hotel_info['contact'], hotel_info['ratings']['dining'], hotel_info['ratings']['delivery']])
            
            data_obj = {
                "url": url,
                "restaurant": hotel_info,
                "reviews": reviews,
                "menu": menu_items
            }
            all_data.append(data_obj)

            # Validation checkpoint
            if idx == 2:
                print("\n--- VALIDATION CHECKPOINT (First 2 Items) ---")
                print(json.dumps(data_obj, indent=2))
                print("---------------------------------------------")
                user_choice = input("Inspect the data above. Proceed with the rest? (y/n): ").strip().lower()
                if user_choice != 'y':
                    print("Validation rejected. Stopping.")
                    break
                print("Validation accepted. Resuming full scrape...")

        except Exception as e:
            print(f"Error processing {url}: {e}")
            continue
        
        time.sleep(random.uniform(2, 4))

    # Write final JSON
    with open(FINAL_JSON, 'w', encoding='utf-8') as f:
        json.dump({"metadata": {"count": len(all_data)}, "hotels": all_data}, f, indent=2, ensure_ascii=False)

    driver.quit()
    print(f"Scraping complete. CSVs and JSON saved in '{OUTPUT_DIR}'.")

if __name__ == "__main__":
    run_scraper()
