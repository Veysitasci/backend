import requests
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class GoogleBooksAPI:
    """Google Books API ile kitap bilgilerini çekme servisi"""
    
    BASE_URL = "https://www.googleapis.com/books/v1/volumes"
    
    @staticmethod
    def search_book(query: str, max_results: int = 5, max_retries: int = 2) -> Optional[Dict]:
        """
        Google Books API ile kitap ara
        Args:
            query: Arama sorgusu (kitap adı, yazar adı vb.)
            max_results: Maksimum sonuç sayısı
            max_retries: Maksimum deneme sayısı (rate limit için)
        Returns:
            İlk kitap bilgileri veya None
        """
        for attempt in range(max_retries + 1):
            try:
                params = {
                    'q': query,
                    'maxResults': max_results,
                    'langRestrict': 'tr',
                    'printType': 'books'
                }

                logger.info(f"[GoogleBooks] Searching for: {query} (attempt {attempt + 1}/{max_retries + 1})")
                response = requests.get(GoogleBooksAPI.BASE_URL, params=params, timeout=10)

                # Rate limit hatası için retry
                if response.status_code == 429:
                    if attempt < max_retries:
                        wait_time = (attempt + 1) * 2  # 2s, 4s, 6s
                        logger.warning(f"[GoogleBooks] Rate limit hit, waiting {wait_time}s before retry")
                        import time
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"[GoogleBooks] Rate limit hit, max retries exceeded")
                        return None

                response.raise_for_status()

                data = response.json()

                if data.get('totalItems', 0) > 0 and data.get('items'):
                    first_book = data['items'][0]
                    volume_info = first_book.get('volumeInfo', {})

                    # Kitap bilgilerini çıkar
                    book_info = {
                        'title': volume_info.get('title', ''),
                        'authors': volume_info.get('authors', []),
                        'publisher': volume_info.get('publisher', ''),
                        'publishedDate': volume_info.get('publishedDate', ''),
                        'description': volume_info.get('description', ''),
                        'categories': volume_info.get('categories', []),
                        'pageCount': volume_info.get('pageCount', 0),
                        'language': volume_info.get('language', 'tr'),
                        'imageLinks': volume_info.get('imageLinks', {})
                    }

                    logger.info(f"[GoogleBooks] Found book: {book_info['title']}")
                    return book_info
                else:
                    logger.info(f"[GoogleBooks] No results found for: {query}")
                    return None

            except requests.exceptions.RequestException as e:
                if attempt < max_retries and response.status_code == 429:
                    continue
                logger.error(f"[GoogleBooks] API request error: {e}")
                return None
            except Exception as e:
                logger.error(f"[GoogleBooks] Unexpected error: {e}")
                return None

        return None
    
    @staticmethod
    def search_by_title(title: str) -> Optional[Dict]:
        """Kitap adına göre ara"""
        return GoogleBooksAPI.search_book(title)
    
    @staticmethod
    def search_by_title_and_author(title: str, author: str) -> Optional[Dict]:
        """Kitap adı ve yazar adına göre ara"""
        query = f"{title} {author}"
        return GoogleBooksAPI.search_book(query)
