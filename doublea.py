from playwright.sync_api import sync_playwright
from rich import print
import json, random, time, csv, re, os

# SETTINGS 
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
]

MAX_PRODUCTS = 200
BATCH_SIZE   = 10     # scrape 10 sequentially in one batch 

def fast_delay(a=0.5, b=1.5):
    time.sleep(random.uniform(a, b))

def clean_price(price_text):
    if not price_text:
        return None
    price_text = price_text.replace("Rs.", "").replace(",", "").strip()
    match = re.search(r"(\d+)", price_text)
    return int(match.group(1)) if match else None

def scrape_product(context, url):
    """Scrape product name + price from one product page"""
    p = context.new_page()
    try:
        p.goto(url, timeout=30000, wait_until="domcontentloaded")

        # JSON-LD
        try:
            json_text = p.locator('script[type="application/ld+json"]').nth(0).inner_text()
            data = json.loads(json_text)
        except:
            data = {}

        name = data.get("name") or "Unknown"
        price = None
        offers = data.get("offers")

        if isinstance(offers, dict):
            price = offers.get("price") or offers.get("lowPrice") or offers.get("highPrice")
        elif isinstance(offers, list):
            for offer in offers:
                if "price" in offer:
                    price = offer["price"]
                    break
        if not price:
            price = data.get("price")

        # HTML fallback
        if not price:
            selectors = [
                "span.pdp-price",
                "span.pdp-product-price",
                "span.pdp-price_type_normal",
                ".price",
            ]
            for sel in selectors:
                try:
                    price_text = p.locator(sel).first.inner_text()
                    if price_text and any(ch.isdigit() for ch in price_text):
                        price = price_text.strip()
                        break
                except:
                    continue

        final_price = clean_price(price) if price else "No price found"
        print(f"[green]✔ {name}[/green] → {final_price}")
        return {"name": name, "price": final_price}

    except Exception as e:
        print(f"[red]Failed {url}: {e}[/red]")
        return None
    finally:
        p.close()


# ---------- MAIN ----------
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        headless=False,
        args=["--disable-blink-features=AutomationControlled"]
    )
    context = browser.new_context(
        user_agent=random.choice(USER_AGENTS),
        extra_http_headers={"Accept-Language": "en-US,en;q=0.9"}
    )
    page = context.new_page()
    #enter your url here

    page.goto("https://www.daraz.pk/catalog/?q=handfree", timeout=30000, wait_until="domcontentloaded")
    fast_delay()

    product_count = 0

    # ✅ create new filename each run
    base_name = "mango_products"
    counter = 1
    while os.path.exists(f"{base_name}_{counter}.csv"):
        counter += 1
    filename = f"{base_name}_{counter}.csv"

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "price"])
        writer.writeheader()

        while product_count < MAX_PRODUCTS:
            page.wait_for_selector('a[href*="/products/"]')
            fast_delay()

            urls = []
            links = page.locator('a[href*="/products/"]:has(img[type="product"])').all()
            for link in links:
                url = link.get_attribute("href")
                if url:
                    if url.startswith("//"):
                        url = "https:" + url
                    urls.append(url)

            print(f"[yellow]Found {len(urls)} products on this page[/yellow]")

            # ✅ process in batches (10 at a time sequentially)
            for i in range(0, len(urls), BATCH_SIZE):
                batch = urls[i:i + BATCH_SIZE]

                results = [scrape_product(context, u) for u in batch]

                for r in results:
                    if r:
                        writer.writerow(r)
                        f.flush()
                        product_count += 1
                        print(f"[blue]Saved {product_count} products so far[/blue]")

                    if product_count >= MAX_PRODUCTS:
                        print(f"[cyan]Reached {MAX_PRODUCTS}, saved in {filename}[/cyan]")
                        browser.close()
                        exit()

            # go to next page
            try:
                next_button = page.locator("li.ant-pagination-next button.ant-pagination-item-link")
                if next_button.is_enabled():
                    print("[cyan]Going to next page...[/cyan]")
                    next_button.click()
                    page.wait_for_load_state("domcontentloaded")
                    fast_delay()
                else:
                    print("[red]No more pages available[/red]")
                    break
            except Exception:
                print("[red]Next page button not found[/red]")
                break

    browser.close()
    print(f"[green] Data saved to {filename}[/green]")