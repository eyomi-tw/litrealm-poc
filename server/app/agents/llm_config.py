"""Configuration for Language Models used in agents."""

from typing import Dict, Any, Optional, Literal
from dataclasses import dataclass
from enum import Enum


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"  # For Gemini models
    # Future: Add more providers
    # COHERE = "cohere"
    # LOCAL = "local"  # For local models via Ollama, LM Studio, etc.


@dataclass
class ModelConfig:
    """Configuration for a specific model."""
    provider: LLMProvider
    model_id: str
    max_tokens: int
    temperature: float = 0.7
    supports_json_mode: bool = False
    supports_system_prompt: bool = True
    cost_per_1k_input_tokens: float = 0.0
    cost_per_1k_output_tokens: float = 0.0


# Model configurations catalog
MODEL_CATALOG: Dict[str, ModelConfig] = {
    # ========================================================================
    # ANTHROPIC MODELS (Claude)
    # ========================================================================

    # Claude Sonnet 4.5 (Latest - January 2025) - Most capable
    "claude-sonnet-4-5-20250514": ModelConfig(
        provider=LLMProvider.ANTHROPIC,
        model_id="claude-sonnet-4-5-20250514",
        max_tokens=8000,  # Safe limit (supports up to 8192)
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.003,  # Same pricing as 3.5 Sonnet
        cost_per_1k_output_tokens=0.015
    ),

    # Claude 3.5 Sonnet (October 2024)
    "claude-3-5-sonnet-20241022": ModelConfig(
        provider=LLMProvider.ANTHROPIC,
        model_id="claude-3-5-sonnet-20241022",
        max_tokens=8000,  # Safe limit (supports up to 8192)
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.003,
        cost_per_1k_output_tokens=0.015
    ),

    # Claude 3.5 Haiku (Latest - November 2024) - Fastest, most affordable
    "claude-3-5-haiku-20241022": ModelConfig(
        provider=LLMProvider.ANTHROPIC,
        model_id="claude-3-5-haiku-20241022",
        max_tokens=8000,  # Supports up to 8192
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.0008,  # Much cheaper than 3.0 Haiku
        cost_per_1k_output_tokens=0.004
    ),

    # Claude 3 Opus (Most capable legacy model)
    "claude-3-opus-20240229": ModelConfig(
        provider=LLMProvider.ANTHROPIC,
        model_id="claude-3-opus-20240229",
        max_tokens=4000,  # Safe limit (supports up to 4096)
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.015,
        cost_per_1k_output_tokens=0.075
    ),

    # Claude 3 Haiku (Legacy - faster/cheaper alternative)
    "claude-3-haiku-20240307": ModelConfig(
        provider=LLMProvider.ANTHROPIC,
        model_id="claude-3-haiku-20240307",
        max_tokens=4000,  # Safe limit (supports up to 4096)
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.00025,
        cost_per_1k_output_tokens=0.00125
    ),

    # ========================================================================
    # OPENAI MODELS (GPT)
    # ========================================================================

    # GPT-4 Turbo (Latest)
    "gpt-4-turbo": ModelConfig(
        provider=LLMProvider.OPENAI,
        model_id="gpt-4-turbo-preview",
        max_tokens=4000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.01,
        cost_per_1k_output_tokens=0.03
    ),

    # GPT-4 (Standard)
    "gpt-4": ModelConfig(
        provider=LLMProvider.OPENAI,
        model_id="gpt-4",
        max_tokens=8000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.03,
        cost_per_1k_output_tokens=0.06
    ),

    # GPT-4o (Optimized multimodal model - May 2024)
    "gpt-4o": ModelConfig(
        provider=LLMProvider.OPENAI,
        model_id="gpt-4o",
        max_tokens=4000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.005,
        cost_per_1k_output_tokens=0.015
    ),

    # GPT-3.5 Turbo
    "gpt-3.5-turbo": ModelConfig(
        provider=LLMProvider.OPENAI,
        model_id="gpt-3.5-turbo",
        max_tokens=4000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.0005,
        cost_per_1k_output_tokens=0.0015
    ),

    # ========================================================================
    # GOOGLE MODELS (Gemini)
    # ========================================================================

    # Gemini 2.0 Flash (Latest - December 2024) - Experimental, fastest
    "gemini-2.0-flash-exp": ModelConfig(
        provider=LLMProvider.GOOGLE,
        model_id="gemini-2.0-flash-exp",
        max_tokens=8000,  # Supports up to 8192
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.0,  # Free during preview
        cost_per_1k_output_tokens=0.0
    ),

    # Gemini 1.5 Pro (Most capable)
    "gemini-1.5-pro": ModelConfig(
        provider=LLMProvider.GOOGLE,
        model_id="gemini-1.5-pro",
        max_tokens=8000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.00125,  # Up to 128k tokens
        cost_per_1k_output_tokens=0.005
    ),

    # Gemini 1.5 Flash (Fast and efficient)
    "gemini-1.5-flash": ModelConfig(
        provider=LLMProvider.GOOGLE,
        model_id="gemini-1.5-flash",
        max_tokens=8000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.000075,  # Very affordable
        cost_per_1k_output_tokens=0.0003
    ),

    # Gemini 1.5 Flash-8B (Most affordable)
    "gemini-1.5-flash-8b": ModelConfig(
        provider=LLMProvider.GOOGLE,
        model_id="gemini-1.5-flash-8b",
        max_tokens=8000,
        supports_json_mode=True,
        supports_system_prompt=True,
        cost_per_1k_input_tokens=0.0000375,  # Extremely cheap
        cost_per_1k_output_tokens=0.00015
    ),
}


