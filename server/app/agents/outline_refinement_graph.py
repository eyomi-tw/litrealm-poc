"""LangGraph-based outline refinement orchestrator with iterative improvement."""

from typing import Dict, List, Any, Optional, TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
import operator
import json

from app.agents.outline_verification import (
    OutlineVerificationOrchestrator,
    VerificationResult
)
from app.agents.llm_config import (
    LLMClient,
    AgentModelConfig,
    DEFAULT_AGENT_CONFIG,
    create_llm_client
)
from app.agents.json_parser import extract_and_parse_json, validate_outline_structure
from app.config import settings


class OutlineRefinementState(TypedDict):
    """State for the outline refinement graph."""
    # Input
    project_data: Dict[str, Any]
    user_prompt: str
    requested_chapters: int
    initial_outline: Optional[Dict[str, Any]]

    # Processing state
    current_outline: Dict[str, Any]
    iteration: int
    max_iterations: int

    # Verification results
    verification_results: Dict[str, Any]
    overall_score: float
    quality_tier: str

    # Iteration history
    iteration_history: Annotated[List[Dict[str, Any]], operator.add]

    # Control flow
    should_refine: bool
    refinement_prompt: str
    error_message: Optional[str]


class OutlineRefinementGraph:
    """LangGraph orchestrator for iterative outline refinement."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        model_config: Optional[AgentModelConfig] = None,
        max_iterations: int = 3,
        target_score: float = 0.75,
        enable_ai_agents: bool = True
    ):
        """
        Initialize the refinement graph.

        Args:
            llm_client: Configured LLM client (if None, creates default with Anthropic)
            model_config: Model configuration for different tasks (if None, uses DEFAULT_AGENT_CONFIG)
            max_iterations: Maximum refinement iterations (prevents infinite loops)
            target_score: Minimum acceptable quality score (0.0 to 1.0)
            enable_ai_agents: Whether to use AI-powered verification agents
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
        self.target_score = target_score
        self.enable_ai_agents = enable_ai_agents

        # Create verification orchestrator with same LLM client
        self.orchestrator = OutlineVerificationOrchestrator(
            llm_client=llm_client,
            model_config=self.model_config
        )

        # Build the graph
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(OutlineRefinementState)

        # Add nodes
        workflow.add_node("verify_outline", self._verify_outline_node)
        workflow.add_node("evaluate_quality", self._evaluate_quality_node)
        workflow.add_node("refine_outline", self._refine_outline_node)

        # Set entry point
        workflow.set_entry_point("verify_outline")

        # Add edges
        workflow.add_edge("verify_outline", "evaluate_quality")

        # Conditional edge from evaluation
        workflow.add_conditional_edges(
            "evaluate_quality",
            self._should_continue_refining,
            {
                "refine": "refine_outline",
                "finish": END
            }
        )

        # After refinement, go back to verification
        workflow.add_edge("refine_outline", "verify_outline")

        return workflow.compile()

    def _verify_outline_node(self, state: OutlineRefinementState) -> OutlineRefinementState:
        """Node: Run all verification agents on the current outline."""
        print(f"[Iteration {state['iteration']}] Running verification agents...")

        verification_results = self.orchestrator.verify_outline(
            outline_data=state["current_outline"],
            project_data=state["project_data"],
            user_prompt=state["user_prompt"],
            requested_chapters=state["requested_chapters"],
            enable_ai_agents=self.enable_ai_agents
        )

        state["verification_results"] = verification_results
        state["overall_score"] = verification_results["overall"]["score"]
        state["quality_tier"] = verification_results["overall"]["details"]["quality_tier"]

        print(f"[Iteration {state['iteration']}] Verification complete. Score: {state['overall_score']:.2%}")

        return state

    def _evaluate_quality_node(self, state: OutlineRefinementState) -> OutlineRefinementState:
        """Node: Evaluate if the outline meets quality standards."""
        print(f"[Iteration {state['iteration']}] Evaluating quality...")

        overall_score = state["overall_score"]
        iteration = state["iteration"]
        max_iterations = state["max_iterations"]

        # Record iteration in history
        iteration_record = {
            "iteration": iteration,
            "score": overall_score,
            "quality_tier": state["quality_tier"],
            "passed_agents": state["verification_results"]["summary"]["passed_agents"],
            "total_agents": state["verification_results"]["summary"]["total_agents"]
        }

        # Initialize iteration_history if needed
        if "iteration_history" not in state:
            state["iteration_history"] = []
        state["iteration_history"].append(iteration_record)

        # Check if critical agents passed (Length Validator and Pacing Analyzer are mandatory)
        critical_agents = ["Length Validator", "Pacing Analyzer"]
        failed_critical_agents = []

        for result in state["verification_results"]["individual_results"]:
            if result["agent_name"] in critical_agents and not result["passed"]:
                failed_critical_agents.append(result["agent_name"])

        # Determine if refinement is needed
        if failed_critical_agents:
            # Critical agents failed - must refine regardless of overall score
            if iteration >= max_iterations:
                print(f"⚠ Max iterations reached ({max_iterations}). Critical agents still failing: {', '.join(failed_critical_agents)}")
                state["should_refine"] = False
            else:
                print(f"✗ Critical agents failed: {', '.join(failed_critical_agents)}. Refining... (Score: {overall_score:.2%})")
                state["should_refine"] = True
                state["refinement_prompt"] = self._generate_refinement_prompt(state)
        elif overall_score >= self.target_score:
            print(f"✓ Quality target achieved: {overall_score:.2%} >= {self.target_score:.2%}")
            state["should_refine"] = False
        elif iteration >= max_iterations:
            print(f"⚠ Max iterations reached ({max_iterations}). Stopping with score: {overall_score:.2%}")
            state["should_refine"] = False
        else:
            print(f"→ Quality below target ({overall_score:.2%} < {self.target_score:.2%}). Refining...")
            state["should_refine"] = True
            state["refinement_prompt"] = self._generate_refinement_prompt(state)

        return state

    def _should_continue_refining(self, state: OutlineRefinementState) -> str:
        """Conditional edge: Decide whether to refine or finish."""
        return "refine" if state["should_refine"] else "finish"

    def _generate_refinement_prompt(self, state: OutlineRefinementState) -> str:
        """Generate a detailed prompt for outline refinement based on verification results."""
        verification = state["verification_results"]

        # Collect failed agents and their issues
        failed_agents = [
            result for result in verification["individual_results"]
            if not result["passed"]
        ]

        refinement_sections = []

        refinement_sections.append(f"""QUALITY ANALYSIS:
Current Score: {state['overall_score']:.2%}
Target Score: {self.target_score:.2%}
Quality Tier: {state['quality_tier']}
Iteration: {state['iteration']}/{state['max_iterations']}""")

        # Add specific issues from failed agents
        if failed_agents:
            refinement_sections.append("\nFAILED VERIFICATION CHECKS:")
            for agent in failed_agents:
                refinement_sections.append(f"\n{agent['agent_name']} (Score: {agent['score']:.2%}):")
                for issue in agent['issues'][:3]:  # Top 3 issues per agent
                    refinement_sections.append(f"  ✗ {issue}")
                for suggestion in agent['suggestions'][:2]:  # Top 2 suggestions per agent
                    refinement_sections.append(f"  → {suggestion}")

        # Add overall suggestions
        if verification["overall"]["suggestions"]:
            refinement_sections.append("\nPRIORITY IMPROVEMENTS:")
            for suggestion in verification["overall"]["suggestions"][:5]:
                refinement_sections.append(f"  • {suggestion}")

        return "\n".join(refinement_sections)

    def _refine_outline_node(self, state: OutlineRefinementState) -> OutlineRefinementState:
        """Node: Use AI to refine the outline based on verification feedback."""
        print(f"[Iteration {state['iteration']}] Refining outline with AI feedback...")

        # Prepare refinement prompt
        current_outline_json = json.dumps(state["current_outline"], indent=2)

        refinement_prompt = f"""You are refining a book outline based on quality verification feedback.

ORIGINAL USER REQUEST:
{state['user_prompt']}

CURRENT OUTLINE:
{current_outline_json}

{state['refinement_prompt']}

INSTRUCTIONS:
1. Fix the issues identified above while preserving the core story
2. Maintain the exact JSON structure
3. CRITICAL: Ensure AT LEAST {state['requested_chapters']} chapters total (you may have {state['requested_chapters']} to {state['requested_chapters'] + 2} chapters, but NEVER fewer than {state['requested_chapters']})
4. Incorporate project elements: characters, quests, world states
5. Improve areas that scored poorly
6. If the current outline has fewer than {state['requested_chapters']} chapters, you MUST add more chapters to meet the minimum requirement

Respond with ONLY the refined outline in valid JSON format (no markdown, no explanations)."""

        try:
            # Get refinement model configuration
            refinement_model = self.model_config.get_model_config("refinement")

            # Generate refined outline using configured model
            result_text = self.llm_client.generate(
                model_config=refinement_model,
                prompt=refinement_prompt,
                system_prompt=f"You are a book outline refinement expert. Respond ONLY with valid JSON. CRITICAL: The refined outline MUST contain AT LEAST {state['requested_chapters']} chapters."
            )

            # Extract and parse JSON with robust error handling
            refined_outline = extract_and_parse_json(result_text, fallback_on_error=False)

            # Validate structure
            is_valid, errors = validate_outline_structure(refined_outline)
            if not is_valid:
                print(f"⚠ Refined outline has structural issues: {errors}")
                # Still use it, but note the issues

            print(f"✓ Outline refined successfully")
            state["current_outline"] = refined_outline
            state["iteration"] += 1
            state["error_message"] = None

        except Exception as e:
            print(f"✗ Refinement failed: {str(e)}")
            state["error_message"] = f"Refinement failed: {str(e)}"
            state["should_refine"] = False  # Stop trying if refinement fails

        return state

    def generate_and_refine_outline(
        self,
        project_data: Dict[str, Any],
        user_prompt: str,
        requested_chapters: int = 10,
        initial_outline: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate and iteratively refine an outline.

        Args:
            project_data: Project context (characters, quests, world states, genre, description)
            user_prompt: User's request for the outline
            requested_chapters: Number of chapters requested
            initial_outline: Optional pre-generated outline to refine

        Returns:
            Dictionary with final outline and refinement metadata
        """
        # Generate initial outline if not provided
        if initial_outline is None:
            print("Generating initial outline...")
            initial_outline = self._generate_initial_outline(
                project_data, user_prompt, requested_chapters
            )

        # Initialize state
        initial_state: OutlineRefinementState = {
            "project_data": project_data,
            "user_prompt": user_prompt,
            "requested_chapters": requested_chapters,
            "initial_outline": initial_outline,
            "current_outline": initial_outline,
            "iteration": 1,
            "max_iterations": self.max_iterations,
            "verification_results": {},
            "overall_score": 0.0,
            "quality_tier": "Unknown",
            "iteration_history": [],
            "should_refine": True,
            "refinement_prompt": "",
            "error_message": None
        }

        # Run the graph
        print(f"\nStarting outline refinement process (max {self.max_iterations} iterations, target score: {self.target_score:.2%})...")
        final_state = self.graph.invoke(initial_state)

        # Prepare result
        return {
            "outline": final_state["current_outline"],
            "verification": final_state["verification_results"],
            "metadata": {
                "iterations": final_state["iteration"],
                "final_score": final_state["overall_score"],
                "quality_tier": final_state["quality_tier"],
                "target_achieved": final_state["overall_score"] >= self.target_score,
                "iteration_history": final_state.get("iteration_history", []),
                "error_message": final_state.get("error_message")
            }
        }

    def _generate_initial_outline(
        self,
        project_data: Dict[str, Any],
        user_prompt: str,
        requested_chapters: int
    ) -> Dict[str, Any]:
        """Generate initial outline using AI (same logic as before)."""
        # Build context string
        context = self._build_context_string(project_data)

        ai_prompt = f"""{context}

User Request: {user_prompt}

Based on the characters, quests, and world states above, generate a detailed book outline in JSON format.

CRITICAL: Use this EXACT structure with proper JSON syntax (no trailing commas):
{{
  "title": "Outline title",
  "description": "Brief description of the story arc",
  "structure": [
    {{
      "type": "act",
      "title": "Act/Part title",
      "description": "Act description",
      "chapters": [
        {{
          "number": 1,
          "title": "Chapter title",
          "summary": "What happens in this chapter",
          "scenes": [],
          "related_quests": [],
          "character_development": "How characters grow or change"
        }}
      ]
    }}
  ],
  "notes": "Overall notes about the story structure, themes, and pacing"
}}

Note: Keep scenes array simple with just strings like ["Scene 1 description", "Scene 2 description"]

IMPORTANT INSTRUCTIONS:
1. The outline MUST contain AT LEAST {requested_chapters} chapters total across all acts (this is a hard requirement)
2. You may include slightly more chapters ({requested_chapters} to {requested_chapters + 2}) if narratively necessary, but NOT fewer
3. Respond with ONLY valid JSON
4. Do not use markdown code blocks
5. Ensure all JSON strings are properly escaped
6. Incorporate the existing characters, weave in the quests, and use the world states"""

        # Get generation model configuration
        generation_model = self.model_config.get_model_config("generation")

        # Generate initial outline using configured model
        result_text = self.llm_client.generate(
            model_config=generation_model,
            prompt=ai_prompt,
            system_prompt=f"You are a book outline generator. You must respond ONLY with valid, parseable JSON. CRITICAL: Generate AT LEAST {requested_chapters} chapters in the outline structure."
        )

        # Parse JSON with robust error handling
        try:
            return extract_and_parse_json(result_text, fallback_on_error=False)
        except ValueError as e:
            # Log the error with more context
            print(f"Failed to parse initial outline: {str(e)}")
            print(f"Response length: {len(result_text)} characters")
            print(f"Response preview: {result_text[:500]}...")
            raise ValueError(f"Failed to generate valid initial outline: {str(e)}")

    def _build_context_string(self, project_data: Dict[str, Any]) -> str:
        """Build context string from project data."""
        context_parts = []

        # Project info
        if "title" in project_data:
            context_parts.append(f"Project: {project_data['title']}")
        if "genre" in project_data:
            context_parts.append(f"Genre: {project_data.get('genre', 'Not specified')}")
        if "description" in project_data:
            context_parts.append(f"Description: {project_data.get('description', 'None')}")

        # Characters
        characters = project_data.get("characters", [])
        if characters:
            context_parts.append("\nCHARACTERS:")
            for char in characters:
                context_parts.append(f"- {char.get('name')} (Level {char.get('level')} {char.get('class')}): {char.get('description')}")

        # Quests
        quests = project_data.get("quests", [])
        if quests:
            context_parts.append("\nQUESTS:")
            for quest in quests:
                context_parts.append(f"- {quest.get('title')}: {quest.get('description')}")

        # World states
        world_states = project_data.get("world_states", [])
        if world_states:
            context_parts.append("\nWORLD STATES:")
            for ws in world_states:
                context_parts.append(f"- {ws.get('name')}: {ws.get('description')}")

                if ws.get("locations"):
                    context_parts.append(f"  Locations ({len(ws['locations'])}):")
                    for loc in ws["locations"][:5]:  # Limit to 5
                        if isinstance(loc, dict):
                            context_parts.append(f"    • {loc.get('name', 'Unknown')}")

        return "\n".join(context_parts)

    def verify_existing_outline(
        self,
        outline_data: Dict[str, Any],
        project_data: Dict[str, Any],
        user_context: str = "",
        requested_chapters: int = 10
    ) -> Dict[str, Any]:
        """
        Verify an existing outline (manual or AI-generated) without refinement.

        Args:
            outline_data: The outline to verify
            project_data: Project context
            user_context: Optional context about the outline
            requested_chapters: Expected chapter count

        Returns:
            Verification results
        """
        print("Verifying existing outline...")

        verification_results = self.orchestrator.verify_outline(
            outline_data=outline_data,
            project_data=project_data,
            user_prompt=user_context,
            requested_chapters=requested_chapters,
            enable_ai_agents=self.enable_ai_agents
        )

        return {
            "verification": verification_results,
            "passed": verification_results["overall"]["passed"],
            "score": verification_results["overall"]["score"],
            "quality_tier": verification_results["overall"]["details"]["quality_tier"]
        }


def create_refinement_graph(
    llm_client: Optional[LLMClient] = None,
    model_config: Optional[AgentModelConfig] = None,
    max_iterations: int = 3,
    target_score: float = 0.75,
    enable_ai_agents: bool = True
) -> OutlineRefinementGraph:
    """
    Factory function to create a configured refinement graph.

    Args:
        llm_client: Optional LLM client (if None, creates default with Anthropic)
        model_config: Optional model configuration (if None, uses DEFAULT_AGENT_CONFIG)
        max_iterations: Maximum refinement iterations (default: 3, prevents infinite loops)
        target_score: Minimum acceptable quality score 0.0-1.0 (default: 0.75)
        enable_ai_agents: Use AI-powered verification agents (default: True)

    Returns:
        Configured OutlineRefinementGraph instance
    """
    return OutlineRefinementGraph(
        llm_client=llm_client,
        model_config=model_config,
        max_iterations=max_iterations,
        target_score=target_score,
        enable_ai_agents=enable_ai_agents
    )
