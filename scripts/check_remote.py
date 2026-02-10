#!/usr/bin/env python3
"""Check DVC remote storage configuration.

Validates that a remote storage backend is properly configured and accessible.
Useful for verifying setup before running sync operations.

Usage:
    python scripts/check_remote.py                 # Check default remote
    python scripts/check_remote.py --remote s3prod # Check specific remote
    python scripts/check_remote.py --list          # List all configured remotes
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.remote.resolver import RemoteResolver
from src.utils.logging_setup import setup_logging

from dvc.repo import Repo

logger = logging.getLogger(__name__)


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo", default=".", help="Path to the DVC repository"
    )
    parser.add_argument(
        "--remote", "-r", default=None, help="Remote name to check"
    )
    parser.add_argument(
        "--list", "-l", action="store_true", dest="list_all",
        help="List all configured remotes",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable debug logging"
    )
    args = parser.parse_args()

    setup_logging(level="DEBUG" if args.verbose else "INFO")

    try:
        repo = Repo(args.repo)
        resolver = RemoteResolver(repo)

        if args.list_all:
            remotes = resolver.list_remotes()
            if not remotes:
                print("No remotes configured.")
                print("Configure a remote with: dvc remote add <name> <url>")
                return 1

            default_name = resolver.get_default_remote_name()
            print(f"Configured remotes ({len(remotes)}):")
            for rc in remotes:
                marker = " (default)" if rc.name == default_name else ""
                print(f"  {rc.name}{marker}: {rc.url} [{rc.protocol_display_name}]")
                if rc.version_aware:
                    print(f"    version_aware: true")
                if rc.worktree:
                    print(f"    worktree: true")
            return 0

        config = resolver.resolve(name=args.remote, command="check")
        print(f"Remote: {config.name}")
        print(f"URL: {config.url}")
        print(f"Protocol: {config.protocol_display_name}")
        print(f"Version aware: {config.version_aware}")
        print(f"Worktree: {config.worktree}")
        print("\nRemote configuration is valid.")
        return 0

    except Exception as exc:
        logger.error("Remote check failed: %s", exc)
        if args.verbose:
            logger.exception("Full traceback:")
        return 1
    finally:
        if "repo" in locals():
            repo.close()


if __name__ == "__main__":
    sys.exit(main())
