"""Verification agents for AI-generated book outlines."""

from typing import Dict, List, Any, Optional
from app.config import settings
from app.agents.json_parser import extract_and_parse_json


class VerificationResult:
    """Result from a verification agent."""

    def __init__(
        self,
        agent_name: str,
        passed: bool,
        score: float,
        issues: List[str],
        suggestions: List[str],
        details: Optional[Dict[str, Any]] = None,
        is_critical: bool = False
    ):
        self.agent_name = agent_name
        self.passed = passed
        self.score = score  # 0.0 to 1.0
        self.issues = issues
        self.suggestions = suggestions
        self.details = details or {}
        self.is_critical = is_critical

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format."""
        return {
            "agent_name": self.agent_name,
            "passed": self.passed,
            "score": self.score,
            "issues": self.issues,
            "suggestions": self.suggestions,
            "details": self.details,
            "is_critical": self.is_critical
        }


# ============================================================================
# STRUCTURAL INTEGRITY AGENTS
# ============================================================================

class SchemaValidatorAgent:
    """Validates that the outline matches the expected JSON schema."""

    @staticmethod
    def verify(outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify the outline structure matches the schema."""
        issues = []
        score = 1.0

        # Check top-level required fields
        required_fields = ["title", "description", "structure", "notes"]
        for field in required_fields:
            if field not in outline_data:
                issues.append(f"Missing required field: {field}")
                score -= 0.2

        # Check structure is a list
        if "structure" in outline_data:
            if not isinstance(outline_data["structure"], list):
                issues.append("'structure' must be a list of acts")
                score -= 0.3
            else:
                # Validate each act
                for i, act in enumerate(outline_data["structure"]):
                    if not isinstance(act, dict):
                        issues.append(f"Act {i} is not a dictionary")
                        score -= 0.1
                        continue

                    # Check act fields
                    act_required = ["type", "title", "description", "chapters"]
                    for field in act_required:
                        if field not in act:
                            issues.append(f"Act {i} missing field: {field}")
                            score -= 0.05

                    # Validate chapters
                    if "chapters" in act:
                        if not isinstance(act["chapters"], list):
                            issues.append(f"Act {i} chapters must be a list")
                            score -= 0.1
                        else:
                            for j, chapter in enumerate(act["chapters"]):
                                if not isinstance(chapter, dict):
                                    issues.append(f"Act {i}, Chapter {j} is not a dictionary")
                                    score -= 0.05
                                    continue

                                chapter_required = ["number", "title", "summary", "scenes"]
                                for field in chapter_required:
                                    if field not in chapter:
                                        issues.append(f"Act {i}, Chapter {j} missing field: {field}")
                                        score -= 0.02

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Ensure all required fields are present in the outline structure")
            suggestions.append("Follow the exact JSON schema provided in the prompt")

        return VerificationResult(
            agent_name="Schema Validator",
            passed=score >= 0.8,  # Structural agents require 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={"fields_checked": required_fields},
            is_critical=False
        )


