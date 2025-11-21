"""Text processing utilities."""

from typing import Optional


def count_words(text: Optional[str]) -> int:
    """
    Count words in text using consistent method.

    This is the canonical word counting function used across the entire application
    for consistency in word count calculations.

    Args:
        text: The text to count words in (can be None)

    Returns:
        Number of words in the text (0 if text is None or empty)

    Examples:
        >>> count_words("Hello world")
        2
        >>> count_words("")
        0
        >>> count_words(None)
        0
        >>> count_words("  Multiple   spaces  ")
        2
    """
    if not text or not text.strip():
        return 0
    return len(text.split())


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate text to a maximum length, adding suffix if truncated.

    Args:
        text: The text to truncate
        max_length: Maximum length (default: 100)
        suffix: Suffix to add if truncated (default: "...")

    Returns:
        Truncated text with suffix if needed

    Examples:
        >>> truncate_text("Hello world", max_length=5)
        'Hello...'
        >>> truncate_text("Hi", max_length=10)
        'Hi'
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix
