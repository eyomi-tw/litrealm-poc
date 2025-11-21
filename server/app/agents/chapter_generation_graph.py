"""LangGraph-based chapter content generation with validation loop.

This module implements an iterative chapter generation workflow that:
1. Generates chapter content using AI
2. Validates the content using verification agents
3. Refines and regenerates if validation fails
4. Ensures word count and quality requirements are met
"""

from typing import Dict, List, Any, Optional, TypedDict, Annotated
from langgraph.graph import StateGraph, END
import operator
import json

from app.agents.chapter_verification import (
    WordCountValidatorAgent,
    VerificationResult
)
from app.agents.llm_config import (
    LLMClient,
    AgentModelConfig,
    DEFAULT_AGENT_CONFIG,
    create_llm_client,
    ModelConfig
)
from app.utils.text import count_words
from app.config import settings


class ChapterGenerationState(TypedDict):
    """State for the chapter generation graph."""
    # Input
    chapter_title: str
    chapter_summary: str
    target_word_count: int
    project_context: Dict[str, Any]  # Project, characters, quests, previous chapters

    # Processing state
    current_content: str
    iteration: int
    max_iterations: int

    # Verification results
    validation_result: Optional[Dict[str, Any]]
    word_count: int
    validation_score: float

    # Iteration history
    iteration_history: Annotated[List[Dict[str, Any]], operator.add]

    # Control flow
    should_refine: bool
    refinement_feedback: str
    error_message: Optional[str]


class ChapterGenerationGraph:
    """LangGraph orchestrator for iterative chapter content generation with validation."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        model_config: Optional[AgentModelConfig] = None,
        max_iterations: int = 3,
        min_acceptable_score: float = 0.8
    ):
        """
        Initialize the chapter generation graph.

        Args:
            llm_client: Configured LLM client (if None, creates default with Anthropic)
            model_config: Model configuration for generation tasks
            max_iterations: Maximum generation iterations (prevents infinite loops)
            min_acceptable_score: Minimum validation score to accept (0.0 to 1.0)
        """
        # Initialize LLM client
        if llm_client is None:
            anthropic_key = settings.ANTHROPIC_API_KEY
            if not anthropic_key:
                raise ValueError("Anthropic API key not configured and no LLM client provided")
            llm_client = create_llm_client(anthropic_key=anthropic_key)

        self.llm_client = llm_client
        self.model_config = model_config or DEFAULT_AGENT_CONFIG
        self.max_iterations = max_iterations
        self.min_acceptable_score = min_acceptable_score

        # Build the graph
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(ChapterGenerationState)

        # Add nodes
        workflow.add_node("generate_content", self._generate_content_node)
        workflow.add_node("validate_content", self._validate_content_node)
        workflow.add_node("evaluate_quality", self._evaluate_quality_node)

        # Set entry point
        workflow.set_entry_point("generate_content")

        # Add edges
        workflow.add_edge("generate_content", "validate_content")
        workflow.add_edge("validate_content", "evaluate_quality")

        # Conditional edge from evaluation
        workflow.add_conditional_edges(
            "evaluate_quality",
            self._should_continue_generating,
            {
                "refine": "generate_content",
                "finish": END
            }
        )

        return workflow.compile()

    def _generate_content_node(self, state: ChapterGenerationState) -> ChapterGenerationState:
        """Node: Generate chapter content using AI."""
        iteration = state["iteration"]
        print(f"[Iteration {iteration}] Generating chapter content...")

        # Build generation prompt
        if iteration == 1:
            # First attempt - use full prompt
            prompt = self._build_initial_prompt(state)
        else:
            # Refinement attempt - include feedback
            prompt = self._build_refinement_prompt(state)

        try:
            # Use Sonnet 4.5 model from catalog for better instruction following
            from app.agents.llm_config import MODEL_CATALOG

            model_config = MODEL_CATALOG["claude-sonnet-4-5-20250929"]

            # Generate content
            content = self.llm_client.generate(
                model_config=model_config,
                prompt=prompt,
                system_prompt=self._build_system_prompt(state)
            )

            state["current_content"] = content.strip()
            state["word_count"] = count_words(content)
            state["error_message"] = None

            print(f"[Iteration {iteration}] Generated {state['word_count']} words")

        except Exception as e:
            print(f"[Iteration {iteration}] Generation failed: {str(e)}")
            state["error_message"] = f"Generation failed: {str(e)}"
            state["should_refine"] = False

        return state

    def _validate_content_node(self, state: ChapterGenerationState) -> ChapterGenerationState:
        """Node: Validate generated content using verification agents."""
        iteration = state["iteration"]
        print(f"[Iteration {iteration}] Validating content...")

        # Prepare chapter data for validation
        chapter_data = {
            "content": state["current_content"],
            "title": state["chapter_title"]
        }

        # Run word count validator
        validation_result = WordCountValidatorAgent.verify(
            chapter_data,
            target_word_count=state["target_word_count"]
        )

        state["validation_result"] = validation_result.to_dict()
        state["validation_score"] = validation_result.score

        print(f"[Iteration {iteration}] Validation score: {validation_result.score:.2%}")
        if not validation_result.passed:
            print(f"[Iteration {iteration}] Issues: {', '.join(validation_result.issues)}")

        return state

    def _evaluate_quality_node(self, state: ChapterGenerationState) -> ChapterGenerationState:
        """Node: Evaluate if content meets quality standards."""
        iteration = state["iteration"]
        validation_score = state["validation_score"]

        # Record iteration in history
        iteration_record = {
            "iteration": iteration,
            "word_count": state["word_count"],
            "validation_score": validation_score,
            "passed": validation_score >= self.min_acceptable_score
        }

        # Initialize iteration_history if needed
        if "iteration_history" not in state:
            state["iteration_history"] = []
        state["iteration_history"].append(iteration_record)

        # Determine if refinement is needed
        if validation_score >= self.min_acceptable_score:
            print(f"[Iteration {iteration}] ✓ Content passed validation ({validation_score:.2%})")
            state["should_refine"] = False
        elif iteration >= state["max_iterations"]:
            print(f"[Iteration {iteration}] ⚠ Max iterations reached. Accepting content with score {validation_score:.2%}")
            state["should_refine"] = False
        else:
            print(f"[Iteration {iteration}] → Refinement needed (score: {validation_score:.2%})")
            state["should_refine"] = True
            state["refinement_feedback"] = self._generate_refinement_feedback(state)
            state["iteration"] += 1

        return state

    def _should_continue_generating(self, state: ChapterGenerationState) -> str:
        """Conditional edge: Decide whether to refine or finish."""
        return "refine" if state["should_refine"] else "finish"

    def _build_system_prompt(self, state: ChapterGenerationState) -> str:
        """Build system prompt for the LLM."""
        project = state["project_context"]
        genre = project.get("genre", "LitRPG")

        return f"""You are an expert {genre} story writer specializing in chapter content generation.

