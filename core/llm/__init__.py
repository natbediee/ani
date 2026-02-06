"""Services LLM (Gemini, Ollama, LangChain)."""

from core.llm.llm_service import appeler_llm, appeler_gemini, appeler_ollama
from core.llm.prompts import (
    get_dialogue_prompt,
    get_dialogue_suite_prompt,
    get_suivi_menu_prompt,
    get_presentation_recettes_prompt,
    get_suggestion_llm_prompt,
    get_generer_recettes_prompt
)

__all__ = [
    'appeler_llm',
    'appeler_gemini',
    'appeler_ollama',
    'get_dialogue_prompt',
    'get_dialogue_suite_prompt',
    'get_suivi_menu_prompt',
    'get_presentation_recettes_prompt',
    'get_suggestion_llm_prompt',
    'get_generer_recettes_prompt',
]
