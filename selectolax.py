import httpx
from selectolax.parser import HTMLParser
import time

def get_html(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
    }
    response = httpx.get(url, headers=headers, follow_redirects=True, timeout=10)
    return HTMLParser(response.text)

def extract_text(node, selector):
    el = node.css_first(selector)
    return el.text(strip=True) if el else None

def parse_page(html):
    products = []
    for product in html.css('ol.row li'):
        link_el = product.css_first('h3 a')
        name = link_el.attributes.get("title") if link_el else None
        price = extract_text(product, 'p.price_color')
        link = link_el.attributes['href'] if link_el else None

        products.append({
            "name": name,
            "price": price,
            "link": link
        })
    return products

def main():
    base_url = "https://books.toscrape.com/catalogue/page-{}.html"
    all_products = []

    for page in range(1, 6):  # scrape first 5 pages
        url = base_url.format(page)
        print(f"\n--- Scraping {url} ---")
        html = get_html(url)
        products = parse_page(html)
        all_products.extend(products)
        time.sleep(1)  # be polite

    # ✅ now we have all products in one list
    print(f"\nTotal products scraped: {len(all_products)}")
    for p in all_products[:5]:  # show first 5 only
        print(p)

if __name__ == "__main__":
    main()