Your task is to write engaging, immersive chapter content that:
- Follows the {genre} genre conventions
- Maintains narrative consistency with the story
- Includes vivid descriptions, compelling dialogue, and dynamic action
- Meets the specified word count target EXACTLY

CRITICAL REQUIREMENT: You MUST write EXACTLY the target word count specified.
- Do NOT write significantly fewer words (that would be incomplete)
- Do NOT write significantly more words (that would be too long)
- Aim for the target word count with ±10% tolerance

Quality over quantity, but ALWAYS meet the word count requirement."""

    def _build_initial_prompt(self, state: ChapterGenerationState) -> str:
        """Build initial generation prompt."""
        project = state["project_context"]
        target_words = state["target_word_count"]
        min_words = int(target_words * 0.9)
        max_words = int(target_words * 1.1)

        # Build context sections
        context_parts = []

        # Project info
        context_parts.append(f"# Project: {project.get('title', 'Untitled')}")
        context_parts.append(f"Genre: {project.get('genre', 'LitRPG')}")
        if project.get("description"):
            context_parts.append(f"Story: {project['description']}")
        context_parts.append("")

        # Previous chapters
        if project.get("previous_chapters"):
            context_parts.append("# Story So Far (Previous Chapters):")
            for prev_ch in project["previous_chapters"][-3:]:  # Last 3 chapters
                context_parts.append(f"\n## {prev_ch.get('title', 'Untitled')}")
                if prev_ch.get("content"):
                    excerpt = prev_ch["content"][:200]
                    context_parts.append(f"Excerpt: {excerpt}...")
            context_parts.append("")

        # Characters
        if project.get("characters"):
            context_parts.append("# Main Characters:")
            for char in project["characters"][:5]:
                context_parts.append(f"- **{char.get('name')}** (Level {char.get('level', 1)} {char.get('class_name', 'Adventurer')})")
                if char.get("description"):
                    context_parts.append(f"  {char['description']}")
            context_parts.append("")

        # Quests
        if project.get("quests"):
            context_parts.append("# Active Quests:")
            for quest in project["quests"][:3]:
                if quest.get("status") in ["not_started", "in_progress"]:
                    context_parts.append(f"- **{quest.get('title')}**: {quest.get('description', '')}")
            context_parts.append("")

        context = "\n".join(context_parts)

        return f"""{context}

# CHAPTER TO WRITE

**Title:** {state['chapter_title']}

**Summary:** {state['chapter_summary']}

# WORD COUNT REQUIREMENT (CRITICAL)

**TARGET WORD COUNT: {target_words} words**
**ACCEPTABLE RANGE: {min_words} - {max_words} words**

You MUST write between {min_words} and {max_words} words. This is a HARD REQUIREMENT.

# WRITING INSTRUCTIONS

1. Write the FULL chapter content in narrative prose
2. Include dialogue, action scenes, descriptions, and character interactions
3. Maintain consistency with previous chapters and characters
4. Follow the chapter summary provided above
5. Write in a style appropriate for {project.get('genre', 'LitRPG')}
6. **MOST IMPORTANT**: Meet the word count target of {target_words} words (±10%)

