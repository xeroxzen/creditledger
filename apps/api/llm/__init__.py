from functools import lru_cache

from config import get_settings
from llm.base import LLMProvider
from llm.caimex import CaimexProvider
from llm.mock import MockProvider


@lru_cache
def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider.lower() == "caimex" and settings.caimex_api_key:
        return CaimexProvider(settings)
    return MockProvider()