@dataclass
class AgentModelConfig:
    """Configuration specifying which models to use for different agent tasks."""

    # Initial generation (faster, cheaper model)
    generation_model: str = "claude-3-5-haiku-20241022"

    # Refinement (more capable model for iterative improvement)
    refinement_model: str = "claude-3-5-sonnet-20241022"

    # Verification (AI-powered narrative analysis)
    verification_model: str = "claude-3-5-haiku-20241022"

    # Content generation (chapter/outline expansion)
    content_model: str = "claude-3-5-sonnet-20241022"

    def get_model_config(self, task: Literal["generation", "refinement", "verification", "content"]) -> ModelConfig:
        """Get the model configuration for a specific task."""
        model_mapping = {
            "generation": self.generation_model,
            "refinement": self.refinement_model,
            "verification": self.verification_model,
            "content": self.content_model
        }

        model_name = model_mapping[task]

        if model_name not in MODEL_CATALOG:
            raise ValueError(f"Model {model_name} not found in catalog. Available models: {list(MODEL_CATALOG.keys())}")

        return MODEL_CATALOG[model_name]


class LLMClient:
    """Universal LLM client that supports multiple providers."""

    def __init__(self, api_keys: Dict[str, str]):
        """
        Initialize the LLM client.

        Args:
            api_keys: Dictionary mapping provider names to API keys
                     e.g., {"anthropic": "sk-...", "openai": "sk-...", "google": "..."}
        """
        self.api_keys = api_keys
        self._clients = {}

    def _get_client(self, provider: LLMProvider):
        """Get or create a client for the specified provider."""
        if provider in self._clients:
            return self._clients[provider]

        if provider == LLMProvider.ANTHROPIC:
            if "anthropic" not in self.api_keys:
                raise ValueError("Anthropic API key not configured")
            from anthropic import Anthropic
            client = Anthropic(api_key=self.api_keys["anthropic"])
            self._clients[provider] = client
            return client

        elif provider == LLMProvider.OPENAI:
            if "openai" not in self.api_keys:
                raise ValueError("OpenAI API key not configured")
            from openai import OpenAI
            client = OpenAI(api_key=self.api_keys["openai"])
            self._clients[provider] = client
            return client

        elif provider == LLMProvider.GOOGLE:
            if "google" not in self.api_keys:
                raise ValueError("Google API key not configured")
            import google.generativeai as genai
            genai.configure(api_key=self.api_keys["google"])
            # Return the genai module itself as the "client"
            self._clients[provider] = genai
            return genai

        else:
            raise ValueError(f"Unsupported provider: {provider}")

    def generate(
        self,
        model_config: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        response_format: Optional[str] = None  # "json" for JSON mode
    ) -> str:
        """
        Generate text using the specified model.

        Args:
            model_config: Configuration for the model to use
            prompt: User prompt
            system_prompt: System prompt (if supported)
            max_tokens: Override max tokens
            temperature: Override temperature
            response_format: Response format (e.g., "json")

        Returns:
            Generated text
        """
        client = self._get_client(model_config.provider)

        max_tokens = max_tokens or model_config.max_tokens
        temperature = temperature if temperature is not None else model_config.temperature

        if model_config.provider == LLMProvider.ANTHROPIC:
            return self._generate_anthropic(
                client, model_config, prompt, system_prompt, max_tokens, temperature
            )

        elif model_config.provider == LLMProvider.OPENAI:
            return self._generate_openai(
                client, model_config, prompt, system_prompt, max_tokens, temperature, response_format
            )

        elif model_config.provider == LLMProvider.GOOGLE:
            return self._generate_google(
                client, model_config, prompt, system_prompt, max_tokens, temperature, response_format
            )

        else:
            raise ValueError(f"Unsupported provider: {model_config.provider}")

    def _generate_anthropic(
        self,
        client,
        model_config: ModelConfig,
        prompt: str,
        system_prompt: Optional[str],
        max_tokens: int,
        temperature: float
    ) -> str:
        """Generate using Anthropic API."""
        kwargs = {
            "model": model_config.model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]
        }

        if system_prompt and model_config.supports_system_prompt:
            kwargs["system"] = system_prompt

        response = client.messages.create(**kwargs)
        return response.content[0].text

    def _generate_openai(
        self,
        client,
        model_config: ModelConfig,
        prompt: str,
        system_prompt: Optional[str],
        max_tokens: int,
        temperature: float,
        response_format: Optional[str]
    ) -> str:
        """Generate using OpenAI API."""
        messages = []

        if system_prompt and model_config.supports_system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        kwargs = {
            "model": model_config.model_id,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }

        # Add JSON mode if supported and requested
        if response_format == "json" and model_config.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        response = client.chat.completions.create(**kwargs)
        return response.choices[0].message.content

    def _generate_google(
        self,
        genai,
        model_config: ModelConfig,
        prompt: str,
        system_prompt: Optional[str],
        max_tokens: int,
        temperature: float,
        response_format: Optional[str]
    ) -> str:
        """Generate using Google Gemini API."""
        generation_config = {
            "max_output_tokens": max_tokens,
            "temperature": temperature,
        }

        # Add JSON mode if requested
        if response_format == "json" and model_config.supports_json_mode:
            generation_config["response_mime_type"] = "application/json"

        # Create model
        model = genai.GenerativeModel(
            model_name=model_config.model_id,
            generation_config=generation_config,
            system_instruction=system_prompt if system_prompt else None
        )

        # Generate
        response = model.generate_content(prompt)
        return response.text


