"""Verification agents for AI-generated or manual chapter content."""

from typing import Dict, List, Any, Optional
import re
from app.agents.outline_verification import VerificationResult
from app.agents.json_parser import extract_and_parse_json
from app.utils.text import count_words


# ============================================================================
# STRUCTURAL INTEGRITY AGENTS
# ============================================================================

class ContentCompletenessAgent:
    """Validates chapter has all required fields and minimum content."""

    @staticmethod
    def verify(
        chapter_data: Dict[str, Any],
        min_word_count: int = 500
    ) -> VerificationResult:
        """Verify chapter has complete required fields.

        Args:
            chapter_data: Chapter object as dictionary
            min_word_count: Minimum acceptable word count

        Returns:
            VerificationResult with completeness assessment
        """
        issues = []
        score = 1.0

        # Check title
        title = chapter_data.get("title", "").strip()
        if not title:
            issues.append("Chapter title is missing")
            score -= 0.3
        elif len(title) < 3:
            issues.append(f"Chapter title too short ({len(title)} characters)")
            score -= 0.1

        # Check content
        content = chapter_data.get("content", "")
        if not content or not content.strip():
            issues.append("Chapter content is empty or missing")
            score = 0.0  # Critical failure
        else:
            # Calculate word count using utility
            word_count = count_words(content)

            if word_count < min_word_count:
                issues.append(f"Word count ({word_count}) below minimum ({min_word_count})")
                shortage_ratio = word_count / min_word_count
                if shortage_ratio < 0.5:  # Less than 50% of minimum
                    score = 0.0  # Critical failure
                elif shortage_ratio < 0.8:  # 50-80%
                    score -= 0.3
                else:  # 80-100%
                    score -= 0.1

        # Check summary (recommended but not critical)
        summary = chapter_data.get("summary", "")
        if content and not summary:
            issues.append("Chapter summary is missing (recommended for generated content)")
            score -= 0.05

        # Check outline linkage if present
        if chapter_data.get("outline_id"):
            if chapter_data.get("act_number") is None:
                issues.append("Linked to outline but missing act_number")
                score -= 0.05
            if chapter_data.get("outline_chapter_number") is None:
                issues.append("Linked to outline but missing outline_chapter_number")
                score -= 0.05

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            if not content or not content.strip():
                suggestions.append("Add chapter content before validation")
            if content and len(content.split()) < min_word_count:
                needed = min_word_count - len(content.split())
                suggestions.append(f"Add approximately {needed} words to meet minimum")
            if not summary and content:
                suggestions.append("Add a summary for better organization")

        return VerificationResult(
            agent_name="Content Completeness",
            passed=score >= 0.8,  # Structural agents require 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "has_title": bool(title),
                "has_content": bool(content and content.strip()),
                "has_summary": bool(summary),
                "word_count": len(content.split()) if content else 0,
                "min_word_count": min_word_count
            },
            is_critical=True  # CRITICAL: Chapter must have content
        )


class WordCountValidatorAgent:
    """Validates chapter meets word count requirements."""

    @staticmethod
    def verify(
        chapter_data: Dict[str, Any],
        target_word_count: int
    ) -> VerificationResult:
        """Verify chapter word count matches target.

        Args:
            chapter_data: Chapter object as dictionary
            target_word_count: Expected word count

        Returns:
            VerificationResult with word count assessment
        """
        content = chapter_data.get("content", "")
        actual_words = count_words(content)

        if target_word_count <= 0:
            # No target specified, just report actual count
            return VerificationResult(
                agent_name="Word Count Validator",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=[],
                details={
                    "actual_words": actual_words,
                    "target_words": 0,
                    "variance_percent": 0
                },
                is_critical=False
            )

        # Calculate variance
        variance_percent = ((actual_words - target_word_count) / target_word_count) * 100
        ratio = actual_words / target_word_count
        diff = actual_words - target_word_count

        # Determine score and messaging based on ratio
        # Target is absolute minimum: only passing range is 100-110% (at or above target, up to 10% over)
        if 1.0 <= ratio <= 1.1:
            # Acceptable range: 100-110% of target
            score = 1.0
            issues = []
            suggestions = []
        elif ratio < 1.0:
            # Below minimum - critical failure
            shortage = target_word_count - actual_words
            score = 0.5
            issues = [
                f"Word count ({actual_words:,}) is below minimum target ({target_word_count:,}): "
                f"{abs(variance_percent):.1f}% short"
            ]
            suggestions = [f"Add at least {shortage:,} words to meet minimum target"]
        else:
            # Above 110% - too long
            excess = actual_words - target_word_count
            score = 0.6
            issues = [
                f"Word count ({actual_words:,}) exceeds target by {variance_percent:.1f}% ({target_word_count:,})"
            ]
            suggestions = [f"Consider condensing by ~{excess:,} words or splitting into multiple chapters"]

        return VerificationResult(
            agent_name="Word Count Validator",
            passed=score >= 0.8,  # CRITICAL agent requires 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "actual_words": actual_words,
                "target_words": target_word_count,
                "variance_percent": round(variance_percent, 1),
                "ratio": round(ratio, 2)
            },
            is_critical=True  # CRITICAL: Word count targets are important
        )


# ============================================================================
# CONTENT QUALITY AGENTS
# ============================================================================

