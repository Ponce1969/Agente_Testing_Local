"""Domain exceptions - Pure domain errors."""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for domain errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class KBError(DomainError):
    """Error interacting with the knowledge base."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class LLMError(DomainError):
    """Error communicating with the LLM backend."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class ParseError(DomainError):
    """Error parsing HTML content from NotebookLM."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class ValidationError(DomainError):
    """Error validating input data."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
