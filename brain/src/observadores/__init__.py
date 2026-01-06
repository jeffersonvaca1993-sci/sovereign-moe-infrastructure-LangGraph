# src/observadores/__init__.py
"""
Módulo de observabilidad para desarrollo.
- Logger: logs de eventos generales
- ObservadorLLM: trazas de llamadas a LLMs (futuro: Langfuse)
"""

from .logger import Logger, get_logger
from .observador_llm import ObservadorLLM, get_observador_llm

__all__ = [
    "Logger",
    "get_logger",
    "ObservadorLLM",
    "get_observador_llm",
]
