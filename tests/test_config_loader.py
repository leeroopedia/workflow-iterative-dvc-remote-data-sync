"""Tests for configuration loading utilities."""

import tempfile
from pathlib import Path

import yaml

from src.utils.config_loader import load_config, _deep_merge


class TestDeepMerge:
    """Tests for _deep_merge helper."""

    def test_flat_merge(self):
        result = _deep_merge({"a": 1}, {"b": 2})
        assert result == {"a": 1, "b": 2}

    def test_override(self):
        result = _deep_merge({"a": 1}, {"a": 2})
        assert result == {"a": 2}

    def test_nested_merge(self):
        base = {"outer": {"a": 1, "b": 2}}
        override = {"outer": {"b": 3, "c": 4}}
        result = _deep_merge(base, override)
        assert result == {"outer": {"a": 1, "b": 3, "c": 4}}


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_default(self):
        config = load_config()
        assert "remote" in config
        assert "transfer" in config
        assert config["transfer"]["operation"] == "pull"

    def test_load_with_overrides(self):
        config = load_config(overrides={"transfer": {"operation": "push"}})
        assert config["transfer"]["operation"] == "push"

    def test_load_custom_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump({"custom": {"key": "value"}}, f)
            f.flush()
            config = load_config(config_path=f.name)
            assert config["custom"]["key"] == "value"

    def test_missing_file_returns_empty(self):
        config = load_config(config_path="/nonexistent/path.yaml")
        assert config == {}
