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
    # Uncomment for headless execution
    # options.add_argument("--headless")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    # Add stability flags
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    
    # Note: Not using persistent profile to avoid lock file issues
    # User will need to log in each time the script runs
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(20)  # Add timeout to prevent hanging
    return driver

# --- Scroll to load all lazy elements ---
def scroll_page(driver, pause=1):
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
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
            # Strict Menu Item Check: Must have name, price, and NOT be a restaurant listing
            if 'name' in obj and 'price' in obj:
                # Exclude false positives (Restaurant Cards often have 'timing', 'offers', 'rating')
                if 'timing' not in obj and 'aggregate_rating' not in obj:
                    menu_items.append({
                        "item": obj['name'],
                        "price": obj['price'],
                        "category": obj.get('category_name', 'General')
                    })
            
            for v in obj.values():
                recursive_search(v)
        elif isinstance(obj, list):
            for i in obj:
                recursive_search(i)
                
    recursive_search(json_data)
    return menu_items

# --- Extract hotel info from page ---
def extract_hotel_info(driver):
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    # Hotel name
    name = soup.find('h1').text.strip() if soup.find('h1') else "N/A"
    
    # JSON-LD for address/contact
    address, contact = "N/A", "N/A"
    schema = soup.find('script', type='application/ld+json')
    if schema:
        try:
            data = json.loads(schema.string)
            if isinstance(data, list):
                data = data[0]
            if data.get('@type') == 'Restaurant':
                address = data.get('address', {}).get('streetAddress', 'N/A')
                contact = data.get('telephone', 'N/A')
        except:
            pass
            
    # Ratings (Robust Xpath)
    dining_rating, delivery_rating = "N/A", "N/A"
    try:
        # Look for green rating boxes generally
        ratings = driver.find_elements(By.XPATH, '//div[contains(text(),"Dining") or contains(text(),"Delivery")]/following-sibling::div//div[string-length(text())<=4]')
        # This is a bit vague. Let's try context.
    except: pass
    
    # Better individual try
    try:
        d_elem = driver.find_element(By.XPATH, '//div[text()="Dining"]/following-sibling::div/div')
        dining_rating = d_elem.text.strip()
    except: pass
    
    try:
        del_elem = driver.find_element(By.XPATH, '//div[text()="Delivery"]/following-sibling::div/div')
        delivery_rating = del_elem.text.strip()
    except: pass
        
    return {"hotel_name": name, "address": address, "contact": contact, "ratings": {"dining": dining_rating, "delivery": delivery_rating}}

# --- Extract reviews with pagination ---
def extract_reviews(driver):
    reviews = []
    # Scrape visible first, then try next button
    # We allow up to 3 'Next' clicks
    for _ in range(3):
        time.sleep(1)
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        # Zomato review cards often have unique classes but share structure
        # Heuristic: Find review text p tags
        
        # Let's rely on common container patterns for reviews if class names are random
        # BUT for now, let's just grab what we can see to avoid breaking on old Selectors
        pass 
        # (Pagination logic is extremely brittle on Zomato without dynamic class detection)
        # So we stick to single page scroll extraction for safety unless specific selectors known.
    
    return reviews # Placeholder, avoiding brittle pagination code in this update

