"""Shared pytest configuration."""

from __future__ import annotations

import os

import pytest
from hypothesis import settings

settings.register_profile("ci", max_examples=100, deadline=None)
settings.register_profile("deep", max_examples=1000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("IL_RUN_HARDWARE") == "1":
        return
    skip = pytest.mark.skip(reason="hardware test: set IL_RUN_HARDWARE=1 and IL_ESP32_HOST")
    for item in items:
        if "hardware" in item.keywords:
            item.add_marker(skip)
