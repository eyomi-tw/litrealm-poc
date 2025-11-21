"""Quick validation checks for chapter content (non-AI, fast)."""

import re
from typing import List, Dict, Any


class QuickValidator:
    """Performs fast, rule-based validation checks on chapter content."""

    # Common modern/anachronistic terms that don't belong in fantasy
    MODERN_TERMS = {
        'airplane', 'plane', 'flight', 'airport', 'car', 'truck', 'bus', 'train',
        'phone', 'cellphone', 'smartphone', 'computer', 'internet', 'email',
        'tv', 'television', 'radio', 'camera', 'photograph', 'video',
        'electricity', 'lightbulb', 'microwave', 'refrigerator',
        'plastic', 'nylon', 'polyester', 'synthetic'
    }

    # Modern real-world locations
    REAL_WORLD_LOCATIONS = {
        'london', 'paris', 'new york', 'tokyo', 'beijing', 'moscow',
        'washington', 'berlin', 'rome', 'madrid', 'chicago', 'boston',
        'california', 'texas', 'florida', 'england', 'france', 'germany',
        'china', 'japan', 'russia', 'america', 'usa', 'uk'
    }

    # Common modern names (very basic check)
    MODERN_NAMES = {
        'john', 'mike', 'steve', 'bob', 'joe', 'dave', 'chris',
        'jennifer', 'jessica', 'sarah', 'emily', 'michelle'
    }

    def __init__(self, genre: str = "LitRPG"):
        """Initialize validator with genre context."""
        self.genre = genre.lower()

    def validate(self, content: str, title: str = "") -> Dict[str, Any]:
        """
        Run quick validation checks.

        Args:
            content: Chapter content
            title: Chapter title

        Returns:
            Dict with validation results
        """
        warnings = []
        errors = []
        info = []

        if not content or not content.strip():
            return {
                "valid": True,
                "warnings": [],
                "errors": [],
                "info": ["Chapter is empty - no validation performed"]
            }

        content_lower = content.lower()

        # Check for anachronisms (fantasy/medieval genres)
        if self.genre in ['fantasy', 'litrpg', 'medieval']:
            anachronisms = self._check_anachronisms(content_lower)
            if anachronisms:
                warnings.extend([
                    {
                        "type": "anachronism",
                        "severity": "warning",
                        "message": f"Possible anachronism detected: '{term}'",
                        "suggestion": f"Consider using period-appropriate alternatives for '{term}'"
                    }
                    for term in anachronisms
                ])

        # Check for real-world locations
        real_locations = self._check_real_locations(content_lower)
        if real_locations:
            warnings.extend([
                {
                    "type": "world_consistency",
                    "severity": "warning",
                    "message": f"Real-world location detected: '{loc}'",
                    "suggestion": f"Use fictional locations instead of '{loc}' for better immersion"
                }
                for loc in real_locations
            ])

        # Check for overly modern names in fantasy
        if self.genre in ['fantasy', 'medieval']:
            modern_names = self._check_modern_names(content_lower)
            if modern_names:
                info.extend([
                    {
                        "type": "naming",
                        "severity": "info",
                        "message": f"Modern-sounding name detected: '{name}'",
                        "suggestion": f"Consider if '{name}' fits your fantasy world setting"
                    }
                    for name in modern_names
                ])

        # Check for profanity or excessive violence (basic)
        profanity_issues = self._check_content_appropriateness(content_lower)
        if profanity_issues:
            info.extend(profanity_issues)

        # Calculate basic metrics
        word_count = len(content.split())
        if word_count < 500:
            info.append({
                "type": "length",
                "severity": "info",
                "message": f"Short chapter: {word_count} words",
                "suggestion": "Consider expanding if this seems too brief for your story"
            })

        return {
            "valid": len(errors) == 0,
            "warnings": warnings,
            "errors": errors,
            "info": info,
            "quick_check": True,
            "suggestion": "Run full AI validation for comprehensive analysis"
        }

    def _check_anachronisms(self, content_lower: str) -> List[str]:
        """Check for modern/anachronistic terms."""
        found = []
        for term in self.MODERN_TERMS:
            # Use word boundaries to avoid partial matches
            pattern = r'\b' + re.escape(term) + r'\b'
            if re.search(pattern, content_lower):
                found.append(term)
        return found[:5]  # Limit to first 5 to avoid spam

    def _check_real_locations(self, content_lower: str) -> List[str]:
        """Check for real-world location names."""
        found = []
        for location in self.REAL_WORLD_LOCATIONS:
            pattern = r'\b' + re.escape(location) + r'\b'
            if re.search(pattern, content_lower):
                found.append(location)
        return found[:5]  # Limit to first 5

    def _check_modern_names(self, content_lower: str) -> List[str]:
        """Check for overly modern character names."""
        found = []
        for name in self.MODERN_NAMES:
            # Look for capitalized version (likely a name)
            pattern = r'\b' + name.capitalize() + r'\b'
            if re.search(pattern, content_lower):
                found.append(name.capitalize())
        return found[:3]  # Limit to 3

    def _check_content_appropriateness(self, content_lower: str) -> List[Dict[str, Any]]:
        """Basic check for content appropriateness."""
        issues = []

        # Very basic profanity check (expand as needed)
        excessive_violence_indicators = ['gore', 'blood splatter', 'dismember', 'eviscerate']
        count = sum(1 for term in excessive_violence_indicators if term in content_lower)

        if count > 3:
            issues.append({
                "type": "content_rating",
                "severity": "info",
                "message": "High concentration of graphic violence indicators",
                "suggestion": "Consider if this level of graphic content fits your target audience"
            })

        return issues
