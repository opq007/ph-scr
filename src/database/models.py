"""
Data models for the phone number scraper.

Defines data classes for PhoneNumber and SMSMessage with
validation and conversion methods.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class SMSMessage:
    """Represents a single SMS message."""
    source: str
    time: datetime
    content: Optional[str] = None

    def __lt__(self, other) -> bool:
        """Compare messages by time for sorting."""
        return self.time < other.time

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'source': self.source,
            'time': self.time.isoformat(),
            'content': self.content
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SMSMessage':
        """Create instance from dictionary."""
        time_value = data['time']
        if isinstance(time_value, str):
            time_value = datetime.fromisoformat(time_value)
        return cls(
            source=data['source'],
            time=time_value,
            content=data.get('content')
        )


@dataclass
class PhoneNumber:
    """Represents a phone number with its metadata."""
    country: str
    phone_number: str
    detail_url: str
    sms_count: int
    is_qualified: bool
    collected_at: datetime
    updated_at: datetime
    id: Optional[int] = None

    def __post_init__(self):
        """Validate fields after initialization."""
        if self.sms_count < 0:
            raise ValueError(f"sms_count must be >= 0, got {self.sms_count}")
        if not self.country:
            raise ValueError("country cannot be empty")
        if not self.phone_number:
            raise ValueError("phone_number cannot be empty")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'country': self.country,
            'phone_number': self.phone_number,
            'detail_url': self.detail_url,
            'sms_count': self.sms_count,
            'is_qualified': self.is_qualified,
            'collected_at': self.collected_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PhoneNumber':
        """Create instance from dictionary."""
        # Convert datetime strings to datetime objects
        for field in ['collected_at', 'updated_at']:
            if field in data and isinstance(data[field], str):
                data[field] = datetime.fromisoformat(data[field])

        return cls(
            country=data['country'],
            phone_number=data['phone_number'],
            detail_url=data['detail_url'],
            sms_count=data['sms_count'],
            is_qualified=data['is_qualified'],
            collected_at=data['collected_at'],
            updated_at=data['updated_at'],
            id=data.get('id')
        )

    def update_timestamp(self) -> None:
        """Update the updated_at timestamp to current time."""
        self.updated_at = datetime.utcnow()