class OutlineAlignmentAgent:
    """Verifies chapter content follows outline summary if linked."""

    def __init__(self, llm_client=None, model_config=None):
        """Initialize with LLM client for intelligent alignment checking."""
        self.llm_client = llm_client
        self.model_config = model_config

    def verify(
        self,
        chapter_data: Dict[str, Any],
        outline_chapter_data: Optional[Dict[str, Any]] = None
    ) -> VerificationResult:
        """Verify chapter aligns with outline summary.

        Args:
            chapter_data: Chapter object as dictionary
            outline_chapter_data: Corresponding outline chapter data (if linked)

        Returns:
            VerificationResult with alignment assessment
        """
        # If not linked to outline, skip validation
        if not outline_chapter_data:
            return VerificationResult(
                agent_name="Outline Alignment",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=["Chapter not linked to outline - skipping alignment check"],
                details={"linked_to_outline": False},
                is_critical=False
            )

        outline_summary = outline_chapter_data.get("summary", "")
        outline_scenes = outline_chapter_data.get("scenes", [])
        content = chapter_data.get("content", "")

        if not outline_summary:
            return VerificationResult(
                agent_name="Outline Alignment",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=["Outline chapter has no summary to compare against"],
                details={"linked_to_outline": True, "has_outline_summary": False},
                is_critical=False
            )

        if not content or len(content.split()) < 100:
            return VerificationResult(
                agent_name="Outline Alignment",
                passed=True,
                score=1.0,
                issues=["Content too short for alignment analysis"],
                suggestions=[],
                details={"word_count": len(content.split())},
                is_critical=False
            )

        # Use LLM for intelligent alignment checking if available
        if self.llm_client and self.model_config:
            try:
                # Truncate content if too long (use first 4000 words)
                content_words = content.split()
                if len(content_words) > 4000:
                    analysis_content = ' '.join(content_words[:4000]) + "..."
                else:
                    analysis_content = content

                # Build scenes context
                scenes_text = ""
                scenes_section = ""
                if outline_scenes:
                    scenes_text = "\n".join([f"- {scene}" for scene in outline_scenes[:10]])
                    scenes_section = f'OUTLINE SCENES:\n{scenes_text}\n'

                scene_question = "Are the outlined scenes incorporated into the chapter?" if outline_scenes else ""

                prompt = f"""Analyze how well this chapter content aligns with its outline.

OUTLINE SUMMARY:
{outline_summary}

{scenes_section}
CHAPTER CONTENT:
{analysis_content}

Evaluate alignment by checking:
1. Does the chapter cover the main plot points from the outline summary?
2. Are the key events and character interactions outlined actually present in the chapter?
3. Does the chapter follow the general structure/flow described in the outline?
4. Are any critical outline elements missing or significantly different?
5. {scene_question}

Note: Minor creative deviations are acceptable. Focus on major structural alignment.

Provide your analysis in JSON format:
{{
  "score": 0.85,  // Alignment score from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],  // Missing elements or major deviations
  "suggestions": ["suggestion 1", "suggestion 2"],  // How to improve alignment
  "analysis": "Detailed explanation of alignment",
  "missing_elements": ["element 1", "element 2"],  // Key outline items not found in chapter
  "covered_elements": ["element 1", "element 2"]  // Outline items successfully incorporated
}}

Respond with ONLY valid JSON."""

                response = self.llm_client.generate(
                    model_config=self.model_config,
                    prompt=prompt,
                    temperature=0.3,
                    max_tokens=1500
                )

                result = extract_and_parse_json(response)

                if result and "score" in result:
                    return VerificationResult(
                        agent_name="Outline Alignment",
                        passed=result.get("score", 0) >= 0.7,
                        score=result.get("score", 0),
                        issues=result.get("issues", []),
                        suggestions=result.get("suggestions", []),
                        details={
                            "linked_to_outline": True,
                            "has_outline_summary": True,
                            "analysis": result.get("analysis", ""),
                            "missing_elements": result.get("missing_elements", []),
                            "covered_elements": result.get("covered_elements", []),
                            "scenes_total": len(outline_scenes) if outline_scenes else 0
                        },
                        is_critical=False
                    )

            except Exception as e:
                # Fall through to simple validation if LLM fails
                print(f"LLM outline alignment check failed: {e}")

        # Fallback: Simple word-matching approach
        content_lower = content.lower()
        outline_summary_lower = outline_summary.lower()
        summary_words = set(word for word in outline_summary_lower.split() if len(word) > 4)
        matched_words = sum(1 for word in summary_words if word in content_lower)
        match_ratio = matched_words / len(summary_words) if summary_words else 0

        issues = []
        score = 1.0

        if match_ratio < 0.2:
            issues.append(f"Content has low alignment with outline summary ({match_ratio*100:.0f}% key words matched)")
            score -= 0.3
        elif match_ratio < 0.4:
            issues.append(f"Content moderately aligned with outline ({match_ratio*100:.0f}% match)")
            score -= 0.15

        # Check scene coverage
        scenes_mentioned = 0
        if outline_scenes:
            scenes_mentioned = sum(1 for scene in outline_scenes if str(scene).lower() in content_lower)
            scene_coverage = scenes_mentioned / len(outline_scenes)

            if scene_coverage < 0.5:
                issues.append(f"Only {scenes_mentioned}/{len(outline_scenes)} outline scenes referenced in content")
                score -= 0.2
            elif scene_coverage < 0.8:
                issues.append(f"Most but not all scenes covered ({scenes_mentioned}/{len(outline_scenes)})")
                score -= 0.1

        suggestions = []
        if match_ratio < 0.4:
            suggestions.append("Review outline summary and ensure key plot points are addressed")
        if outline_scenes and scenes_mentioned < len(outline_scenes):
            missing_scenes = [scene for scene in outline_scenes if str(scene).lower() not in content_lower]
            if missing_scenes:
                suggestions.append(f"Consider incorporating missing scenes: {', '.join(str(s)[:50] for s in missing_scenes[:3])}")

        return VerificationResult(
            agent_name="Outline Alignment",
            passed=score >= 0.7,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "linked_to_outline": True,
                "has_outline_summary": True,
                "summary_match_ratio": round(match_ratio, 2),
                "scenes_total": len(outline_scenes) if outline_scenes else 0,
                "scenes_mentioned": scenes_mentioned if outline_scenes else 0,
                "fallback_method": "simple_word_matching"
            },
            is_critical=False
        )


