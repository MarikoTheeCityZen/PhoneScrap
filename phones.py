from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException,TimeoutException
import numpy as np
import pandas as pd
from typing import List,Dict
from time import sleep

base_url="https://avechi.co.ke/product-category/smartphones/"



def setup_driver()->webdriver.Chrome:
    options=Options()
    options.add_argument("--disable-notifications")
    #options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36")
    driver=webdriver.Chrome(options=options)
    #driver.set_page_load_timeout(30)
    return driver

def get_product_links(driver:webdriver.Chrome)->List[str]:
    wait=WebDriverWait(driver,15)
    links=[]
    while True:
        for attempt in range(3):
            try:
                wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR,".products.woogridrev .product")))
                #print(f"Products loaded successfully on attempt {attempt+1}.")
                break
            except TimeoutException:
                print(f"Attempt {attempt+1}: Products not loaded yet. Retrying...")
                driver.refresh()
                sleep(5)  # Wait before retrying
        else:
            print("Failed to load products after 3 attempts. Stopping pagination.")
            break
        products=driver.find_elements(By.CSS_SELECTOR,".products.woogridrev .product")
        links.extend([product.find_element(By.CSS_SELECTOR,".digititlearea.wordbreak a").get_attribute("href") for product in products])
        try:
            nav=driver.find_element(By.CLASS_NAME,"woocommerce-pagination")
            next_page=nav.find_element(By.TAG_NAME,"ul").find_element(By.CSS_SELECTOR,'.next.page-numbers')
        except NoSuchElementException:
            print("No more pages to navigate.")
            break
        for attempt in range(3):
            try:
                driver.execute_script("arguments[0].scrollIntoView();", next_page)
                next_page.click()
                print(f'Clicked next page button successfully on attempt {attempt+1}.')
                sleep(3)  # Wait for the next page to load
                break # Exit the retry loop if click is successful
            except Exception as e:
                print(f"Click attempt {attempt+1} failed. Retrying... Error: {e}")
        else:
            print("Failed to click the next page button after 3 attempts. Stopping pagination.")
            break
        
    return list(set(links))


def extract_product_details(driver:webdriver.Chrome, url:str)->Dict[str,str]:
    driver.get(url)
    sleep(4)  # Wait for the page to load
    wait=WebDriverWait(driver,15)
    product_details={}
    name=wait.until(EC.presence_of_element_located((By.CSS_SELECTOR,".summary.entry-summary .re_wooinner_title_compact .product_title"))).get_attribute("innerText")
    try:
        prices=driver.find_elements(By.CSS_SELECTOR,".woo-price-area .price .woocommerce-Price-amount")
        if len(prices)>1:
            original=prices[0].get_attribute("innerText")
            current=prices[-1].get_attribute("innerText")
        elif len(prices)==1:
            original=np.nan
            current=prices[0].get_attribute("innerText")
        else:
            original=np.nan
            current=np.nan
    except NoSuchElementException:
        original=np.nan
        current=np.nan
    product_details['name']=name
    product_details['current_price']=current
    product_details['original_price']=original
    try:
        table=wait.until(EC.presence_of_element_located((By.CSS_SELECTOR,".wp-block-table")))
        rows=table.find_elements(By.TAG_NAME,'tr')
        for row in rows:
            elements=row.find_elements(By.TAG_NAME,'td')
            if len(elements)>=2:
                desc=elements[0].get_attribute("innerText").lower()
                value=elements[-1].get_attribute("innerText")
                product_details[desc]=value
    except TimeoutException:
        print(f"Specifications table not found for {name}. Skipping specifications.")
    return product_details


def run_scraper():
    try:
        driver=setup_driver()
        driver.get(base_url)
        #sleep(5)  # Wait for the page to load
        product_links=get_product_links(driver)
        print(f"Found {len(product_links)} product links.")
        specs=[]
        for link in product_links[:100]:  # Limit to first 100 products for testing
            for attempt in range(2):
                try:
                    details=extract_product_details(driver, link)
                    #sleep(2)  # Be polite and avoid overwhelming the server
                    specs.append(details)
                    print(f"Successfully extracted details from {link}")
                    break
                except Exception as e:
                    print(f"Error extracting details from {link} on attempt {attempt+1}: {e}")
                    #sleep(5)  # Wait before retrying
            else:
                print(f"Failed to extract details from {link} after 2 attempts. Skipping this product.")
                
        df=pd.DataFrame(specs)
        df.drop_duplicates(inplace=True)
        print(f"There were {df.duplicated().sum()} duplicate entries which have been removed.")
        df.to_csv("avechi_smartphones.csv", index=False)
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:  
        driver.quit()

if __name__ == "__main__":
    run_scraper()
