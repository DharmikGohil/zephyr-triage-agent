from fastapi import Request
from fastapi.responses import JSONResponse

from domain.errors.base_error import DomainError

STATUS = {
    "TRIAGE_NOT_FOUND": 404,
    "INVALID_REVIEW": 409,
    "TOOL_REJECTED": 422,
    "TOOL_UNAVAILABLE": 503,
}


async def handle_domain_error(_: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, DomainError):
        raise error
    body = {"error": {"code": error.code, "message": error.message}}
    return JSONResponse(body, status_code=STATUS.get(error.code, 500))