class CompletenessAgent:
    """Ensures all required fields have meaningful content."""

    @staticmethod
    def verify(outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify all fields have meaningful content."""
        issues = []
        score = 1.0

        # Check top-level content
        if not outline_data.get("title") or len(outline_data.get("title", "").strip()) < 3:
            issues.append("Title is missing or too short")
            score -= 0.2

        if not outline_data.get("description") or len(outline_data.get("description", "").strip()) < 10:
            issues.append("Description is missing or too short")
            score -= 0.15

        # Check structure content
        structure = outline_data.get("structure", [])
        if not structure:
            issues.append("No acts defined in structure")
            score -= 0.5
        else:
            total_chapters = 0
            for i, act in enumerate(structure):
                if not act.get("title") or len(act.get("title", "").strip()) < 3:
                    issues.append(f"Act {i} has missing or short title")
                    score -= 0.05

                if not act.get("description") or len(act.get("description", "").strip()) < 10:
                    issues.append(f"Act {i} has missing or short description")
                    score -= 0.05

                chapters = act.get("chapters", [])
                total_chapters += len(chapters)

                for j, chapter in enumerate(chapters):
                    if not chapter.get("title"):
                        issues.append(f"Act {i}, Chapter {j} missing title")
                        score -= 0.02

                    if not chapter.get("summary") or len(chapter.get("summary", "").strip()) < 20:
                        issues.append(f"Act {i}, Chapter {j} has insufficient summary")
                        score -= 0.02

                    if "scenes" in chapter and not isinstance(chapter["scenes"], list):
                        issues.append(f"Act {i}, Chapter {j} scenes must be a list")
                        score -= 0.01

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Provide meaningful content for all fields (avoid empty or too-short values)")
            suggestions.append("Ensure chapter summaries are detailed enough (at least 20 characters)")

        return VerificationResult(
            agent_name="Completeness",
            passed=score >= 0.8,  # Structural agents require 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={"total_chapters": total_chapters if 'structure' in outline_data else 0},
            is_critical=False
        )


class ConsistencyAgent:
    """Checks for internal consistency in the outline."""

    @staticmethod
    def verify(outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify internal consistency of the outline."""
        issues = []
        score = 1.0

        structure = outline_data.get("structure", [])
        all_chapter_numbers = []

        for i, act in enumerate(structure):
            chapters = act.get("chapters", [])

            for j, chapter in enumerate(chapters):
                chapter_num = chapter.get("number")

                if chapter_num is None:
                    issues.append(f"Act {i}, Chapter {j} has no chapter number")
                    score -= 0.05
                elif not isinstance(chapter_num, int):
                    issues.append(f"Act {i}, Chapter {j} number is not an integer")
                    score -= 0.03
                else:
                    all_chapter_numbers.append(chapter_num)

        # Check for sequential chapter numbers
        if all_chapter_numbers:
            sorted_numbers = sorted(all_chapter_numbers)
            expected_numbers = list(range(1, len(all_chapter_numbers) + 1))

            if sorted_numbers != expected_numbers:
                issues.append(f"Chapter numbers are not sequential: {all_chapter_numbers}")
                score -= 0.2

            # Check for duplicates
            if len(all_chapter_numbers) != len(set(all_chapter_numbers)):
                issues.append("Duplicate chapter numbers found")
                score -= 0.3

        # Check act structure makes sense
        if len(structure) == 0:
            issues.append("No acts defined")
            score -= 0.5
        elif len(structure) < 2:
            issues.append("Only one act defined - stories typically have multiple acts")
            score -= 0.1
        elif len(structure) > 10:
            issues.append(f"{len(structure)} acts is unusually high")
            score -= 0.1

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Ensure chapter numbers are sequential starting from 1")
            suggestions.append("Structure the outline into 3-5 acts for better narrative flow")

        return VerificationResult(
            agent_name="Consistency",
            passed=score >= 0.8,  # Structural agents require 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_acts": len(structure),
                "total_chapters": len(all_chapter_numbers),
                "chapter_numbers": all_chapter_numbers
            },
            is_critical=False
        )


# ============================================================================
# CONTENT QUALITY AGENTS
# ============================================================================