class CharacterConsistencyAgent:
    """Validates character usage and consistency using AI for name recognition."""

    def __init__(self, llm_client=None, model_config=None):
        """Initialize with LLM client for intelligent name extraction."""
        self.llm_client = llm_client
        self.model_config = model_config

    def verify(
        self,
        chapter_data: Dict[str, Any],
        project_characters: List[Dict[str, Any]]
    ) -> VerificationResult:
        """Verify character references are valid and consistent.

        Args:
            chapter_data: Chapter object as dictionary
            project_characters: List of character objects from project

        Returns:
            VerificationResult with character consistency assessment
        """
        issues = []
        score = 1.0

        content = chapter_data.get("content", "")

        if not content:
            return VerificationResult(
                agent_name="Character Consistency",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=["No content to analyze"],
                details={},
                is_critical=False
            )

        # Build character name set
        character_names = {char["name"].lower() for char in project_characters}
        character_names_list = [char["name"] for char in project_characters]

        # Extract character mentions (use word boundaries for accuracy)
        content_lower = content.lower()
        mentioned_characters = set()
        for name in character_names:
            if re.search(r'\b' + re.escape(name) + r'\b', content_lower):
                mentioned_characters.add(name)

        # Use LLM to extract character/person names if available
        unknown_names_display = []
        print(f"DEBUG: CharacterConsistencyAgent - llm_client={self.llm_client is not None}, model_config={self.model_config is not None}")
        if self.llm_client and self.model_config:
            try:
                print(f"DEBUG: Running LLM character name extraction. Known characters: {character_names_list}")
                # Truncate content if too long (use first 3000 words)
                content_words = content.split()
                if len(content_words) > 3000:
                    analysis_content = ' '.join(content_words[:3000]) + "..."
                else:
                    analysis_content = content

                prompt = f"""Analyze this chapter excerpt and identify ALL character/person names that appear in it, even if mentioned only once.

KNOWN PROJECT CHARACTERS:
{', '.join(character_names_list) if character_names_list else 'None'}

CHAPTER EXCERPT:
{analysis_content}

Instructions:
1. Extract ALL names of characters, people, or sentient beings - even if they appear only once
2. DO NOT include: locations, items, skills, spells, organizations, titles, or common words
3. EXCLUDE the known project characters listed above
4. Include ANY person/character name, regardless of context or whether it seems out of place
5. Use context to distinguish between character names and other proper nouns (places, items, etc.)

IMPORTANT: If you see a name like "John", "Sarah", "Mike", etc. that could be a person, include it even if it seems random or out of context. The author may have accidentally included it.

Return a JSON object with this structure:
{{
  "unknown_character_names": ["name1", "name2", ...],
  "explanation": "Brief explanation of which names were found"
}}

If no unknown character names are found, return an empty array."""

                response = self.llm_client.generate(
                    model_config=self.model_config,
                    prompt=prompt,
                    temperature=0.3,
                    max_tokens=1000
                )

                # Extract and parse JSON from response
                print(f"DEBUG: LLM response: {response[:500]}")
                result = extract_and_parse_json(response)
                print(f"DEBUG: Parsed result: {result}")

                if result and "unknown_character_names" in result:
                    unknown_names_display = result["unknown_character_names"]
                    print(f"DEBUG: Unknown names found: {unknown_names_display}")

                    if unknown_names_display:
                        issues.append(f"Found {len(unknown_names_display)} character/person name(s) not in project: {', '.join(sorted(unknown_names_display))}")

                        # Moderate scoring penalty based on number of unknown names
                        if len(unknown_names_display) > 10:
                            score -= 0.3
                        elif len(unknown_names_display) > 5:
                            score -= 0.2
                        elif len(unknown_names_display) > 2:
                            score -= 0.1

            except Exception as e:
                # Fallback: skip unknown name detection if LLM fails
                issues.append(f"Character name extraction skipped (LLM error: {str(e)[:50]})")
                score -= 0.05
        else:
            # No LLM available - skip unknown name detection
            pass

        # Check if main characters appear
        main_characters = [char for char in project_characters if char.get("role") == "main" or char.get("importance") == "main"]
        if main_characters:
            mentioned_main = sum(1 for char in main_characters if char["name"].lower() in content_lower)
            main_ratio = mentioned_main / len(main_characters)

            if main_ratio < 0.3 and len(content.split()) > 500:
                issues.append(f"Only {mentioned_main}/{len(main_characters)} main characters mentioned in chapter")
                score -= 0.2

        # Calculate overall usage
        usage_ratio = len(mentioned_characters) / len(character_names) if character_names else 0

        score = max(0.0, min(1.0, score))

        suggestions = []
        if character_names and usage_ratio < 0.3 and len(content.split()) > 1000:
            unused_chars = character_names - mentioned_characters
            suggestions.append(f"Consider incorporating more project characters: {', '.join(list(unused_chars)[:5])}")

        # Provide specific suggestions for each unknown name found by LLM
        if unknown_names_display:
            for name in sorted(unknown_names_display)[:10]:  # Limit to first 10 suggestions
                suggestions.append(f"'{name}': Add as a Character if this is a person/creature")

        return VerificationResult(
            agent_name="Character Consistency",
            passed=score >= 0.7,  # Content agents require 0.7 (lenient)
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_characters": len(character_names),
                "mentioned_characters": len(mentioned_characters),
                "usage_ratio": round(usage_ratio, 2),
                "unknown_names_count": len(unknown_names_display),
                "unknown_names": sorted(unknown_names_display) if unknown_names_display else []
            },
            is_critical=len(unknown_names_display) > 0  # Unknown names are critical - likely editing artifacts
        )


