# auditor/views.py
import asyncio
import logging

from django.shortcuts import render
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from auditor.errors import error_response
from auditor.serializers import AuditRequestSerializer
from auditor.service import run_audit
from crawler.url_validator import InvalidURLError

log = logging.getLogger(__name__)


def dashboard(request):
    return render(request, "dashboard.html")


class AuditThrottle(AnonRateThrottle):
    rate = "10/hour"          # public demo: limits crawls and Gemini calls per visitor


class AuditView(APIView):
    authentication_classes: list = []     # public, stateless endpoint: no sessions, so no CSRF surprises
    permission_classes: list = []
    throttle_classes = [AuditThrottle]

    def post(self, request):
        ser = AuditRequestSerializer(data=request.data)
        if not ser.is_valid():
            return error_response("invalid_request", "The request body is not valid.", fields=ser.errors)
        try:
            result = asyncio.run(run_audit(ser.validated_data["url"], ser.validated_data["max_pages"]))
        except InvalidURLError as exc:
            return error_response(exc.code, exc.detail)
        except Exception:
            log.exception("audit crashed")
            return error_response("audit_failed", "The audit failed unexpectedly. Please try again.")
        return Response(result)