class CharacterContinuityAgent:
    """Verifies character usage and consistency."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        project_characters: List[Dict[str, Any]]
    ) -> VerificationResult:
        """Verify character references are valid and consistent."""
        issues = []
        score = 1.0

        character_names = {char["name"].lower() for char in project_characters}
        mentioned_characters = set()

        # Extract character mentions from outline
        structure = outline_data.get("structure", [])

        for i, act in enumerate(structure):
            chapters = act.get("chapters", [])

            for j, chapter in enumerate(chapters):
                # Check character_development field
                char_dev = chapter.get("character_development", "")
                if char_dev:
                    # Simple heuristic: look for character names in the text
                    for char_name in character_names:
                        if char_name in char_dev.lower():
                            mentioned_characters.add(char_name)

                # Check summary for character names
                summary = chapter.get("summary", "")
                if summary:
                    for char_name in character_names:
                        if char_name in summary.lower():
                            mentioned_characters.add(char_name)

        # Calculate usage ratio
        if character_names:
            usage_ratio = len(mentioned_characters) / len(character_names)

            if usage_ratio < 0.3:
                issues.append(f"Only {len(mentioned_characters)}/{len(character_names)} characters referenced in outline")
                score -= 0.3
            elif usage_ratio < 0.5:
                issues.append(f"Low character usage: {len(mentioned_characters)}/{len(character_names)} characters referenced")
                score -= 0.15
        else:
            issues.append("No project characters available to reference")
            score -= 0.2

        score = max(0.0, min(1.0, score))

        suggestions = []
        if usage_ratio < 0.5 and character_names:
            unused_chars = character_names - mentioned_characters
            suggestions.append(f"Consider incorporating these characters: {', '.join(unused_chars)}")

        return VerificationResult(
            agent_name="Character Continuity",
            passed=score >= 0.7,  # Content agents require 0.7 (lenient)
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_characters": len(character_names),
                "mentioned_characters": len(mentioned_characters),
                "usage_ratio": usage_ratio if character_names else 0
            },
            is_critical=False
        )


class QuestIntegrationAgent:
    """Ensures quests are woven into the story."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        project_quests: List[Dict[str, Any]]
    ) -> VerificationResult:
        """Verify quests are integrated into the outline."""
        issues = []
        score = 1.0

        quest_titles = {quest["title"].lower() for quest in project_quests}
        mentioned_quests = set()

        structure = outline_data.get("structure", [])

        for i, act in enumerate(structure):
            chapters = act.get("chapters", [])

            for j, chapter in enumerate(chapters):
                # Check related_quests field
                related = chapter.get("related_quests", [])
                if related:
                    for quest_ref in related:
                        if isinstance(quest_ref, str):
                            quest_lower = quest_ref.lower()
                            if quest_lower in quest_titles:
                                mentioned_quests.add(quest_lower)

                # Check summary for quest references
                summary = chapter.get("summary", "")
                if summary:
                    for quest_title in quest_titles:
                        if quest_title in summary.lower():
                            mentioned_quests.add(quest_title)

        # Calculate integration ratio
        if quest_titles:
            integration_ratio = len(mentioned_quests) / len(quest_titles)

            if integration_ratio < 0.4:
                issues.append(f"Only {len(mentioned_quests)}/{len(quest_titles)} quests integrated into outline")
                score -= 0.3
            elif integration_ratio < 0.6:
                issues.append(f"Low quest integration: {len(mentioned_quests)}/{len(quest_titles)} quests used")
                score -= 0.15
        else:
            # No quests is not necessarily bad, but worth noting
            issues.append("No project quests available to integrate")
            score -= 0.1

        score = max(0.0, min(1.0, score))

        suggestions = []
        if integration_ratio < 0.6 and quest_titles:
            unused_quests = quest_titles - mentioned_quests
            suggestions.append(f"Consider weaving in these quests: {', '.join(unused_quests)}")

        return VerificationResult(
            agent_name="Quest Integration",
            passed=score >= 0.7,  # Content agents require 0.7 (lenient)
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_quests": len(quest_titles),
                "integrated_quests": len(mentioned_quests),
                "integration_ratio": integration_ratio if quest_titles else 0
            },
            is_critical=False
        )


