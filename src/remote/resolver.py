"""Remote storage resolver.

Resolves DVC remote configuration by name or default, following DVC's layered
config precedence. Wraps dvc.data_cloud.DataCloud.get_remote().

Reference: dvc/data_cloud.py:L81-124
"""

import logging
from typing import Optional

from dvc.config import Config
from dvc.data_cloud import DataCloud
from dvc.exceptions import DvcException
from dvc.repo import Repo

from src.remote.config import RemoteConfig

logger = logging.getLogger(__name__)


class RemoteResolver:
    """Resolves and configures DVC remote storage backends.

    Wraps the DVC repository's DataCloud to resolve remote configurations
    from the layered config system and return structured RemoteConfig objects.

    Args:
        repo: An initialized DVC repository instance.
    """

    def __init__(self, repo: Repo) -> None:
        self._repo = repo
        self._cloud: DataCloud = repo.cloud

    def resolve(
        self,
        name: Optional[str] = None,
        command: str = "sync",
    ) -> RemoteConfig:
        """Resolve a remote storage configuration by name.

        Looks up the remote in DVC config. If no name is provided, uses the
        default remote configured via `dvc remote default` or `core.remote`.

        Args:
            name: Remote name. Uses default remote if None.
            command: Calling command name for error context.

        Returns:
            Populated RemoteConfig with all settings resolved.

        Raises:
            DvcException: If no remote is configured or the named remote
                is not found.
        """
        logger.info("Resolving remote storage (name=%s)", name or "default")
        remote = self._cloud.get_remote(name=name, command=command)

        config = RemoteConfig(
            name=remote.name,
            url=remote.path,
            worktree=getattr(remote, "worktree", False),
            version_aware=getattr(remote.fs, "version_aware", False),
        )
        config.validate()

        logger.info(
            "Resolved remote '%s' -> %s (%s)",
            config.name,
            config.url,
            config.protocol_display_name,
        )
        return config

    def list_remotes(self) -> list[RemoteConfig]:
        """List all configured remotes.

        Returns:
            List of RemoteConfig objects for each configured remote.
        """
        configs = []
        with self._repo.config.edit() as conf:
            remotes = conf.get("remote", {})
            for name, settings in remotes.items():
                url = settings.get("url", "")
                configs.append(
                    RemoteConfig(
                        name=name,
                        url=url,
                        worktree=settings.get("worktree", False),
                        version_aware=settings.get("version_aware", False),
                    )
                )
        return configs

    def get_default_remote_name(self) -> Optional[str]:
        """Get the name of the default remote.

        Returns:
            Default remote name, or None if not configured.
        """
        try:
            return self._repo.config.get("core", {}).get("remote")
        except (KeyError, AttributeError):
            return None
