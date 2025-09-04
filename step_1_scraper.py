import requests
import json
import os
from typing import List, TypedDict, Optional
import time
import logging
from urllib.parse import urljoin


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Type definitions for API responses
class RawServiceData(TypedDict, total=False):
    """Type definition for raw service data from FIM API"""
    redaktion_id: str
    leistung_id: str
    title: str
    leistungsbezeichnung: Optional[str]
    leistungsbezeichnung_2: Optional[str]
    freigabestatus_katalog: Optional[int]
    freigabestatus_bibliothek: Optional[int]
    leistungsschluessel: str
    typisierung: list[str]
    rechtsgrundlagen: Optional[str]


class ServiceMetadata(TypedDict):
    """Type definition for service metadata in JSON export"""
    total_services: int
    export_timestamp: str
    source: str

class RawServicesExport(TypedDict):
    """Type definition for the complete raw services JSON export"""
    metadata: ServiceMetadata
    services: List[RawServiceData]


def export_to_json(items: List[RawServiceData], filename: str):
    """Export the raw services list from API to JSON file"""
    export_data = {
        'metadata': {
            'total_items': len(items),
            'export_timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'source': 'FIM API'
        },
        'items': items
    }

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)

    logger.info(f"Raw list exported to {filename}")


def load_raw_services_from_json(filename: str):
    """Load the raw services list from JSON file if it exists"""
    if not os.path.exists(filename):
        logger.info(f"Raw services file {filename} not found locally")
        return None

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)

        services = data.get('items', [])
        metadata = data.get('metadata', {})

        logger.info(f"Loaded {len(services)} services from {filename}")
        if 'export_timestamp' in metadata:
            logger.info(f"Data was exported on: {metadata['export_timestamp']}")

        return services
    except Exception as e:
        logger.error(f"Error loading raw services from {filename}: {e}")
        return None


class FIMScraper:
    """Scraper for the German FIM API to extract legislation-service mappings"""
    
    def __init__(self, base_url: str = "https://fimportal.de", wait_between: float = 1.0):
        self.base_url = base_url
        self.rate_limit = wait_between  # seconds between requests
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'DigitalService/FIM-Scraper/0.1 (digitalcheck@digitalservice.bund.de; research purposes)',
            'Accept': 'application/json'
        })
    
    def _make_request(self, endpoint: str, params: dict = None) -> dict:
        """Make a rate-limited API request"""
        url = urljoin(self.base_url, endpoint)
        
        try:
            time.sleep(self.rate_limit)  # Rate limiting
            response = self.session.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Request failed for {url}: {e}")
            return {}
    
    def fetch_items(self, endpoint: str) -> List[RawServiceData]:
        """Fetch the list of all services from the API"""
        logger.info(f"Fetching {endpoint}")
        
        items = []
        page = 0
        per_page = 200
        
        while True:
            params = {
                'offset': page * per_page,
                'limit': per_page
            }
            
            data = self._make_request(endpoint, params)
            
            if not data or 'items' not in data:
                break
                
            batch = data['items']
            if not batch:
                break
                
            items.extend(batch)
            logger.info(f"Fetched page {page}, total items: {len(items)}")
            
            page += 1
            
            # Break if we've got all results
            if len(batch) < per_page:
                break
        
        logger.info(f"Total items fetched: {len(items)}")
        return items
    
    
    def fetch_services_with_cache(self) -> List[RawServiceData]:
        # Try to load services from cached JSON file first
        services_list: Optional[List[RawServiceData]] = load_raw_services_from_json("data/raw_services_list.json")
        
        # If no cached data, fetch from API
        if services_list is None:
            logger.info("Starting FIM API scraping...")
            services_list = self.fetch_items('/api/v0/services')
            # Save raw services list to JSON for future use
            export_to_json(services_list, "data/raw_services_list.json")
        return services_list

    def fetch_processes(self):
        processes_list: Optional[List] = self.fetch_items('/api/v0/processes')
        export_to_json(processes_list, "data/raw_processes_list.json")



# Usage example
def main():
    """Main execution function"""
    scraper = FIMScraper(
        base_url="https://fimportal.de/api/",
        wait_between=0.5  # 500ms between requests
    )
    
    try:
        # scraper.fetch_services_with_cache()
        scraper.fetch_processes()
    except Exception as e:
        logger.error(f"Scraping failed: {e}")

if __name__ == "__main__":
    main()