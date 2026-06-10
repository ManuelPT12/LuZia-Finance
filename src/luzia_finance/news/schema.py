from dataclasses import dataclass


@dataclass
class NewsArticle:
    title: str
    publisher: str
    link: str
    published_at: str  # YYYY-MM-DD
    summary: str = ""
