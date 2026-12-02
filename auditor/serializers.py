# auditor/serializers.py
from rest_framework import serializers

import settings_audit as cfg


class AuditRequestSerializer(serializers.Serializer):
    url = serializers.CharField(max_length=2048)
    max_pages = serializers.IntegerField(
        required=False, min_value=1, max_value=cfg.MAX_PAGES_LIMIT, default=cfg.DEFAULT_MAX_PAGES
    )