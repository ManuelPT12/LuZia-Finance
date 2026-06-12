from dataclasses import dataclass


@dataclass
class FeedbackEntry:
    id: int
    created_at: str
    rating: str  # "like" | "dislike"
    message_type: str
    message_excerpt: str
    reason: str
    comment: str
    message_key: str = ""