class QuestProgressionAgent:
    """Validates quest references and progression."""

    def __init__(self, llm_client=None, model_config=None):
        """Initialize with LLM client for intelligent quest analysis."""
        self.llm_client = llm_client
        self.model_config = model_config

    def verify(
        self,
        chapter_data: Dict[str, Any],
        project_quests: List[Dict[str, Any]],
        start_snapshot: Optional[Dict[str, Any]] = None,
        end_snapshot: Optional[Dict[str, Any]] = None
    ) -> VerificationResult:
        """Verify quest progression is logical.

        Args:
            chapter_data: Chapter object as dictionary
            project_quests: List of quest objects from project
            start_snapshot: START snapshot data (if exists)
            end_snapshot: END snapshot data (if exists)

        Returns:
            VerificationResult with quest progression assessment
        """
        content = chapter_data.get("content", "")

        if not content or len(content.split()) < 100:
            return VerificationResult(
                agent_name="Quest Progression",
                passed=True,
                score=1.0,
                issues=["Content too short for quest analysis"] if content else [],
                suggestions=["No content to analyze"] if not content else [],
                details={"word_count": len(content.split())},
                is_critical=False
            )

        if not project_quests:
            return VerificationResult(
                agent_name="Quest Progression",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=["No project quests defined"],
                details={"total_quests": 0},
                is_critical=False
            )

        # Use LLM for intelligent quest progression analysis if available
        if self.llm_client and self.model_config:
            try:
                # Truncate content if too long
                content_words = content.split()
                if len(content_words) > 4000:
                    analysis_content = ' '.join(content_words[:4000]) + "..."
                else:
                    analysis_content = content

                # Build project quests context
                quests_text = "\n".join([
                    f"- {quest['title']}: {quest.get('description', 'No description')[:150]}"
                    for quest in project_quests[:15]
                ])

                # Build snapshot context if available
                snapshot_context = ""
                if start_snapshot and end_snapshot:
                    start_quests = {q["quest_id"]: q for q in start_snapshot.get("quest_states", [])}
                    end_quests = {q["quest_id"]: q for q in end_snapshot.get("quest_states", [])}

                    quest_changes = []
                    for quest_id, end_quest in end_quests.items():
                        if quest_id in start_quests:
                            start_q = start_quests[quest_id]
                            if start_q.get("status") != end_quest.get("status"):
                                quest_changes.append(
                                    f"  - {end_quest.get('title', quest_id)}: "
                                    f"{start_q.get('status')} → {end_quest.get('status')}"
                                )

                    if quest_changes:
                        snapshot_context = f"\n\nQUEST STATUS CHANGES (from snapshots):\n" + "\n".join(quest_changes)

                prompt = f"""Analyze quest references and progression in this chapter.

PROJECT QUESTS:
{quests_text}
{snapshot_context}

CHAPTER CONTENT:
{analysis_content}

Evaluate quest progression by checking:
1. Are any project quests mentioned or progressed in the chapter?
2. If quest status changes are shown in snapshots, does the content reflect those changes?
3. Are there quest-like objectives mentioned that aren't in the project quest list?
4. Do quest progressions make logical sense (no backward progression)?
5. Are quest objectives and outcomes clear in the narrative?

Provide your analysis in JSON format:
{{
  "score": 0.85,  // Quest progression quality from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],  // Problems with quest handling
  "suggestions": ["suggestion 1", "suggestion 2"],  // How to improve quest integration
  "analysis": "Detailed explanation of quest progression",
  "mentioned_quests": ["quest 1", "quest 2"],  // Project quests found in chapter
  "unknown_objectives": ["objective 1"],  // Quest-like goals not in project
  "progression_issues": ["issue 1"]  // Illogical progressions (if any)
}}

Respond with ONLY valid JSON."""

                response = self.llm_client.generate(
                    model_config=self.model_config,
                    prompt=prompt,
                    temperature=0.3,
                    max_tokens=1500
                )

                result = extract_and_parse_json(response)

                if result and "score" in result:
                    return VerificationResult(
                        agent_name="Quest Progression",
                        passed=result.get("score", 0) >= 0.7,
                        score=result.get("score", 0),
                        issues=result.get("issues", []),
                        suggestions=result.get("suggestions", []),
                        details={
                            "total_quests": len(project_quests),
                            "analysis": result.get("analysis", ""),
                            "mentioned_quests": result.get("mentioned_quests", []),
                            "unknown_objectives": result.get("unknown_objectives", []),
                            "progression_issues": result.get("progression_issues", []),
                            "has_snapshots": bool(start_snapshot and end_snapshot)
                        },
                        is_critical=False
                    )

            except Exception as e:
                # Fall through to simple validation if LLM fails
                print(f"LLM quest progression check failed: {e}")

        # Fallback: Simple pattern matching approach
        content_lower = content.lower()
        quest_titles = {quest["title"].lower() for quest in project_quests}
        mentioned_quests = {title for title in quest_titles if title in content_lower}

        issues = []
        score = 1.0

        # Check for unknown quest references
        quest_patterns = re.findall(r'(?:quest|mission|task)\s+(?:for|to|of)\s+([^.!?,]+)', content_lower, re.IGNORECASE)
        if quest_patterns and len(quest_patterns) > len(mentioned_quests):
            issues.append(f"Content references quest-like objectives not in project quest list")
            score -= 0.1

        # Check snapshot quest progression if available
        if start_snapshot and end_snapshot:
            start_quests = {q["quest_id"]: q for q in start_snapshot.get("quest_states", [])}
            end_quests = {q["quest_id"]: q for q in end_snapshot.get("quest_states", [])}

            for quest_id, end_quest in end_quests.items():
                if quest_id in start_quests:
                    start_status = start_quests[quest_id].get("status")
                    end_status = end_quest.get("status")

                    status_order = {"not_started": 0, "in_progress": 1, "completed": 2, "failed": 2}
                    start_level = status_order.get(start_status, 0)
                    end_level = status_order.get(end_status, 0)

                    if end_level < start_level:
                        quest_title = end_quest.get("title", quest_id)
                        issues.append(f"Quest '{quest_title}' status went backward: {start_status} → {end_status}")
                        score -= 0.3

        suggestions = []
        if mentioned_quests:
            suggestions.append(f"Chapter references {len(mentioned_quests)} project quest(s)")
        if not mentioned_quests and len(project_quests) > 0 and len(content.split()) > 1000:
            suggestions.append("Consider weaving project quests into chapter narrative")

        return VerificationResult(
            agent_name="Quest Progression",
            passed=score >= 0.7,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_quests": len(quest_titles),
                "mentioned_quests": len(mentioned_quests),
                "has_snapshots": bool(start_snapshot and end_snapshot),
                "fallback_method": "simple_pattern_matching"
            },
            is_critical=False
        )


