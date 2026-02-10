"""
Phone number quality filter.

Implements filtering logic based on SMS count, recent activity,
and source diversity.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple
from ..database.models import SMSMessage
from ..utils.logger import get_logger
from ..utils.exceptions import ValidationError, FilterError

logger = get_logger(__name__)


class PhoneNumberFilter:
    """Filter for qualifying phone numbers based on business rules."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the phone number filter.

        Args:
            config: Configuration dictionary with filter settings

        Config keys:
            - sms_min_count: Minimum SMS count (exclusive)
            - sms_max_count: Maximum SMS count (exclusive)
            - recent_minutes: Time window for recent activity
            - max_telegram_ratio: Maximum ratio of Telegram sources (0-1)
        """
        self.config = config
        self.sms_min_count = config.get('sms_min_count', 3)
        self.sms_max_count = config.get('sms_max_count', 500)
        self.recent_minutes = config.get('recent_minutes', 30)
        self.max_telegram_ratio = config.get('max_telegram_ratio', 1.0)

        self._validate_config()

        logger.info(
            f"PhoneNumberFilter initialized: "
            f"sms_count_range=({self.sms_min_count}, {self.sms_max_count}), "
            f"recent_window={self.recent_minutes}min"
        )

    def _validate_config(self):
        """Validate configuration parameters."""
        if self.sms_min_count < 0:
            raise ValueError(f"sms_min_count must be >= 0, got {self.sms_min_count}")
        if self.sms_max_count <= self.sms_min_count:
            raise ValueError(
                f"sms_max_count must be > sms_min_count, "
                f"got {self.sms_max_count} <= {self.sms_min_count}"
            )
        if self.recent_minutes <= 0:
            raise ValueError(f"recent_minutes must be > 0, got {self.recent_minutes}")
        if not (0 <= self.max_telegram_ratio <= 1):
            raise ValueError(
                f"max_telegram_ratio must be between 0 and 1, "
                f"got {self.max_telegram_ratio}"
            )

    def is_qualified(self, phone_number_data: Dict[str, Any]) -> bool:
        """
        Check if a phone number is qualified.

        Args:
            phone_number_data: Dictionary with 'sms_count' and 'sms_messages'

        Returns:
            True if qualified, False otherwise

        Raises:
            ValidationError: If input data is invalid
        """
        try:
            # Validate input
            sms_count = phone_number_data.get('sms_count')
            sms_messages = phone_number_data.get('sms_messages', [])

            if sms_count is None:
                raise ValidationError("sms_count is required")
            if not isinstance(sms_count, int) or sms_count < 0:
                raise ValidationError(f"Invalid sms_count: {sms_count}")
            if not isinstance(sms_messages, list):
                raise ValidationError("sms_messages must be a list")

            # Check all filters
            count_passed = self._check_sms_count(sms_count)
            time_passed = self._check_recent_time(sms_messages)
            source_passed = self._check_source_diversity(sms_messages)

            # All checks must pass
            is_qualified = count_passed and time_passed and source_passed

            if is_qualified:
                logger.debug(f"Phone number qualified: count={sms_count}, messages={len(sms_messages)}")
            else:
                logger.debug(
                    f"Phone number not qualified: "
                    f"count={count_passed}, time={time_passed}, source={source_passed}"
                )

            return is_qualified

        except Exception as e:
            logger.error(f"Error checking qualification: {e}")
            raise ValidationError(f"Error checking qualification: {e}")

    def get_filter_result(self, phone_number_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get detailed filter results for a phone number.

        Args:
            phone_number_data: Dictionary with 'sms_count' and 'sms_messages'

        Returns:
            Dictionary with 'is_qualified' and detailed 'checks'

        Raises:
            ValidationError: If input data is invalid
        """
        try:
            sms_count = phone_number_data.get('sms_count')
            sms_messages = phone_number_data.get('sms_messages', [])

            # Validate input
            if sms_count is None:
                raise ValidationError("sms_count is required")

            # Run all checks with details
            count_check = self._check_sms_count_detail(sms_count)
            time_check = self._check_recent_time_detail(sms_messages)
            source_check = self._check_source_diversity_detail(sms_messages)

            # Overall result
            is_qualified = all([
                count_check['passed'],
                time_check['passed'],
                source_check['passed']
            ])

            result = {
                'is_qualified': is_qualified,
                'checks': {
                    'sms_count': count_check,
                    'recent_time': time_check,
                    'source_diversity': source_check
                }
            }

            logger.debug(f"Filter result: {result}")
            return result

        except Exception as e:
            logger.error(f"Error getting filter result: {e}")
            raise ValidationError(f"Error getting filter result: {e}")

    def _check_sms_count(self, sms_count: int) -> bool:
        """
        Check if SMS count is within acceptable range.

        Args:
            sms_count: SMS count

        Returns:
            True if 3 < count < 500, False otherwise
        """
        return self.sms_min_count < sms_count < self.sms_max_count

    def _check_sms_count_detail(self, sms_count: int) -> Dict[str, Any]:
        """
        Check SMS count with detailed result.

        Args:
            sms_count: SMS count

        Returns:
            Dictionary with 'passed', 'value', 'min', 'max'
        """
        return {
            'passed': self._check_sms_count(sms_count),
            'value': sms_count,
            'min': self.sms_min_count,
            'max': self.sms_max_count
        }

    def _check_recent_time(self, sms_messages: List[Dict[str, Any]]) -> bool:
        """
        Check if the most recent SMS is within the time window.

        Args:
            sms_messages: List of SMS message dictionaries

        Returns:
            True if latest message is within time window, False otherwise
        """
        if not sms_messages:
            return False

        # Sort messages by time (newest first)
        sorted_messages = sorted(sms_messages, key=lambda x: x.get('time', datetime.min), reverse=True)
        latest_time = sorted_messages[0].get('time')

        if not latest_time:
            return False

        # Check if within time window
        time_threshold = datetime.utcnow() - timedelta(minutes=self.recent_minutes)
        return latest_time > time_threshold

    def _check_recent_time_detail(self, sms_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Check recent time with detailed result.

        Args:
            sms_messages: List of SMS message dictionaries

        Returns:
            Dictionary with 'passed', 'latest_time', 'threshold', 'minutes_diff'
        """
        if not sms_messages:
            return {
                'passed': False,
                'latest_time': None,
                'threshold': datetime.utcnow() - timedelta(minutes=self.recent_minutes),
                'minutes_diff': None
            }

        sorted_messages = sorted(sms_messages, key=lambda x: x.get('time', datetime.min), reverse=True)
        latest_time = sorted_messages[0].get('time')
        threshold = datetime.utcnow() - timedelta(minutes=self.recent_minutes)

        minutes_diff = None
        if latest_time:
            time_diff = datetime.utcnow() - latest_time
            minutes_diff = time_diff.total_seconds() / 60

        return {
            'passed': self._check_recent_time(sms_messages),
            'latest_time': latest_time,
            'threshold': threshold,
            'minutes_diff': minutes_diff
        }

    def _check_source_diversity(self, sms_messages: List[Dict[str, Any]]) -> bool:
        """
        Check if sources are diverse (not all Telegram).

        Args:
            sms_messages: List of SMS message dictionaries

        Returns:
            True if sources are diverse or < 5 messages, False otherwise
        """
        # Auto-pass if less than 5 messages
        if len(sms_messages) < 5:
            return True

        # Check if all recent 5 messages are from Telegram
        recent_5 = sorted(sms_messages, key=lambda x: x.get('time', datetime.min), reverse=True)[:5]
        sources = [msg.get('source', '').lower() for msg in recent_5]
        telegram_count = sum(1 for source in sources if 'telegram' in source)

        return telegram_count < len(recent_5)

    def _check_source_diversity_detail(self, sms_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Check source diversity with detailed result.

        Args:
            sms_messages: List of SMS message dictionaries

        Returns:
            Dictionary with 'passed', 'sources', 'telegram_count', 'total_count', 'is_less_than_5'
        """
        is_less_than_5 = len(sms_messages) < 5

        if is_less_than_5:
            return {
                'passed': True,
                'sources': [msg.get('source', '') for msg in sms_messages],
                'telegram_count': 0,
                'total_count': len(sms_messages),
                'is_less_than_5': True
            }

        recent_5 = sorted(sms_messages, key=lambda x: x.get('time', datetime.min), reverse=True)[:5]
        sources = [msg.get('source', '') for msg in recent_5]
        telegram_count = sum(1 for source in sources if 'telegram' in source.lower())

        return {
            'passed': telegram_count < len(recent_5),
            'sources': sources,
            'telegram_count': telegram_count,
            'total_count': len(recent_5),
            'is_less_than_5': False
        }