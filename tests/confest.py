# tests/conftest.py
import pytest

import settings_audit as cfg
from crawler import fetcher
from crawler.url_validator import InvalidURLError


@pytest.fixture(autouse=True)
def offline_and_fast(monkeypatch):
    """Applies to every test: no real DNS, and no politeness delay slowing tests down."""
    def fake_validate(url):
        if "169.254" in url or "localhost" in url:
            raise InvalidURLError("blocked_address", "blocked")
        return url
    monkeypatch.setattr(fetcher, "validate_public_url", fake_validate)
    monkeypatch.setattr(cfg, "REQUEST_DELAY", 0)