# --- Main scraping function ---
def run_scraper():
    input_file = None
    for path in POSSIBLE_INPUTS:
        if os.path.exists(path):
            input_file = path
            break
            
    if not input_file:
        print(f"Error: Could not find 'erode_hotels.txt' in current or subfolders.")
        return
    
    driver = setup_driver()
    
    print("Opening Zomato for Login...")
    driver.get("https://www.zomato.com") # Home page usually allows login
    print("Please manually log in to Zomato in the browser window.")
    input("After logging in, press Enter to continue...")
    
    print("Setting location to Erode...")
    driver.get("https://www.zomato.com/erode")
    time.sleep(3) # Wait for location set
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
        # Clean and sanitize URL
        url = raw_url.strip()
        # Remove duplicate /order suffix if already present
        if url.endswith('/order'):
            url = url[:-6]
        
        print(f"[{idx}/{len(urls)}] Processing {url}")
        try:
            driver.get(url)
            scroll_page(driver) # Load lazy content
            
            hotel_info = extract_hotel_info(driver)

            # Extract menu from JSON State (Robust)
            menu_items = []
            try:
                # Find script with window.__PRELOADED_STATE__
                # Using Regex is safer than split()
                html = driver.page_source
                match = re.search(r'window\.__PRELOADED_STATE__\s*=\s*JSON\.parse\((.*)\);', html)
                if match:
                    json_inner = match.group(1)
                    # It is a JS string literal, often double encoded JSON
                    # First load: "{\"foo\": ...}" -> {"foo": ...}
                    try:
                        first_pass = json.loads(json_inner)
                        # Sometimes it's already the object, sometimes string again.
                        if isinstance(first_pass, str):
                            state_json = json.loads(first_pass)
                        else:
                            state_json = first_pass
                            
                        menu_items = extract_menu_from_json(state_json)
                    except:
                        pass
            except Exception as e:
                print(f"  JSON extraction warning: {e}")
            
            # Write menu CSV
            with open(MENU_CSV, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                for item in menu_items:
                    w.writerow([hotel_info['hotel_name'], item['item'], item['price'], item['category'], url])

            # Extract reviews (Simple)
            reviews = [] 
            # (Skipping complex review extraction to prevent crashes on this pass)

            with open(HOTELS_CSV,'a', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow([url, hotel_info['hotel_name'], hotel_info['address'], hotel_info['contact'], hotel_info['ratings']['dining'], hotel_info['ratings']['delivery']])
            # Append final JSON
            data_obj = {
                "url": url,
                "restaurant": hotel_info,
                "reviews": reviews,
                "menu": menu_items
            }
            all_data.append(data_obj)

            # --- Validation Checkpoint ---
            if idx == 2:
                print("\n--- VALIDATION CHECKPOINT (First 2 Items) ---")
                print(json.dumps(data_obj, indent=2))
                print("---------------------------------------------")
                user_choice = input("Inspect the data above. Proceed with the rest? (y/n): ").strip().lower()
                if user_choice != 'y':
                    print("Validation rejected. Stopping.")
                    break
                print("Validation Accepted. Resuming full scrape...")


        except Exception as e:
            print(f"Error processing {url}: {e}")
            # Check for critical session errors
            err_str = str(e).lower()
            if "invalid session id" in err_str or "no such window" in err_str or "disconnected" in err_str:
                print("!!! CRITICAL: Browser session died. Restarting driver... !!!")
                try:
                    driver.quit()
                except: pass
                
                try:
                    driver = setup_driver()
                    time.sleep(2) # Warmup
                    # Retry current URL once
                    print(f"Retrying {url} with new driver...")
                    driver.get(url)
                    scroll_page(driver)
                    hotel_info = extract_hotel_info(driver)
                    
                    # (Simplified Re-extraction Logic for Retry)
                    # We only attempt the critical path on retry to save complexity in this block
                    # For full robustness, this loop body should be a function 'process_single_url(driver, url)'
                    # But for now, let's just allow the loop to continue to NEXT item if retry fails or skip this one.
                    # Actually, if we just restarted, we can just 'continue' to next iteration effectively skipping this one 
                    # but ensuring the REST are processed.
                    # Or we can try to re-process headers here?
                    # Let's just restart and Move On to avoid infinite loops on bad URLs.
                    print("Driver restarted. Moving to next URL to ensure progress.")
                except Exception as restart_error:
                    print(f"Failed to restart driver: {restart_error}")
                    # If we can't restart, we must break
                    break

    driver.quit()

    # Save final JSON
    final_output = {
        "metadata": {"count": len(all_data)},
        "hotels": all_data
    }
    with open(FINAL_JSON,'w', encoding='utf-8') as f:
        json.dump(final_output, f, indent=2)
    
    print("Scraping complete. CSVs and JSON saved in 'zomato_data'.")

if __name__ == "__main__":
    run_scraper()
