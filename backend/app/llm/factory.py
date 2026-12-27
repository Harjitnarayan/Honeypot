from app.config import get_settings
from app.llm.base import LLMProvider
from app.llm.providers import AnthropicProvider, GeminiProvider, OllamaProvider, OpenAIProvider


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return GeminiProvider(api_key=settings.llm_api_key, model_name=settings.llm_model)
    if provider == "openai":
        return OpenAIProvider(api_key=settings.llm_api_key, model_name=settings.llm_model)
    if provider == "anthropic":
        return AnthropicProvider(api_key=settings.llm_api_key, model_name=settings.llm_model)
    if provider == "ollama":
        return OllamaProvider(base_url=settings.ollama_base_url, model_name=settings.llm_model)
    raise ValueError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'.")
