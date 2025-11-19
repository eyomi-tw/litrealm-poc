"""Robust JSON parsing utilities for AI-generated responses."""

import json
import re
from typing import Dict, Any, Optional


def extract_and_parse_json(
    text: str,
    fallback_on_error: bool = False
) -> Dict[str, Any]:
    """
    Extract and parse JSON from AI response text with robust error handling.

    This function handles common issues with AI-generated JSON:
    - Markdown code blocks (```json ... ```)
    - Trailing commas
    - Comments (// and /* */)
    - Extra whitespace
    - Text before/after JSON

    Args:
        text: Raw text from AI that may contain JSON
        fallback_on_error: If True, returns a minimal valid structure on parse error

    Returns:
        Parsed JSON dictionary

    Raises:
        ValueError: If JSON cannot be extracted or parsed (and fallback_on_error=False)
    """
    original_text = text

    # Step 1: Remove markdown code blocks if present
    if '```' in text:
        # Extract content between ```json and ``` or between ``` and ```
        code_block_pattern = r'```(?:json)?\s*([\s\S]*?)```'
        matches = re.findall(code_block_pattern, text)
        if matches:
            text = matches[0]  # Use first code block

    # Step 2: Find JSON boundaries
    json_start = text.find('{')
    json_end = text.rfind('}') + 1

    if json_start < 0 or json_end <= json_start:
        if fallback_on_error:
            return _get_fallback_structure()
        raise ValueError(f"No JSON object found in response. Text starts with: {original_text[:200]}")

    json_str = text[json_start:json_end]

    # Step 3: Clean JSON string
    json_str = _clean_json_string(json_str)

    # Step 4: Try to parse
    try:
        parsed = json.loads(json_str)
        return parsed
    except json.JSONDecodeError as e:
        # Try additional cleaning strategies
        json_str = _aggressive_json_cleaning(json_str)

        try:
            parsed = json.loads(json_str)
            return parsed
        except json.JSONDecodeError as e2:
            if fallback_on_error:
                return _get_fallback_structure()

            # Provide detailed error information
            error_pos = e2.pos if hasattr(e2, 'pos') else 0
            context_start = max(0, error_pos - 100)
            context_end = min(len(json_str), error_pos + 100)
            error_context = json_str[context_start:context_end]

            raise ValueError(
                f"Failed to parse JSON: {str(e2)}\n"
                f"Error position: {error_pos}\n"
                f"Context around error: ...{error_context}...\n"
                f"Full JSON length: {len(json_str)} characters"
            )


def _clean_json_string(json_str: str) -> str:
    """Apply basic JSON cleaning operations."""
    # Remove trailing commas before closing brackets/braces
    json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)

    # Remove single-line comments
    json_str = re.sub(r'//.*?$', '', json_str, flags=re.MULTILINE)

    # Remove multi-line comments
    json_str = re.sub(r'/\*.*?\*/', '', json_str, flags=re.DOTALL)

    return json_str


def _aggressive_json_cleaning(json_str: str) -> str:
    """Apply more aggressive cleaning when basic parsing fails."""
    # Try to fix common issues with quoted strings
    # Replace smart quotes with regular quotes
    json_str = json_str.replace('"', '"').replace('"', '"')
    json_str = json_str.replace(''', "'").replace(''', "'")

    # Fix control characters in string values by escaping them
    # This handles newlines, tabs, carriage returns within JSON strings
    def escape_control_chars(match):
        """Escape control characters within JSON string values."""
        string_content = match.group(1)
        # Escape common control characters
        string_content = string_content.replace('\n', '\\n')
        string_content = string_content.replace('\r', '\\r')
        string_content = string_content.replace('\t', '\\t')
        return f'"{string_content}"'

    # Match strings and escape control chars within them
    # This regex captures content between quotes (handles escaped quotes)
    json_str = re.sub(r'"((?:[^"\\]|\\.)*)(")', lambda m: escape_control_chars(m) if m.group(0).count('\n') > 0 or m.group(0).count('\r') > 0 or m.group(0).count('\t') > 0 else m.group(0), json_str)

    # Remove any remaining control characters that aren't in strings (structural JSON)
    # Be more aggressive - remove ALL control characters including \n and \t from non-string areas
    # First, temporarily replace string content to protect it
    strings = []
    def store_string(match):
        strings.append(match.group(0))
        return f'__STRING_{len(strings)-1}__'

    # Store all strings
    json_str = re.sub(r'"(?:[^"\\]|\\.)*"', store_string, json_str)

    # Remove control characters from non-string parts
    json_str = re.sub(r'[\x00-\x1F\x7F]', '', json_str)

    # Restore strings
    for i, string_val in enumerate(strings):
        json_str = json_str.replace(f'__STRING_{i}__', string_val)

    # Try to fix missing quotes on keys (very common LLM error)
    # Match: word: (without quotes) and replace with "word":
    json_str = re.sub(r'(\n\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', json_str)

    return json_str


