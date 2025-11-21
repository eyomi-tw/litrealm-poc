"""Agent for analyzing chapter content and deriving character progression."""

import json
from typing import Dict, List, Any, Optional
from langchain_anthropic import ChatAnthropic
from app.config import settings
from app.agents.llm_config import MODEL_CATALOG


class CharacterProgressionAnalyzer:
    """
    Analyzes chapter content to automatically derive character progression.

    This agent reads the chapter text and determines:
    - Level ups based on achievements/milestones
    - Stat increases based on training/events
    - New skills learned
    - Inventory changes (items gained/lost)
    - Personality trait development
    - Quest status updates
    """

    def __init__(self):
        """Initialize the analyzer with Claude Sonnet for high-quality analysis."""
        # Use Sonnet for analysis - we need accuracy here
        model_config = MODEL_CATALOG["claude-3-5-sonnet-20241022"]

        self.llm = ChatAnthropic(
            model=model_config.model_id,
            api_key=settings.ANTHROPIC_API_KEY,
            temperature=0.3,  # Lower temperature for more consistent analysis
            max_tokens=4000
        )

    def analyze_chapter(
        self,
        chapter_content: str,
        chapter_title: str,
        start_character_states: List[Dict[str, Any]],
        start_quest_states: List[Dict[str, Any]],
        genre: str = "LitRPG"
    ) -> Dict[str, Any]:
        """
        Analyze chapter content and derive character/quest progression.

        Args:
            chapter_content: The full chapter text
            chapter_title: Chapter title for context
            start_character_states: Character states at chapter START
            start_quest_states: Quest states at chapter START
            genre: Story genre for context

        Returns:
            Dictionary containing updated character and quest states
        """
        # Build context for analysis
        characters_context = self._format_characters(start_character_states)
        quests_context = self._format_quests(start_quest_states)

        # Create analysis prompt
        prompt = self._build_analysis_prompt(
            chapter_content=chapter_content,
            chapter_title=chapter_title,
            characters_context=characters_context,
            quests_context=quests_context,
            genre=genre
        )

        # Call LLM for analysis
        response = self.llm.invoke(prompt)

        # Parse response
        try:
            # Extract JSON from response
            result = self._parse_llm_response(response.content)
            return result
        except Exception as e:
            print(f"Error parsing LLM response: {e}")
            # Return START states unchanged if parsing fails
            return {
                "character_states": start_character_states,
                "quest_states": start_quest_states,
                "analysis_notes": f"Error analyzing chapter: {str(e)}"
            }

    def _format_characters(self, character_states: List[Dict[str, Any]]) -> str:
        """Format character states for prompt."""
        if not character_states:
            return "No characters tracked."

        lines = []
        for char in character_states:
            name = char.get("name", "Unknown")
            level = char.get("level", 1)
            class_name = char.get("class_name", "N/A")
            stats = char.get("stats", {})
            skills = char.get("skills", [])
            inventory = char.get("inventory", [])

            lines.append(f"\n**{name}** (Level {level} {class_name})")
            lines.append(f"  Stats: {json.dumps(stats)}")
            lines.append(f"  Skills: {json.dumps(skills[:5])}")  # First 5 skills
            lines.append(f"  Inventory: {json.dumps(inventory[:5])}")  # First 5 items

        return "\n".join(lines)

    def _format_quests(self, quest_states: List[Dict[str, Any]]) -> str:
        """Format quest states for prompt."""
        if not quest_states:
            return "No quests tracked."

        lines = []
        for quest in quest_states:
            title = quest.get("quest_title", quest.get("title", "Untitled"))
            status = quest.get("status", "unknown")
            objectives = quest.get("objectives", [])

            lines.append(f"\n**{title}** - Status: {status}")
            if objectives:
                lines.append(f"  Objectives: {json.dumps(objectives[:3])}")  # First 3

        return "\n".join(lines)

    def _build_analysis_prompt(
        self,
        chapter_content: str,
        chapter_title: str,
        characters_context: str,
        quests_context: str,
        genre: str
    ) -> str:
        """Build the analysis prompt for the LLM."""
        return f"""You are an expert {genre} content analyzer. Your task is to analyze a chapter and determine how characters and quests have progressed based on what happened in the story.

# Chapter: {chapter_title}

# Characters at START of Chapter:
{characters_context}

# Quests at START of Chapter:
{quests_context}

# Chapter Content:
{chapter_content[:6000]}  {"..." if len(chapter_content) > 6000 else ""}

---

# Your Task:

Carefully read the chapter and determine:

1. **Character Progression**: For each character that appeared or was mentioned:
   - Did they level up? (based on achievements, XP gains, explicit mentions)
   - Did their stats increase? (training, events, power-ups)
   - Did they learn new skills? (explicitly shown or mentioned)
   - Did their inventory change? (items gained, lost, or used)
   - Did their personality/traits develop? (character growth, decisions)

2. **Quest Updates**: For each quest:
   - Did the status change? (not_started → in_progress → completed/failed)
   - Were objectives completed?
   - Were new objectives added?

# Response Format:

Return ONLY valid JSON with this exact structure (no additional text):

```json
{{
  "character_states": [
    {{
      "character_id": "uuid-from-start-state",
      "name": "Character Name",
      "level": <updated_level>,
      "class_name": "Class Name",
      "stats": {{"strength": X, "intelligence": Y, ...}},
      "skills": ["skill1", "skill2", ...],
      "inventory": ["item1", "item2", ...],
      "personality_traits": "Updated traits",
      "progression_notes": "Brief explanation of changes"
    }}
  ],
  "quest_states": [
    {{
      "quest_id": "uuid-from-start-state",
      "quest_title": "Quest Name",
      "status": "in_progress or completed",
      "objectives": [
        {{"text": "Objective text", "completed": true/false}}
      ],
      "progression_notes": "Brief explanation of changes"
    }}
  ],
  "analysis_notes": "Overall summary of progression in this chapter"
}}
```

# Important Rules:

1. **Preserve IDs**: Keep the same character_id and quest_id from START states
2. **Be Conservative**: Only make changes you can clearly justify from the chapter text
3. **No Progression = No Change**: If a character doesn't appear or nothing happens to them, keep their START state exactly
4. **Typical LitRPG Level Scaling**:
   - Level 1-10: Early story, 1-2 level ups per major arc
   - Level 10-30: Mid story, level up every 2-3 significant achievements
   - Level 30+: Late story, level ups are rare and meaningful
5. **Stat Increases**: Should be modest (1-5 points) unless explicitly stated otherwise
6. **Skills**: Only add skills that are clearly learned/acquired in the chapter
7. **Inventory**: Track items explicitly mentioned as gained or lost
8. **Quest Status Logic**:
   - not_started: Quest mentioned but not begun
   - in_progress: Quest actively being worked on
   - completed: Quest explicitly finished/resolved
   - failed: Quest explicitly failed

Return ONLY the JSON, no markdown code blocks, no explanations."""

    def _parse_llm_response(self, response_text: str) -> Dict[str, Any]:
        """Parse the LLM's JSON response."""
        # Remove markdown code blocks if present
        cleaned = response_text.strip()

        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]

        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]

        cleaned = cleaned.strip()

        # Parse JSON
        result = json.loads(cleaned)

        # Validate structure
        if "character_states" not in result:
            result["character_states"] = []
        if "quest_states" not in result:
            result["quest_states"] = []
        if "analysis_notes" not in result:
            result["analysis_notes"] = "Analysis completed"

        return result