# ============================================================================
# CONTINUITY & SNAPSHOT AGENTS
# ============================================================================

class SnapshotConsistencyAgent:
    """Validates START/END snapshots are logical and consistent."""

    @staticmethod
    def verify(
        chapter_data: Dict[str, Any],
        start_snapshot: Optional[Dict[str, Any]] = None,
        end_snapshot: Optional[Dict[str, Any]] = None
    ) -> VerificationResult:
        """Verify snapshot consistency.

        Args:
            chapter_data: Chapter object as dictionary
            start_snapshot: START snapshot data
            end_snapshot: END snapshot data

        Returns:
            VerificationResult with snapshot consistency assessment
        """
        issues = []
        score = 1.0

        # Check START snapshot exists
        if not start_snapshot:
            issues.append("Missing START snapshot - required for progression tracking")
            score -= 0.5

        # Check END snapshot (less critical if chapter not marked complete)
        is_complete = chapter_data.get("status") == "completed" or end_snapshot is not None

        if is_complete and not end_snapshot:
            issues.append("Chapter marked complete but missing END snapshot")
            score -= 0.3

        # If we have both snapshots, validate progression
        if start_snapshot and end_snapshot:
            start_chars = {c["character_id"]: c for c in start_snapshot.get("character_states", [])}
            end_chars = {c["character_id"]: c for c in end_snapshot.get("character_states", [])}

            # Check character state progression
            for char_id, end_state in end_chars.items():
                if char_id in start_chars:
                    start_state = start_chars[char_id]
                    char_name = end_state.get("name", char_id)

                    # Check level progression (should not decrease)
                    start_level = start_state.get("level", 0)
                    end_level = end_state.get("level", 0)

                    if end_level < start_level:
                        issues.append(f"Character '{char_name}' level decreased: {start_level} → {end_level} (impossible)")
                        score -= 0.3

                    # Check for resurrection
                    start_status = start_state.get("status", "alive")
                    end_status = end_state.get("status", "alive")

                    if start_status == "dead" and end_status == "alive":
                        issues.append(f"Character '{char_name}' resurrected without explanation")
                        score -= 0.4
                    elif start_status == "alive" and end_status == "dead":
                        # This is fine - character can die in chapter
                        pass

            # Check quest progression
            start_quests = {q["quest_id"]: q for q in start_snapshot.get("quest_states", [])}
            end_quests = {q["quest_id"]: q for q in end_snapshot.get("quest_states", [])}

            for quest_id, end_quest in end_quests.items():
                if quest_id in start_quests:
                    start_quest_status = start_quests[quest_id].get("status")
                    end_quest_status = end_quest.get("status")

                    # Quests should only progress forward
                    status_order = {"not_started": 0, "in_progress": 1, "completed": 2, "failed": 2}

                    start_order = status_order.get(start_quest_status, 0)
                    end_order = status_order.get(end_quest_status, 0)

                    if end_order < start_order:
                        quest_title = end_quest.get("title", quest_id)
                        issues.append(f"Quest '{quest_title}' status regressed: {start_quest_status} → {end_quest_status}")
                        score -= 0.2

        score = max(0.0, min(1.0, score))

        suggestions = []
        if not start_snapshot:
            suggestions.append("Create START snapshot to track character/quest states")
        if is_complete and not end_snapshot:
            suggestions.append("Create END snapshot to capture final states")
        if issues:
            suggestions.append("Review snapshot data for logical progression")

        return VerificationResult(
            agent_name="Snapshot Consistency",
            passed=score >= 0.8,  # CRITICAL agent requires 0.8
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "has_start_snapshot": bool(start_snapshot),
                "has_end_snapshot": bool(end_snapshot),
                "start_character_count": len(start_snapshot.get("character_states", [])) if start_snapshot else 0,
                "end_character_count": len(end_snapshot.get("character_states", [])) if end_snapshot else 0,
                "start_quest_count": len(start_snapshot.get("quest_states", [])) if start_snapshot else 0,
                "end_quest_count": len(end_snapshot.get("quest_states", [])) if end_snapshot else 0
            },
            is_critical=True  # CRITICAL: Snapshots maintain story continuity
        )