Do NOT include the chapter title or number in your response - ONLY write the chapter content itself.

Write the chapter now:"""

    def _build_refinement_prompt(self, state: ChapterGenerationState) -> str:
        """Build refinement prompt with feedback."""
        project = state["project_context"]
        target_words = state["target_word_count"]
        current_words = state["word_count"]
        feedback = state["refinement_feedback"]

        shortage_or_excess = target_words - current_words
        if shortage_or_excess > 0:
            adjustment = f"ADD approximately {shortage_or_excess} MORE words"
        else:
            adjustment = f"REMOVE approximately {abs(shortage_or_excess)} words"

        return f"""# REFINEMENT REQUIRED

Your previous attempt did not meet the requirements:

{feedback}

**Previous word count:** {current_words} words
**Target word count:** {target_words} words
**Adjustment needed:** {adjustment}

# ORIGINAL CHAPTER BRIEF

**Title:** {state['chapter_title']}
**Summary:** {state['chapter_summary']}

# YOUR PREVIOUS CONTENT (FOR REFERENCE)

{state['current_content'][:500]}... [truncated]

# INSTRUCTIONS FOR REFINEMENT

1. Keep the same story events and character development
2. {adjustment} to meet the target word count of {target_words} words
3. If you need to add words: expand descriptions, add more dialogue, include more internal thoughts, or add transitional scenes
4. If you need to remove words: tighten prose, remove redundancies, condense descriptions
5. Maintain the quality and narrative flow

**YOU MUST WRITE EXACTLY {target_words} WORDS (±10% tolerance)**

Write the COMPLETE refined chapter content now:"""

    def _generate_refinement_feedback(self, state: ChapterGenerationState) -> str:
        """Generate feedback for refinement based on validation results."""
        validation = state["validation_result"]
        feedback_parts = []

        feedback_parts.append(f"Validation Score: {state['validation_score']:.2%}")
        feedback_parts.append(f"Required Score: {self.min_acceptable_score:.2%}")

        if validation["issues"]:
            feedback_parts.append("\nIssues Found:")
            for issue in validation["issues"]:
                feedback_parts.append(f"  ✗ {issue}")

        if validation["suggestions"]:
            feedback_parts.append("\nSuggestions:")
            for suggestion in validation["suggestions"]:
                feedback_parts.append(f"  → {suggestion}")

        return "\n".join(feedback_parts)

    def generate_chapter_content(
        self,
        chapter_title: str,
        chapter_summary: str,
        target_word_count: int,
        project_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate chapter content with iterative validation and refinement.

        Args:
            chapter_title: Title of the chapter
            chapter_summary: Summary/outline of what should happen
            target_word_count: Target word count for the chapter
            project_context: Dictionary with project, characters, quests, previous chapters

        Returns:
            Dictionary with generated content, word count, and validation results
        """
        # Initialize state
        initial_state: ChapterGenerationState = {
            "chapter_title": chapter_title,
            "chapter_summary": chapter_summary,
            "target_word_count": target_word_count,
            "project_context": project_context,
            "current_content": "",
            "iteration": 1,
            "max_iterations": self.max_iterations,
            "validation_result": None,
            "word_count": 0,
            "validation_score": 0.0,
            "iteration_history": [],
            "should_refine": True,
            "refinement_feedback": "",
            "error_message": None
        }

        # Run the graph
        print(f"\n🎯 Starting chapter generation: '{chapter_title}'")
        print(f"Target: {target_word_count} words (max {self.max_iterations} iterations)")

        final_state = self.graph.invoke(initial_state)

        # Prepare result
        return {
            "content": final_state["current_content"],
            "word_count": final_state["word_count"],
            "validation": final_state["validation_result"],
            "metadata": {
                "iterations": len(final_state.get("iteration_history", [])),
                "final_score": final_state["validation_score"],
                "target_achieved": final_state["validation_score"] >= self.min_acceptable_score,
                "iteration_history": final_state.get("iteration_history", []),
                "error_message": final_state.get("error_message")
            }
        }


def create_chapter_generator(
    llm_client: Optional[LLMClient] = None,
    model_config: Optional[AgentModelConfig] = None,
    max_iterations: int = 3,
    min_acceptable_score: float = 0.8
) -> ChapterGenerationGraph:
    """
    Factory function to create a configured chapter generation graph.

    Args:
        llm_client: Optional LLM client (if None, creates default with Anthropic)
        model_config: Optional model configuration
        max_iterations: Maximum generation iterations (default: 3)
        min_acceptable_score: Minimum validation score to accept (default: 0.8)

    Returns:
        Configured ChapterGenerationGraph instance
    """
    return ChapterGenerationGraph(
        llm_client=llm_client,
        model_config=model_config,
        max_iterations=max_iterations,
        min_acceptable_score=min_acceptable_score
    )