class WorldStateCoherenceAgent:
    """Validates world state usage."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        project_world_states: List[Dict[str, Any]]
    ) -> VerificationResult:
        """Verify world state elements are used coherently."""
        issues = []
        score = 1.0

        # Extract locations, factions from world states
        all_locations = set()
        all_factions = set()

        for ws in project_world_states:
            locations = ws.get("locations", [])
            for loc in locations:
                if isinstance(loc, dict) and "name" in loc:
                    all_locations.add(loc["name"].lower())

            factions = ws.get("factions", [])
            for faction in factions:
                if isinstance(faction, dict) and "name" in faction:
                    all_factions.add(faction["name"].lower())

        mentioned_locations = set()
        mentioned_factions = set()

        # Search outline for world state references
        structure = outline_data.get("structure", [])

        for act in structure:
            for chapter in act.get("chapters", []):
                summary = chapter.get("summary", "").lower()

                for location in all_locations:
                    if location in summary:
                        mentioned_locations.add(location)

                for faction in all_factions:
                    if faction in summary:
                        mentioned_factions.add(faction)

        # Calculate usage
        total_elements = len(all_locations) + len(all_factions)
        mentioned_elements = len(mentioned_locations) + len(mentioned_factions)

        if total_elements > 0:
            usage_ratio = mentioned_elements / total_elements

            if usage_ratio < 0.2:
                issues.append(f"Very low world state usage: {mentioned_elements}/{total_elements} elements referenced")
                score -= 0.25
            elif usage_ratio < 0.4:
                issues.append(f"Low world state usage: {mentioned_elements}/{total_elements} elements referenced")
                score -= 0.1
        else:
            issues.append("No world state elements available")
            score -= 0.1

        score = max(0.0, min(1.0, score))

        suggestions = []
        if total_elements > 0 and usage_ratio < 0.4:
            suggestions.append("Incorporate more world locations and factions into chapter summaries")
            suggestions.append(f"Unused locations: {', '.join(all_locations - mentioned_locations)}")
            suggestions.append(f"Unused factions: {', '.join(all_factions - mentioned_factions)}")

        return VerificationResult(
            agent_name="World State Coherence",
            passed=score >= 0.7,  # Content agents require 0.7 (lenient)
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_locations": len(all_locations),
                "total_factions": len(all_factions),
                "mentioned_locations": len(mentioned_locations),
                "mentioned_factions": len(mentioned_factions),
                "usage_ratio": usage_ratio if total_elements > 0 else 0
            },
            is_critical=False
        )


class PacingAnalyzerAgent:
    """Analyzes story pacing and structure."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        requested_chapters: int
    ) -> VerificationResult:
        """Verify story pacing and act structure (NOT total chapter count - see LengthValidator).

        This agent focuses on PACING concerns:
        - Act balance and distribution
        - Reasonable act count
        - Chapter distribution across acts

        Note: Total chapter count validation is handled by LengthValidatorAgent.
        """
        issues = []
        score = 1.0

        structure = outline_data.get("structure", [])

        # Count chapters per act
        act_chapter_counts = []
        total_chapters = 0

        for act in structure:
            chapter_count = len(act.get("chapters", []))
            act_chapter_counts.append(chapter_count)
            total_chapters += chapter_count

        # Check act balance (PACING-SPECIFIC)
        if act_chapter_counts:
            avg_chapters_per_act = total_chapters / len(act_chapter_counts)

            for i, count in enumerate(act_chapter_counts):
                if count == 0:
                    issues.append(f"Act {i+1} has no chapters - empty acts disrupt pacing")
                    score -= 0.3
                elif count < avg_chapters_per_act * 0.3:
                    issues.append(f"Act {i+1} has very few chapters ({count}) compared to average ({avg_chapters_per_act:.1f}) - may be underdeveloped")
                    score -= 0.15

        # Check for reasonable act count (PACING-SPECIFIC)
        if len(structure) < 2:
            issues.append("Only 1 act - stories benefit from multi-act structure for better pacing")
            score -= 0.2
        elif len(structure) > 7:
            issues.append(f"{len(structure)} acts may be excessive - consider 3-5 acts for clearer story progression")
            score -= 0.15

        # Check for severe imbalance in chapter distribution (PACING-SPECIFIC)
        if act_chapter_counts and len(act_chapter_counts) > 1:
            non_empty_counts = [c for c in act_chapter_counts if c > 0]
            if non_empty_counts:
                max_chapters = max(non_empty_counts)
                min_chapters = min(non_empty_counts)
                if max_chapters / min_chapters > 3:
                    issues.append(f"Severe chapter imbalance: largest act has {max_chapters} chapters, smallest has {min_chapters} - this may disrupt pacing")
                    score -= 0.2

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Aim for 3-5 acts with balanced chapter distribution")
            if requested_chapters > 0 and len(structure) > 0:
                ideal_per_act = requested_chapters // max(3, min(5, len(structure)))
                suggestions.append(f"Consider ~{ideal_per_act} chapters per act for balanced pacing")

        return VerificationResult(
            agent_name="Pacing Analyzer",
            passed=score >= 0.8,  # CRITICAL agent requires 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_acts": len(structure),
                "total_chapters": total_chapters,
                "requested_chapters": requested_chapters,
                "chapters_per_act": act_chapter_counts,
                "avg_chapters_per_act": sum(act_chapter_counts) / len(act_chapter_counts) if act_chapter_counts else 0
            },
            is_critical=True  # CRITICAL: Must pass for outline acceptance
        )


# ============================================================================
# NARRATIVE QUALITY AGENTS (AI-powered)
# ============================================================================