class ChapterSequenceAgent:
    """Validates chapter fits with previous/next chapters in sequence."""

    @staticmethod
    def verify(
        chapter_data: Dict[str, Any],
        previous_chapter: Optional[Dict[str, Any]] = None,
        previous_end_snapshot: Optional[Dict[str, Any]] = None,
        current_start_snapshot: Optional[Dict[str, Any]] = None
    ) -> VerificationResult:
        """Verify chapter sequence continuity.

        Args:
            chapter_data: Current chapter object as dictionary
            previous_chapter: Previous chapter in sequence (if exists)
            previous_end_snapshot: END snapshot of previous chapter
            current_start_snapshot: START snapshot of current chapter

        Returns:
            VerificationResult with sequence continuity assessment
        """
        issues = []
        score = 1.0

        # If no previous chapter, this is first chapter - nothing to check
        if not previous_chapter:
            return VerificationResult(
                agent_name="Chapter Sequence",
                passed=True,
                score=1.0,
                issues=[],
                suggestions=["First chapter in sequence - no previous chapter to validate against"],
                details={"is_first_chapter": True},
                is_critical=False
            )

        # Check if previous chapter END matches current chapter START
        if previous_end_snapshot and current_start_snapshot:
            prev_chars = {c["character_id"]: c for c in previous_end_snapshot.get("character_states", [])}
            curr_chars = {c["character_id"]: c for c in current_start_snapshot.get("character_states", [])}

            # Check character state continuity
            for char_id, curr_state in curr_chars.items():
                if char_id in prev_chars:
                    prev_state = prev_chars[char_id]
                    char_name = curr_state.get("name", char_id)

                    # Level should match or be higher (can't decrease between chapters)
                    prev_level = prev_state.get("level", 0)
                    curr_level = curr_state.get("level", 0)

                    if curr_level < prev_level:
                        issues.append(f"Character '{char_name}' level decreased between chapters: {prev_level} → {curr_level}")
                        score -= 0.3
                    elif curr_level > prev_level + 5:
                        # Significant level jump might be unintended
                        issues.append(f"Character '{char_name}' level jumped significantly: {prev_level} → {curr_level}")
                        score -= 0.1

                    # Status should be continuous
                    prev_status = prev_state.get("status", "alive")
                    curr_status = curr_state.get("status", "alive")

                    if prev_status == "dead" and curr_status == "alive":
                        issues.append(f"Character '{char_name}' was dead at end of previous chapter but alive at start of this one")
                        score -= 0.4

            # Check quest state continuity
            prev_quests = {q["quest_id"]: q for q in previous_end_snapshot.get("quest_states", [])}
            curr_quests = {q["quest_id"]: q for q in current_start_snapshot.get("quest_states", [])}

            for quest_id, curr_quest in curr_quests.items():
                if quest_id in prev_quests:
                    prev_quest = prev_quests[quest_id]
                    quest_title = curr_quest.get("title", quest_id)

                    prev_quest_status = prev_quest.get("status")
                    curr_quest_status = curr_quest.get("status")

                    # Quest completed in previous chapter shouldn't be in_progress in current
                    if prev_quest_status == "completed" and curr_quest_status == "in_progress":
                        issues.append(f"Quest '{quest_title}' was completed in previous chapter but is in_progress in this one")
                        score -= 0.3

        elif previous_chapter and not (previous_end_snapshot and current_start_snapshot):
            # Missing snapshots for comparison
            issues.append("Missing snapshots to verify continuity with previous chapter")
            score -= 0.2

        score = max(0.0, min(1.0, score))

        suggestions = []
        if issues:
            suggestions.append("Review chapter progression to ensure logical continuity")
        if not current_start_snapshot:
            suggestions.append("Create START snapshot to enable sequence validation")

        return VerificationResult(
            agent_name="Chapter Sequence",
            passed=score >= 0.7,  # Content agents require 0.7
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "has_previous_chapter": bool(previous_chapter),
                "has_previous_end_snapshot": bool(previous_end_snapshot),
                "has_current_start_snapshot": bool(current_start_snapshot),
                "can_validate_continuity": bool(previous_end_snapshot and current_start_snapshot)
            },
            is_critical=False
        )


# ============================================================================
# NARRATIVE QUALITY AGENTS (AI-Powered)
# ============================================================================