def create_llm_client(
    anthropic_key: Optional[str] = None,
    openai_key: Optional[str] = None,
    google_key: Optional[str] = None
) -> LLMClient:
    """
    Create an LLM client with the provided API keys.

    Args:
        anthropic_key: Anthropic API key
        openai_key: OpenAI API key
        google_key: Google API key (for Gemini)

    Returns:
        Configured LLMClient instance
    """
    api_keys = {}

    if anthropic_key:
        api_keys["anthropic"] = anthropic_key

    if openai_key:
        api_keys["openai"] = openai_key

    if google_key:
        api_keys["google"] = google_key

    if not api_keys:
        raise ValueError("At least one API key must be provided")

    return LLMClient(api_keys)


# ============================================================================
# PRESET CONFIGURATIONS
# ============================================================================

# Default: Best balance of quality and cost (using latest Claude Sonnet 4.5)
DEFAULT_AGENT_CONFIG = AgentModelConfig(
    generation_model="claude-3-5-haiku-20241022",  # Fast, affordable initial generation
    refinement_model="claude-sonnet-4-5-20250514",  # Latest, most capable refinement
    verification_model="claude-3-5-haiku-20241022",  # Fast verification
    content_model="claude-sonnet-4-5-20250514"  # Latest, highest quality content
)

# Fast: Optimized for speed and cost
FAST_AGENT_CONFIG = AgentModelConfig(
    generation_model="claude-3-5-haiku-20241022",
    refinement_model="claude-3-5-haiku-20241022",  # Use Haiku for speed
    verification_model="claude-3-5-haiku-20241022",
    content_model="claude-3-5-haiku-20241022"
)

# Premium: Maximum quality (Claude Sonnet 4.5 everywhere)
PREMIUM_AGENT_CONFIG = AgentModelConfig(
    generation_model="claude-sonnet-4-5-20250514",  # Use latest Sonnet everywhere
    refinement_model="claude-sonnet-4-5-20250514",
    verification_model="claude-sonnet-4-5-20250514",
    content_model="claude-sonnet-4-5-20250514"
)

# Claude 3.5: For using older Claude 3.5 Sonnet
CLAUDE_3_5_AGENT_CONFIG = AgentModelConfig(
    generation_model="claude-3-5-haiku-20241022",
    refinement_model="claude-3-5-sonnet-20241022",
    verification_model="claude-3-5-haiku-20241022",
    content_model="claude-3-5-sonnet-20241022"
)

# OpenAI: For OpenAI-based workflows
OPENAI_AGENT_CONFIG = AgentModelConfig(
    generation_model="gpt-3.5-turbo",
    refinement_model="gpt-4-turbo",
    verification_model="gpt-3.5-turbo",
    content_model="gpt-4-turbo"
)

# Gemini: For Google Gemini-based workflows
GEMINI_AGENT_CONFIG = AgentModelConfig(
    generation_model="gemini-1.5-flash",  # Fast and affordable
    refinement_model="gemini-1.5-pro",  # High quality
    verification_model="gemini-1.5-flash-8b",  # Very fast and cheap
    content_model="gemini-1.5-pro"  # High quality
)

# Gemini Experimental: Using latest 2.0 Flash (free during preview)
GEMINI_EXPERIMENTAL_CONFIG = AgentModelConfig(
    generation_model="gemini-2.0-flash-exp",
    refinement_model="gemini-2.0-flash-exp",
    verification_model="gemini-2.0-flash-exp",
    content_model="gemini-2.0-flash-exp"
)

# Budget: Most affordable option
BUDGET_AGENT_CONFIG = AgentModelConfig(
    generation_model="gemini-1.5-flash-8b",  # Extremely cheap
    refinement_model="gemini-1.5-flash",  # Still affordable
    verification_model="gemini-1.5-flash-8b",
    content_model="gemini-1.5-flash"
)
