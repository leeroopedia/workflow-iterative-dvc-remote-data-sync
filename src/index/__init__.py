"""Data index and transfer target collection.

Collects and filters DVC-tracked outputs across revisions to build transfer
manifests for push/pull/fetch operations.
"""

from src.index.collector import TargetCollector

__all__ = ["TargetCollector"]