class NarrativeQualityAgent:
    """Base class for AI-powered narrative analysis."""

    def __init__(self, llm_client, model_config):
        """
        Initialize narrative quality agent.

        Args:
            llm_client: LLMClient instance
            model_config: ModelConfig for verification model
        """
        self.llm_client = llm_client
        self.model_config = model_config

    def analyze_with_ai(
        self,
        outline_data: Dict[str, Any],
        prompt: str,
        agent_name: str
    ) -> VerificationResult:
        """Use AI to analyze narrative quality."""
        import json

        outline_text = json.dumps(outline_data, indent=2)

        full_prompt = f"""{prompt}

OUTLINE TO ANALYZE:
{outline_text}

Provide your analysis in the following JSON format:
{{
  "score": 0.85,  // Score from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],  // List of identified issues
  "suggestions": ["suggestion 1", "suggestion 2"],  // List of improvement suggestions
  "analysis": "Detailed analysis text"  // Overall narrative analysis
}}

Respond with ONLY valid JSON."""

        try:
            # Generate using configured verification model
            result_text = self.llm_client.generate(
                model_config=self.model_config,
                prompt=full_prompt,
                system_prompt="You are a narrative quality analyzer. Respond ONLY with valid JSON."
            )

            # Use robust JSON parser
            result_data = extract_and_parse_json(result_text, fallback_on_error=False)

            return VerificationResult(
                agent_name=agent_name,
                passed=result_data.get("score", 0) >= 0.7,  # Narrative agents require 0.7 (lenient, subjective)
                score=result_data.get("score", 0),
                issues=result_data.get("issues", []),
                suggestions=result_data.get("suggestions", []),
                details={"analysis": result_data.get("analysis", "")},
                is_critical=False
            )

        except Exception as e:
            return VerificationResult(
                agent_name=agent_name,
                passed=False,
                score=0.0,
                issues=[f"AI analysis failed: {str(e)}"],
                suggestions=["Retry analysis or use manual review"],
                details={"error": str(e)},
                is_critical=False
            )


