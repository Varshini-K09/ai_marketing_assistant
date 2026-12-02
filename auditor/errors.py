# auditor/errors.py
from rest_framework import status
from rest_framework.response import Response

# machine-readable code -> HTTP status
STATUS_FOR_CODE = {
    "invalid_request": status.HTTP_400_BAD_REQUEST,
    "invalid_url": status.HTTP_400_BAD_REQUEST,
    "blocked_address": status.HTTP_400_BAD_REQUEST,
    "unresolvable_host": status.HTTP_422_UNPROCESSABLE_ENTITY,
    "blocked_by_robots": status.HTTP_422_UNPROCESSABLE_ENTITY,
    "no_html_pages": status.HTTP_422_UNPROCESSABLE_ENTITY,
    "audit_failed": status.HTTP_500_INTERNAL_SERVER_ERROR,
}


def error_response(code: str, detail: str, fields: dict | None = None) -> Response:
    body = {"error": {"code": code, "detail": detail}}
    if fields:
        body["error"]["fields"] = fields
    return Response(body, status=STATUS_FOR_CODE.get(code, status.HTTP_400_BAD_REQUEST))