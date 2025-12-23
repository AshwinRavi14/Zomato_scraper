import json
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def scrape_zomato_visible():
    order_url = "https://www.zomato.com/erode/kongu-parota-stall-asokapuram/order"
    reviews_url = "https://www.zomato.com/erode/kongu-parota-stall-asokapuram/reviews"
    
    options = Options()
    # NOT using headless mode - this is key!
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # Bypass webdriver detection
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        '''
    })
    
    final_data = {}
    
    try:
        # --- PART 1: ORDER PAGE ---
        print(f"Navigating to: {order_url}")
        driver.get(order_url)
        time.sleep(7)  # Longer wait for page load
        
        # Try to close mobile app overlay if present
        try:
            print("Looking for overlay to close...")
            # Look for close button or click outside overlay
            driver.execute_script("""
                const overlays = document.querySelectorAll('[class*="modal"], [class*="overlay"]');
                overlays.forEach(el => {
                    if (el.textContent.includes('mobile app')) {
                        el.style.display = 'none';
                    }
                });
            """)
            time.sleep(2)
        except:
            pass
        
        # Scroll to load all content
        print("Scrolling to load items...")
        for i in range(12):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
        
        # Extract restaurant info
        info = {}
        try:
            info["name"] = driver.find_element(By.XPATH, '//h1[contains(@class, "fwzNdh")]').text.strip()
            info["cuisine"] = [el.text.strip() for el in driver.find_elements(By.XPATH, '//section[contains(@class,"sc-fQejPQ")]//div[contains(@class,"sc-gVyKpa")]//a')]
            info["address"] = driver.find_element(By.XPATH, '//section[contains(@class,"sc-fQejPQ")]//div[contains(@class,"sc-clNaTc")]').text.strip()
            info["rating"] = driver.find_element(By.XPATH, '//*[contains(@class,"sc-1q7bklc-1") and contains(@class,"cILgox")]').text.strip()
            info["rating_count"] = driver.find_element(By.XPATH, '//*[contains(@class,"sc-1q7bklc-8") and contains(@class,"kEgyiI")]').text.strip()
            info["phone_number"] = driver.find_element(By.XPATH, '//*[contains(@class,"sc-bFADNz") and contains(@class,"leEVAg")]').text.strip()
        except Exception as e:
            print(f"Error extracting info: {e}")
        
        final_data["restaurant_info"] = info
        
        # Extract menu items
        print("\nExtracting menu items with prices...")
        menu_items = []
        
        # Strategy: Get ALL price elements first
        all_price_elements = driver.find_elements(By.XPATH, '//span[contains(@class, "sc-17hyc2s-1") and contains(@class, "cCiQWA")]')
        print(f"Found {len(all_price_elements)} price elements globally")
        
        # Get ALL name elements
        name_elements = driver.find_elements(By.XPATH, '//h4[contains(@class, "sc-cdQEHs")]')
        print(f"Found {len(name_elements)} food item names")
        
        # Extract each item with its price
        for idx, name_el in enumerate(name_elements):
            try:
                name_text = name_el.text.strip()
                if not name_text:
                    continue
                
                item = {
                    "food_item_name": name_text,
                    "food_description": "",
                    "food_price": ""
                }
                
                # Get description
                try:
                    row = name_el.find_element(By.XPATH, "./../../..")
                    desc_el = row.find_element(By.XPATH, ".//p[contains(@class, 'sc-fuzEkO')]")
                    item["food_description"] = desc_el.text.strip()
                except:
                    pass
                
                # Get price - try multiple strategies
                found_price = False
                
                # Strategy 1: Sibling approach
                try:
                    price_el = name_el.find_element(By.XPATH, "./following-sibling::div//span[contains(@class, 'sc-17hyc2s-1') and contains(@class, 'cCiQWA')]")
                    price = price_el.get_attribute("textContent") or price_el.text
                    if price:
                        item["food_price"] = price.strip()
                        found_price = True
                        print(f"  ✓ [{idx+1}] {name_text[:35]:.<35} {item['food_price']}")
                except:
                    pass
                
                # Strategy 2: Parent container approach
                if not found_price:
                    try:
                        # Try grandparent
                        row = name_el.find_element(By.XPATH, "./../..")
                        price_el = row.find_element(By.XPATH, ".//span[contains(@class, 'sc-17hyc2s-1') and contains(@class, 'cCiQWA')]")
                        price = price_el.get_attribute("textContent") or price_el.text
                        if price:
                            item["food_price"] = price.strip()
                            found_price = True
                            print(f"  ✓ [{idx+1}] {name_text[:35]:.<35} {item['food_price']}")
                    except:
                        pass
                
                # Strategy 3: Try great-grandparent
                if not found_price:
                    try:
                        row = name_el.find_element(By.XPATH, "./../../..")
                        price_el = row.find_element(By.XPATH, ".//span[contains(@class, 'sc-17hyc2s-1') and contains(@class, 'cCiQWA')]")
                        price = price_el.get_attribute("textContent") or price_el.text
                        if price:
                            item["food_price"] = price.strip()
                            found_price = True
                            print(f"  ✓ [{idx+1}] {name_text[:35]:.<35} {item['food_price']}")
                    except:
                        pass
                
                if not found_price:
                    print(f"  ✗ [{idx+1}] {name_text[:35]:.<35} (no price)")
                
                menu_items.append(item)
                
            except Exception as e:
                print(f"  ! Error processing item {idx+1}: {e}")
        
        final_data["food_items"] = menu_items
        
        # --- PART 2: REVIEWS ---
        print(f"\nNavigating to reviews...")
        driver.get(reviews_url)
        time.sleep(5)
        
        for _ in range(5):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
        
        reviews = []
        r_names = [el.text.strip() for el in driver.find_elements(By.XPATH, '//p[contains(@class, "dCAQIv")]')]
        r_comments_els = driver.find_elements(By.XPATH, '//p[contains(@class, "hreYiP")]')
        if not r_comments_els:
            r_comments_els = driver.find_elements(By.XPATH, '//p[contains(@class, "sc-hfLElm")]')
        r_comments = [el.text.strip() for el in r_comments_els if el.text.strip()]
        r_ratings_els = driver.find_elements(By.XPATH, '//div[contains(@class, "XPLrh")]/div/div')
        if not r_ratings_els:
            r_ratings_els = driver.find_elements(By.XPATH, '//div[contains(@class, "XPLrh")]')
        r_ratings = [el.text.split('\n')[0].strip() for el in r_ratings_els if el.text.strip()]
        
        min_len = min(len(r_names), len(r_comments), len(r_ratings))
        for i in range(min_len):
            reviews.append({
                "reviewer_name": r_names[i],
                "reviewer_command": r_comments[i],
                "review_rating_star": r_ratings[i]
            })
        
        final_data["reviews"] = reviews
        
        # Save
        with open("zomato_data.json", "w", encoding="utf-8") as f:
            json.dump(final_data, f, indent=4, ensure_ascii=False)
        
        print(f"\n{'='*60}")
        print(f"✓ Data saved successfully!")
        print(f"{'='*60}")
        print(f"  Restaurant: {info.get('name', 'N/A')}")
        print(f"  Menu items: {len(menu_items)}")
        print(f"  Items with prices: {sum(1 for item in menu_items if item['food_price'])}")
        print(f"  Reviews: {len(reviews)}")
        print(f"{'='*60}")
        
    except Exception as e:
        print(f"\n❌ Critical error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\nPress Enter to close browser...")
        input()
        driver.quit()

if __name__ == "__main__":
    scrape_zomato_visible()
