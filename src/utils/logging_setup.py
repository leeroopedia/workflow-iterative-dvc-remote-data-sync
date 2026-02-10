"""Logging configuration for the workflow."""

import logging
import sys


def setup_logging(
    level: str = "INFO",
    fmt: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
) -> None:
    """Configure logging for the workflow.

    Args:
        level: Logging level string (DEBUG, INFO, WARNING, ERROR).
        fmt: Log message format string.
    """
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format=fmt,
        stream=sys.stderr,
    )
    # Reduce noise from third-party libraries
    logging.getLogger("fsspec").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("botocore").setLevel(logging.WARNING)