def _get_fallback_structure() -> Dict[str, Any]:
    """Return a minimal valid outline structure when parsing fails completely."""
    return {
        "title": "Error: Failed to Generate Outline",
        "description": "The AI failed to generate a valid outline. Please try again.",
        "structure": [
            {
                "type": "act",
                "title": "Error Act",
                "description": "Outline generation failed",
                "chapters": [
                    {
                        "number": 1,
                        "title": "Error Chapter",
                        "summary": "The outline could not be generated. Please try again with different parameters.",
                        "scenes": [],
                        "related_quests": [],
                        "character_development": "N/A"
                    }
                ]
            }
        ],
        "notes": "PARSE ERROR: The AI response could not be parsed as valid JSON. Please try generating again."
    }


def validate_outline_structure(outline: Dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Validate that an outline has the required structure.

    Args:
        outline: Parsed outline dictionary

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    errors = []

    # Check required top-level fields
    required_fields = ["title", "description", "structure", "notes"]
    for field in required_fields:
        if field not in outline:
            errors.append(f"Missing required field: {field}")

    # Validate structure
    if "structure" in outline:
        if not isinstance(outline["structure"], list):
            errors.append("'structure' must be a list")
        else:
            for i, act in enumerate(outline["structure"]):
                if not isinstance(act, dict):
                    errors.append(f"Act {i} is not a dictionary")
                    continue

                # Check act fields
                if "chapters" not in act:
                    errors.append(f"Act {i} missing 'chapters' field")
                elif not isinstance(act["chapters"], list):
                    errors.append(f"Act {i} 'chapters' is not a list")
                else:
                    # Validate chapters
                    for j, chapter in enumerate(act["chapters"]):
                        if not isinstance(chapter, dict):
                            errors.append(f"Act {i}, Chapter {j} is not a dictionary")
                            continue

                        required_chapter_fields = ["number", "title", "summary"]
                        for field in required_chapter_fields:
                            if field not in chapter:
                                errors.append(f"Act {i}, Chapter {j} missing field: {field}")

    return (len(errors) == 0, errors)


def attempt_json_repair(json_str: str) -> Optional[Dict[str, Any]]:
    """
    Last-resort attempt to repair obviously broken JSON.

    This should only be used when standard parsing fails.
    """
    try:
        # Try to find the deepest level of valid JSON we can extract
        # Start from the outermost braces and work inward

        # Count braces to find where JSON might be truncated
        open_braces = 0
        last_valid_pos = 0

        for i, char in enumerate(json_str):
            if char == '{':
                open_braces += 1
            elif char == '}':
                open_braces -= 1
                if open_braces == 0:
                    last_valid_pos = i + 1

        # If we have unclosed braces, try to close them
        if open_braces > 0:
            json_str = json_str + ('}' * open_braces)
            return json.loads(json_str)
        elif last_valid_pos > 0:
            # Try just the portion up to the last valid closing brace
            return json.loads(json_str[:last_valid_pos])

        return None
    except:
        return None
