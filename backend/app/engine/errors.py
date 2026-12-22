"""Typed errors for the standalone intelligence engine and skills."""

from __future__ import annotations


class EngineError(Exception):
    """Base error with a stable machine-readable code."""

    def __init__(self, code: str, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}


class DatasetError(EngineError):
    pass


class LocationError(EngineError):
    pass


class SkillInputError(EngineError):
    pass


class GuardrailError(EngineError):
    pass