class PlotCoherenceAgent(NarrativeQualityAgent):
    """Analyzes plot coherence and logical flow."""

    def verify(self, outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify plot flows logically from chapter to chapter."""
        prompt = """Analyze the plot coherence of this book outline.

Focus on:
1. Does the story flow logically from chapter to chapter?
2. Are there clear cause-and-effect relationships?
3. Are there any plot holes or inconsistencies?
4. Does the narrative progression make sense?
5. Are conflicts introduced and resolved appropriately?"""

        return self.analyze_with_ai(outline_data, prompt, "Plot Coherence")


class CharacterDevelopmentAgent(NarrativeQualityAgent):
    """Analyzes character development arcs."""

    def verify(self, outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify characters have meaningful growth arcs."""
        prompt = """Analyze character development in this book outline.

Focus on:
1. Do characters show growth and change across chapters?
2. Are character arcs clearly defined?
3. Do characters have meaningful development moments?
4. Are character motivations clear and consistent?
5. Do multiple characters get development opportunities?"""

        return self.analyze_with_ai(outline_data, prompt, "Character Development")


class ConflictResolutionAgent(NarrativeQualityAgent):
    """Analyzes story conflicts and resolutions."""

    def verify(self, outline_data: Dict[str, Any]) -> VerificationResult:
        """Verify presence of conflicts and satisfying resolutions."""
        prompt = """Analyze conflicts and resolutions in this book outline.

Focus on:
1. Are there clear conflicts introduced in the story?
2. Do conflicts escalate appropriately?
3. Are there both internal and external conflicts?
4. Are conflicts resolved in satisfying ways?
5. Is there a clear story climax?"""

        return self.analyze_with_ai(outline_data, prompt, "Conflict & Resolution")


class ThemeConsistencyAgent(NarrativeQualityAgent):
    """Analyzes theme consistency."""

    def verify(
        self,
        outline_data: Dict[str, Any],
        project_genre: str,
        project_description: str
    ) -> VerificationResult:
        """Verify alignment with genre and themes."""
        prompt = f"""Analyze theme consistency in this book outline.

Project Genre: {project_genre}
Project Description: {project_description}

Focus on:
1. Does the outline align with the stated genre?
2. Are themes consistent throughout the story?
3. Does the tone match genre expectations?
4. Are genre conventions appropriately used?
5. Is the story cohesive with the project description?"""

        return self.analyze_with_ai(outline_data, prompt, "Theme Consistency")


# ============================================================================
# TECHNICAL QUALITY AGENTS
# ============================================================================

class LengthValidatorAgent:
    """Validates chapter count and length requirements."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        requested_chapters: int
    ) -> VerificationResult:
        """Verify chapter count matches requirements."""
        issues = []
        score = 1.0

        structure = outline_data.get("structure", [])
        total_chapters = sum(len(act.get("chapters", [])) for act in structure)

        # Check chapter count (requested is minimum requirement)
        if requested_chapters > 0:
            if total_chapters < requested_chapters:
                # Below minimum - failure
                shortage = requested_chapters - total_chapters
                issues.append(f"Insufficient chapters: got {total_chapters}, minimum required is {requested_chapters} (short by {shortage})")
                score = 0.0  # Automatic failure for insufficient chapters
            elif total_chapters == requested_chapters:
                # Perfect match - ideal
                pass
            elif total_chapters <= requested_chapters + 2:
                # Slightly over (1-2 extra chapters) - acceptable but note it
                issues.append(f"Slightly over target: got {total_chapters} chapters, requested minimum of {requested_chapters}")
                score -= 0.1
            else:
                # Significantly over - reduce score but don't fail
                excess = total_chapters - requested_chapters
                issues.append(f"Significantly over target: got {total_chapters} chapters, requested minimum of {requested_chapters} (excess: {excess})")
                score -= 0.3

        score = max(0.0, min(1.0, score))

        suggestions = []
        if requested_chapters > 0:
            if total_chapters < requested_chapters:
                suggestions.append(f"Add {requested_chapters - total_chapters} more chapters to meet minimum of {requested_chapters}")
            elif total_chapters > requested_chapters + 2:
                suggestions.append(f"Consider consolidating {total_chapters - requested_chapters} chapters to stay closer to target of {requested_chapters}")

        return VerificationResult(
            agent_name="Length Validator",
            passed=score >= 0.8,  # CRITICAL agent requires 0.8 (changed from 0.9 to match other critical agents)
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_chapters": total_chapters,
                "requested_chapters": requested_chapters,
                "difference": total_chapters - requested_chapters if requested_chapters > 0 else 0
            },
            is_critical=True  # CRITICAL: Must pass for outline acceptance
        )


class DuplicateDetectionAgent:
    """Detects repetitive plot points or scenes."""

    @staticmethod
    def verify(outline_data: Dict[str, Any]) -> VerificationResult:
        """Identify repetitive content."""
        issues = []
        score = 1.0

        structure = outline_data.get("structure", [])

        # Collect all chapter summaries and titles
        all_summaries = []
        all_titles = []

        for act in structure:
            for chapter in act.get("chapters", []):
                summary = chapter.get("summary", "").strip().lower()
                title = chapter.get("title", "").strip().lower()

                if summary:
                    all_summaries.append(summary)
                if title:
                    all_titles.append(title)

        # Check for duplicate titles
        if len(all_titles) != len(set(all_titles)):
            duplicate_titles = [t for t in all_titles if all_titles.count(t) > 1]
            issues.append(f"Duplicate chapter titles found: {set(duplicate_titles)}")
            score -= 0.3

        # Check for very similar summaries (simple word overlap check)
        from collections import Counter

        summary_words = []
        for summary in all_summaries:
            words = set(summary.split())
            summary_words.append(words)

        # Compare summaries for high overlap
        high_overlap_pairs = []
        for i in range(len(summary_words)):
            for j in range(i + 1, len(summary_words)):
                if not summary_words[i] or not summary_words[j]:
                    continue

                overlap = len(summary_words[i] & summary_words[j])
                union = len(summary_words[i] | summary_words[j])

                if union > 0:
                    similarity = overlap / union

                    if similarity > 0.7:  # 70% word overlap
                        high_overlap_pairs.append((i, j, similarity))

        if high_overlap_pairs:
            issues.append(f"Found {len(high_overlap_pairs)} pairs of very similar chapter summaries")
            score -= min(0.3, len(high_overlap_pairs) * 0.1)

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Ensure each chapter has unique content and purpose")
            suggestions.append("Vary chapter summaries to avoid repetitive plotlines")

        return VerificationResult(
            agent_name="Duplicate Detection",
            passed=score >= 0.8,  # Technical agents require 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_chapters": len(all_titles),
                "unique_titles": len(set(all_titles)),
                "high_overlap_pairs": len(high_overlap_pairs)
            },
            is_critical=False
        )


# ============================================================================
# META-ANALYSIS AGENTS
# ============================================================================

class ScoringAgent:
    """Provides overall quality score based on all verifications."""

    # Default weights for different agent categories
    # Higher weights = more important to overall score
    DEFAULT_WEIGHTS = {
        # Structural agents (30% total)
        "Schema Validator": 0.12,
        "Completeness": 0.12,
        "Consistency": 0.06,

        # Critical agents (30% total) - INCREASED from ~12% to reflect importance
        "Length Validator": 0.15,  # INCREASED from 0.02 - chapter count is critical!
        "Pacing Analyzer": 0.15,   # INCREASED from 0.10 - pacing is critical!

        # Content quality agents (20% total)
        "Character Continuity": 0.07,
        "Quest Integration": 0.07,
        "World State Coherence": 0.06,

        # Narrative quality agents (AI-powered, 15% total)
        "Plot Coherence": 0.06,
        "Character Development": 0.05,
        "Conflict & Resolution": 0.04,

        # Technical/Meta agents (5% total)
        "Duplicate Detection": 0.03,
        "Theme Consistency": 0.01,
        "Requirement Comparison": 0.01
    }

    @staticmethod
    def calculate_overall_score(
        verification_results: List[VerificationResult],
        custom_weights: Optional[Dict[str, float]] = None
    ) -> VerificationResult:
        """Calculate weighted overall score.

        Args:
            verification_results: List of verification results from all agents
            custom_weights: Optional custom weights dict (if None, uses DEFAULT_WEIGHTS)

        Returns:
            VerificationResult with overall score and quality tier
        """
        if not verification_results:
            return VerificationResult(
                agent_name="Overall Scoring",
                passed=False,
                score=0.0,
                issues=["No verification results available"],
                suggestions=[],
                details={},
                is_critical=False
            )

        # Use custom weights if provided, otherwise use defaults
        weights = custom_weights or ScoringAgent.DEFAULT_WEIGHTS

        weighted_sum = 0.0
        total_weight = 0.0

        for result in verification_results:
            weight = weights.get(result.agent_name, 0.01)
            weighted_sum += result.score * weight
            total_weight += weight

        overall_score = weighted_sum / total_weight if total_weight > 0 else 0.0

        # Aggregate issues and suggestions
        all_issues = []
        all_suggestions = []

        for result in verification_results:
            if not result.passed:
                all_issues.extend(result.issues)
                all_suggestions.extend(result.suggestions)

        # Determine quality tier
        if overall_score >= 0.9:
            quality_tier = "Excellent"
        elif overall_score >= 0.8:
            quality_tier = "Good"
        elif overall_score >= 0.7:
            quality_tier = "Acceptable"
        elif overall_score >= 0.6:
            quality_tier = "Needs Improvement"
        else:
            quality_tier = "Poor"

        # Count critical agent failures
        critical_failures = [r.agent_name for r in verification_results if r.is_critical and not r.passed]

        return VerificationResult(
            agent_name="Overall Scoring",
            passed=overall_score >= 0.7,
            score=overall_score,
            issues=all_issues[:10],  # Limit to top 10 issues
            suggestions=all_suggestions[:10],  # Limit to top 10 suggestions
            details={
                "quality_tier": quality_tier,
                "total_agents": len(verification_results),
                "passed_agents": sum(1 for r in verification_results if r.passed),
                "failed_agents": sum(1 for r in verification_results if not r.passed),
                "critical_agents": sum(1 for r in verification_results if r.is_critical),
                "failed_critical_agents": critical_failures
            },
            is_critical=False
        )


class ComparisonAgent:
    """Compares outline against user's original prompt."""

    @staticmethod
    def verify(
        outline_data: Dict[str, Any],
        user_prompt: str
    ) -> VerificationResult:
        """Compare outline against original requirements."""
        issues = []
        score = 1.0
        suggestions = []

        # Simple keyword matching for requirements
        prompt_lower = user_prompt.lower()

        # Extract key requirements from prompt
        requirements = {
            "adventure": ["adventure", "journey", "quest", "travel"],
            "romance": ["romance", "love", "relationship"],
            "mystery": ["mystery", "detective", "investigation", "clue"],
            "action": ["action", "battle", "fight", "combat"],
            "magic": ["magic", "spell", "wizard", "sorcery"],
            "politics": ["politics", "kingdom", "court", "intrigue"]
        }

        detected_requirements = []
        for req_type, keywords in requirements.items():
            if any(kw in prompt_lower for kw in keywords):
                detected_requirements.append(req_type)

        # Check if outline addresses these requirements
        outline_text = str(outline_data).lower()

        for req in detected_requirements:
            keywords = requirements[req]
            if not any(kw in outline_text for kw in keywords):
                issues.append(f"User prompt mentions '{req}' but outline doesn't clearly address it")
                score -= 0.15

        score = max(0.0, min(1.0, score))

        if issues:
            suggestions.append("Ensure the outline addresses all elements mentioned in the user's prompt")

        return VerificationResult(
            agent_name="Requirement Comparison",
            passed=score >= 0.7,  # Meta-analysis agents require 0.7
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "detected_requirements": detected_requirements,
                "user_prompt": user_prompt[:200]  # First 200 chars for reference
            },
            is_critical=False
        )