class BaseAIAgent:
    """Base class for AI-powered agents to reduce code duplication."""

    def __init__(self, llm_client, model_config):
        """Initialize AI agent with LLM client and model config."""
        self.llm_client = llm_client
        self.model_config = model_config

    def _analyze_with_llm(
        self,
        agent_name: str,
        content: str,
        prompt: str,
        min_word_count: int = 100,
        passing_score: float = 0.7,
        is_critical: bool = False
    ) -> VerificationResult:
        """Generic LLM analysis method to reduce duplication.

        Args:
            agent_name: Name of the agent
            content: Chapter content to analyze
            prompt: LLM prompt for analysis
            min_word_count: Minimum words required for analysis
            passing_score: Minimum score to pass
            is_critical: Whether this is a critical check

        Returns:
            VerificationResult with LLM analysis
        """
        if not content or len(content.split()) < min_word_count:
            return VerificationResult(
                agent_name=agent_name,
                passed=True,
                score=1.0,
                issues=[f"Content too short for {agent_name.lower()} analysis"],
                suggestions=[],
                details={"word_count": len(content.split())},
                is_critical=False
            )

        try:
            # Truncate content if needed
            content_words = content.split()
            if len(content_words) > 4000:
                analysis_content = ' '.join(content_words[:4000]) + "..."
            else:
                analysis_content = content

            # Replace content placeholder in prompt
            formatted_prompt = prompt.replace("{content}", analysis_content)

            response = self.llm_client.generate(
                model_config=self.model_config,
                prompt=formatted_prompt,
                temperature=0.3,
                max_tokens=1500
            )

            result = extract_and_parse_json(response, fallback_on_error=False)

            return VerificationResult(
                agent_name=agent_name,
                passed=result.get("score", 0) >= passing_score,
                score=result.get("score", 0),
                issues=result.get("issues", []),
                suggestions=result.get("suggestions", []),
                details={"analysis": result.get("analysis", "")},
                is_critical=is_critical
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


class ProseQualityAgent(BaseAIAgent):
    """AI-powered assessment of prose quality."""

    def verify(self, chapter_data: Dict[str, Any]) -> VerificationResult:
        """Analyze prose quality using AI."""
        prompt = """Analyze the prose quality of this chapter content.

CHAPTER CONTENT:
{content}

Evaluate:
1. Grammar and spelling quality
2. Sentence structure variety and flow
3. Readability and clarity
4. Dialogue quality (if present)
5. Descriptive language effectiveness

Provide your analysis in JSON format:
{{
  "score": 0.85,  // Overall prose quality score from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],  // Specific problems found
  "suggestions": ["suggestion 1", "suggestion 2"],  // Improvement recommendations
  "analysis": "Detailed analysis of prose quality"
}}

Respond with ONLY valid JSON."""

        return self._analyze_with_llm(
            agent_name="Prose Quality",
            content=chapter_data.get("content", ""),
            prompt=prompt,
            min_word_count=100,
            passing_score=0.7
        )


class PacingAnalyzerAgent(BaseAIAgent):
    """AI-powered narrative pacing analysis."""

    def verify(self, chapter_data: Dict[str, Any]) -> VerificationResult:
        """Analyze narrative pacing using AI."""
        prompt = """Analyze the narrative pacing of this chapter.

CHAPTER CONTENT:
{content}

Evaluate:
1. Does it have a clear beginning, middle, and end?
2. Is tension built and released appropriately?
3. Are there slow sections that drag?
4. Does the chapter end with a hook for the next?
5. Is action/dialogue/description balanced?

Provide your analysis in JSON format:
{{
  "score": 0.80,  // Pacing quality score from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],
  "suggestions": ["suggestion 1", "suggestion 2"],
  "analysis": "Detailed pacing analysis"
}}

Respond with ONLY valid JSON."""

        return self._analyze_with_llm(
            agent_name="Pacing Analyzer",
            content=chapter_data.get("content", ""),
            prompt=prompt,
            min_word_count=200,
            passing_score=0.7
        )


class CharacterVoiceAgent(BaseAIAgent):
    """AI-powered character voice consistency analysis."""

    def verify(
        self,
        chapter_data: Dict[str, Any],
        project_characters: List[Dict[str, Any]]
    ) -> VerificationResult:
        """Analyze character voice consistency using AI."""
        content = chapter_data.get("content", "")

        # Build character context
        char_context = "\n".join([
            f"- {char['name']}: {char.get('description', 'No description')[:200]}"
            for char in project_characters[:10]
        ])

        prompt = f"""Analyze character voices in this chapter.

CHARACTER DESCRIPTIONS:
{char_context}

CHAPTER CONTENT:
{{content}}

Evaluate:
1. Do characters sound distinct from each other?
2. Is dialogue consistent with character personalities?
3. Are character motivations clear?
4. Do characters behave according to their traits?

Provide your analysis in JSON format:
{{{{
  "score": 0.75,  // Character voice quality from 0.0 to 1.0
  "issues": ["issue 1", "issue 2"],
  "suggestions": ["suggestion 1", "suggestion 2"],
  "analysis": "Detailed character voice analysis"
}}}}

Respond with ONLY valid JSON."""

        return self._analyze_with_llm(
            agent_name="Character Voice",
            content=content,
            prompt=prompt,
            min_word_count=200,
            passing_score=0.7
        )


class ShowDontTellAgent(BaseAIAgent):
    """AI-powered 'show don't tell' principle analysis."""

    def verify(self, chapter_data: Dict[str, Any]) -> VerificationResult:
        """Analyze show vs tell using AI."""
        prompt = """Analyze how well this chapter shows vs tells.

CHAPTER CONTENT:
{content}

Evaluate:
1. Are emotions shown through actions/dialogue vs stated?
2. Is world-building woven in naturally?
3. Are there excessive info-dumps?
4. Does description engage the senses?

Provide SPECIFIC EXAMPLES of "telling" that could be "showing".

Provide your analysis in JSON format:
{{
  "score": 0.70,  // Show-don't-tell quality from 0.0 to 1.0
  "issues": ["Tells emotions: 'He was angry'", "Info dump about history"],
  "suggestions": ["Show anger through actions", "Weave history into dialogue"],
  "analysis": "Detailed show-vs-tell analysis with examples"
}}

Respond with ONLY valid JSON."""

        return self._analyze_with_llm(
            agent_name="Show Don't Tell",
            content=chapter_data.get("content", ""),
            prompt=prompt,
            min_word_count=200,
            passing_score=0.7
        )


# ============================================================================
# SCORING AGENT
# ============================================================================

class ChapterScoringAgent:
    """Calculates overall chapter quality score."""

    # Default weights for different agent categories
    DEFAULT_WEIGHTS = {
        # Critical agents (40% total) - Must pass for acceptable chapter
        "Content Completeness": 0.15,
        "Word Count Validator": 0.15,
        "Snapshot Consistency": 0.10,

        # Content quality (30% total)
        "Outline Alignment": 0.10,
        "Character Consistency": 0.10,
        "Quest Progression": 0.05,
        "Chapter Sequence": 0.05,

        # Narrative quality AI (20% total)
        "Prose Quality": 0.08,
        "Pacing Analyzer": 0.06,
        "Character Voice": 0.03,
        "Show Don't Tell": 0.03,

        # Technical quality (10% total) - Will add in future
        # "Dialogue Formatting": 0.05,
        # "Repetition Detection": 0.05,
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
        weights = custom_weights or ChapterScoringAgent.DEFAULT_WEIGHTS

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


# ============================================================================
# MAIN VERIFICATION ORCHESTRATOR
# ============================================================================

class ChapterVerificationOrchestrator:
    """Orchestrates all chapter verification agents."""

    def __init__(
        self,
        llm_client: Optional['LLMClient'] = None,
        model_config: Optional['AgentModelConfig'] = None
    ):
        """Initialize the orchestrator.

        Args:
            llm_client: LLMClient instance (if None, creates default)
            model_config: AgentModelConfig instance (if None, uses DEFAULT_AGENT_CONFIG)
        """
        from app.agents.llm_config import create_llm_client, DEFAULT_AGENT_CONFIG
        from app.config import settings

        if llm_client is None:
            anthropic_key = settings.ANTHROPIC_API_KEY
            if not anthropic_key:
                raise ValueError("Anthropic API key not configured")
            llm_client = create_llm_client(anthropic_key=anthropic_key)

        self.llm_client = llm_client
        self.model_config = model_config or DEFAULT_AGENT_CONFIG

        # Get verification model configuration
        self.verification_model = self.model_config.get_model_config("verification")

    def verify_chapter(
        self,
        chapter_data: Dict[str, Any],
        project_data: Dict[str, Any],
        target_word_count: Optional[int] = None,
        min_word_count: int = 500,
        enable_ai_agents: bool = True,
        check_sequence: bool = False
    ) -> Dict[str, Any]:
        """Run all verification agents on a chapter.

        Args:
            chapter_data: The chapter object as dictionary
            project_data: Project context (characters, quests, outline, etc.)
            target_word_count: Expected word count (if None, skip word count validation)
            min_word_count: Minimum acceptable word count
            enable_ai_agents: Whether to run AI-powered agents (slower but more thorough)
            check_sequence: Whether to validate against previous chapter

        Returns:
            Dictionary with all verification results
        """
        results = []

        # Run structural integrity agents
        results.append(ContentCompletenessAgent.verify(chapter_data, min_word_count))

        if target_word_count and target_word_count > 0:
            results.append(WordCountValidatorAgent.verify(chapter_data, target_word_count))

        # Run quick validation for genre-specific issues
        from app.utils.quick_validation import QuickValidator
        genre = project_data.get("genre", "LitRPG")
        quick_validator = QuickValidator(genre=genre)
        quick_result = quick_validator.validate(
            content=chapter_data.get("content", ""),
            title=chapter_data.get("title", "")
        )

        # Convert quick validation to VerificationResult format
        if not quick_result["valid"] or quick_result.get("warnings") or quick_result.get("errors"):
            issues = []
            suggestions = []

            for error in quick_result.get("errors", []):
                issues.append(error.get("message", str(error)))
                if error.get("suggestion"):
                    suggestions.append(error["suggestion"])

            for warning in quick_result.get("warnings", []):
                issues.append(warning.get("message", str(warning)))
                if warning.get("suggestion"):
                    suggestions.append(warning["suggestion"])

            score = 1.0 if not quick_result.get("errors") else 0.5
            score -= len(quick_result.get("warnings", [])) * 0.1
            score = max(0.0, min(1.0, score))

            results.append(VerificationResult(
                agent_name="Genre Consistency",
                passed=quick_result["valid"] and len(quick_result.get("warnings", [])) == 0,
                score=score,
                issues=issues,
                suggestions=suggestions,
                details=quick_result,
                is_critical=len(quick_result.get("errors", [])) > 0
            ))

        # Run content quality agents
        outline_chapter_data = None
        if chapter_data.get("outline_id") and "outline" in project_data:
            # Try to find corresponding outline chapter
            outline = project_data["outline"]
            if outline and "structure" in outline:
                act_num = chapter_data.get("act_number")
                chapter_num = chapter_data.get("outline_chapter_number")

                if act_num is not None and chapter_num is not None:
                    for act in outline["structure"]:
                        if act.get("act_number") == act_num or act.get("number") == act_num:
                            for ch in act.get("chapters", []):
                                if ch.get("number") == chapter_num:
                                    outline_chapter_data = ch
                                    break

        outline_agent = OutlineAlignmentAgent(self.llm_client, self.verification_model)
        results.append(outline_agent.verify(chapter_data, outline_chapter_data))

        if "characters" in project_data:
            char_agent = CharacterConsistencyAgent(self.llm_client, self.verification_model)
            results.append(char_agent.verify(
                chapter_data,
                project_data["characters"]
            ))

        # Get snapshots
        start_snapshot = None
        end_snapshot = None
        if "snapshots" in chapter_data:
            for snapshot in chapter_data["snapshots"]:
                if snapshot.get("snapshot_type") == "start":
                    start_snapshot = snapshot
                elif snapshot.get("snapshot_type") == "end":
                    end_snapshot = snapshot

        if "quests" in project_data:
            quest_agent = QuestProgressionAgent(self.llm_client, self.verification_model)
            results.append(quest_agent.verify(
                chapter_data,
                project_data["quests"],
                start_snapshot,
                end_snapshot
            ))

        # Run continuity & snapshot agents
        results.append(SnapshotConsistencyAgent.verify(
            chapter_data,
            start_snapshot,
            end_snapshot
        ))

        if check_sequence and "previous_chapter" in project_data:
            previous_chapter = project_data["previous_chapter"]
            previous_end_snapshot = None

            if "snapshots" in previous_chapter:
                for snapshot in previous_chapter["snapshots"]:
                    if snapshot.get("snapshot_type") == "end":
                        previous_end_snapshot = snapshot

            results.append(ChapterSequenceAgent.verify(
                chapter_data,
                previous_chapter,
                previous_end_snapshot,
                start_snapshot
            ))

        # Run AI-powered narrative agents (optional)
        if enable_ai_agents and self.llm_client:
            try:
                prose_agent = ProseQualityAgent(self.llm_client, self.verification_model)
                results.append(prose_agent.verify(chapter_data))

                pacing_agent = PacingAnalyzerAgent(self.llm_client, self.verification_model)
                results.append(pacing_agent.verify(chapter_data))

                if "characters" in project_data:
                    voice_agent = CharacterVoiceAgent(self.llm_client, self.verification_model)
                    results.append(voice_agent.verify(chapter_data, project_data["characters"]))

                show_tell_agent = ShowDontTellAgent(self.llm_client, self.verification_model)
                results.append(show_tell_agent.verify(chapter_data))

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

        # Calculate overall score
        overall_result = ChapterScoringAgent.calculate_overall_score(results)

        # Debug: print all agents with their issues
        print("\n=== VERIFICATION RESULTS DEBUG ===")
        failed_results = [r for r in results if not r.passed]
        passed_with_issues = [r for r in results if r.passed and r.issues]

        # Print ALL agent scores
        print("\nAll Agent Scores:")
        for r in results:
            print(f"  {r.agent_name}: {r.score}")

        # Calculate and compare both averages
        simple_average = sum(r.score for r in results) / len(results) if results else 0.0
        weighted_score = overall_result.score
        print(f"\nSimple Average (Summary): {simple_average:.3f} ({simple_average*100:.1f}%)")
        print(f"Weighted Score (Overall): {weighted_score:.3f} ({weighted_score*100:.1f}%)")
        print(f"Difference: {abs(simple_average - weighted_score):.3f}")

        print(f"\nTotal agents: {len(results)}")
        print(f"Passed agents: {sum(1 for r in results if r.passed)}")
        print(f"Failed agents: {len(failed_results)}")
        print(f"Passed agents with issues: {len(passed_with_issues)}")

        for r in failed_results:
            print(f"\nFailed Agent: {r.agent_name}")
            print(f"  Passed: {r.passed}")
            print(f"  Score: {r.score}")
            print(f"  Is Critical: {r.is_critical}")
            print(f"  Issues: {r.issues}")
            print(f"  Suggestions: {r.suggestions}")

        for r in passed_with_issues:
            print(f"\nPassed Agent (with issues): {r.agent_name}")
            print(f"  Passed: {r.passed}")
            print(f"  Score: {r.score}")
            print(f"  Is Critical: {r.is_critical}")
            print(f"  Issues: {r.issues}")
            print(f"  Suggestions: {r.suggestions}")
        print("=== END DEBUG ===\n")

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
