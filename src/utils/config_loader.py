"""YAML configuration loader.

Loads and merges workflow configuration from YAML files and CLI overrides.
"""

import logging
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "default.yaml"


def load_config(
    config_path: Optional[str] = None,
    overrides: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Load workflow configuration from a YAML file.

    Reads the default configuration and optionally merges with a
    user-provided config file and/or CLI overrides.

    Args:
        config_path: Path to a YAML config file. Uses default if None.
        overrides: Dictionary of values to override in the loaded config.

    Returns:
        Merged configuration dictionary.

    Example:
        >>> config = load_config(overrides={"transfer": {"operation": "push"}})
        >>> print(config["transfer"]["operation"])
        push
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH

    if not path.exists():
        logger.warning("Config file not found: %s. Using defaults.", path)
        config: dict[str, Any] = {}
    else:
        logger.debug("Loading config from %s", path)
        with open(path) as f:
            config = yaml.safe_load(f) or {}

    if overrides:
        config = _deep_merge(config, overrides)

    return config


def _deep_merge(base: dict, override: dict) -> dict:
    """Deep merge two dictionaries, with override taking precedence.

    Args:
        base: Base dictionary.
        override: Override dictionary (values take precedence).

    Returns:
        Merged dictionary.
    """
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result