# ============================================================================
# MAIN VERIFICATION ORCHESTRATOR
# ============================================================================

class OutlineVerificationOrchestrator:
    """Orchestrates all verification agents."""

    def __init__(
        self,
        llm_client: Optional['LLMClient'] = None,
        model_config: Optional['AgentModelConfig'] = None
    ):
        """
        Initialize the orchestrator.

        Args:
            llm_client: LLMClient instance (if None, creates default)
            model_config: AgentModelConfig instance (if None, uses DEFAULT_AGENT_CONFIG)
        """
        from app.agents.llm_config import create_llm_client, DEFAULT_AGENT_CONFIG

        if llm_client is None:
            anthropic_key = settings.ANTHROPIC_API_KEY
            if not anthropic_key:
                raise ValueError("Anthropic API key not configured")
            llm_client = create_llm_client(anthropic_key=anthropic_key)

        self.llm_client = llm_client
        self.model_config = model_config or DEFAULT_AGENT_CONFIG

        # Get verification model configuration
        self.verification_model = self.model_config.get_model_config("verification")

    def verify_outline(
        self,
        outline_data: Dict[str, Any],
        project_data: Dict[str, Any],
        user_prompt: str,
        requested_chapters: int = 10,
        enable_ai_agents: bool = True
    ) -> Dict[str, Any]:
        """
        Run all verification agents on an outline.

        Args:
            outline_data: The generated outline JSON
            project_data: Project context (characters, quests, world states)
            user_prompt: Original user request
            requested_chapters: Number of chapters requested
            enable_ai_agents: Whether to run AI-powered agents (slower but more thorough)

        Returns:
            Dictionary with all verification results
        """
        results = []

        # Run structural integrity agents
        results.append(SchemaValidatorAgent.verify(outline_data))
        results.append(CompletenessAgent.verify(outline_data))
        results.append(ConsistencyAgent.verify(outline_data))

        # Run content quality agents
        if "characters" in project_data:
            results.append(CharacterContinuityAgent.verify(
                outline_data,
                project_data["characters"]
            ))

        if "quests" in project_data:
            results.append(QuestIntegrationAgent.verify(
                outline_data,
                project_data["quests"]
            ))

        if "world_states" in project_data:
            results.append(WorldStateCoherenceAgent.verify(
                outline_data,
                project_data["world_states"]
            ))

        results.append(PacingAnalyzerAgent.verify(outline_data, requested_chapters))

        # Run AI-powered narrative agents (optional)
        if enable_ai_agents and self.llm_client:
            try:
                plot_agent = PlotCoherenceAgent(self.llm_client, self.verification_model)
                results.append(plot_agent.verify(outline_data))

                char_dev_agent = CharacterDevelopmentAgent(self.llm_client, self.verification_model)
                results.append(char_dev_agent.verify(outline_data))

                conflict_agent = ConflictResolutionAgent(self.llm_client, self.verification_model)
                results.append(conflict_agent.verify(outline_data))

                if "genre" in project_data or "description" in project_data:
                    theme_agent = ThemeConsistencyAgent(self.llm_client, self.verification_model)
                    results.append(theme_agent.verify(
                        outline_data,
                        project_data.get("genre", ""),
                        project_data.get("description", "")
                    ))
            except Exception as e:
                # If AI agents fail, continue with non-AI verification
                results.append(VerificationResult(
                    agent_name="AI Agents",
                    passed=False,
                    score=0.0,
                    issues=[f"AI verification failed: {str(e)}"],
                    suggestions=["Running with structural and content verification only"],
                    details={"error": str(e)},
                    is_critical=False
                ))

        # Run technical quality agents
        results.append(LengthValidatorAgent.verify(outline_data, requested_chapters))
        results.append(DuplicateDetectionAgent.verify(outline_data))

        # Run meta-analysis agents
        results.append(ComparisonAgent.verify(outline_data, user_prompt))

        # Calculate overall score
        overall_result = ScoringAgent.calculate_overall_score(results)

        return {
            "overall": overall_result.to_dict(),
            "individual_results": [r.to_dict() for r in results],
            "summary": {
                "total_agents": len(results),
                "passed_agents": sum(1 for r in results if r.passed),
                "failed_agents": sum(1 for r in results if not r.passed),
                "average_score": sum(r.score for r in results) / len(results) if results else 0.0
            }
        }
