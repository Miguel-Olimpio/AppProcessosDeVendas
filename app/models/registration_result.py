"""Resultado da tentativa de cadastro de uma empresa em uma lista."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RegistrationResult:
    success: bool
    code: str
