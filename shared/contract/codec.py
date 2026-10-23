"""The only place JSON crosses the contract boundary."""

import json

from . import dto
from .errors import ContractError, ErrorCode


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def loads(text: str):
    try:
        return json.loads(text)
    except (TypeError, ValueError) as exc:
        raise ContractError(ErrorCode.BAD_REQUEST, f"invalid JSON: {exc}") from exc


def decode_state(raw) -> dict:
    """Validate a state DTO arriving from the backend."""
    problems = dto.validate_state(raw)
    if problems:
        raise ContractError(ErrorCode.BAD_REQUEST, "state does not match contract: " + "; ".join(problems[:4]))
    return raw


def decode_error(raw) -> ContractError:
    body = (raw or {}).get("error") or {}
    return ContractError(body.get("code") or ErrorCode.INTERNAL, body.get("message") or "unspecified error")
