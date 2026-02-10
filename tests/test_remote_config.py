"""Tests for remote storage configuration."""

import pytest

from src.remote.config import RemoteConfig


class TestRemoteConfig:
    """Tests for RemoteConfig dataclass."""

    def test_protocol_detection_s3(self):
        config = RemoteConfig(name="myremote", url="s3://my-bucket/data")
        assert config.protocol == "s3"

    def test_protocol_detection_gs(self):
        config = RemoteConfig(name="gcs", url="gs://my-bucket")
        assert config.protocol == "gs"

    def test_protocol_detection_azure(self):
        config = RemoteConfig(name="az", url="azure://container/path")
        assert config.protocol == "azure"

    def test_protocol_detection_ssh(self):
        config = RemoteConfig(name="ssh", url="ssh://user@host/path")
        assert config.protocol == "ssh"

    def test_protocol_detection_local(self):
        config = RemoteConfig(name="local", url="/tmp/dvc-storage")
        assert config.protocol == ""

    def test_protocol_display_name(self):
        config = RemoteConfig(name="r", url="s3://bucket")
        assert config.protocol_display_name == "Amazon S3"

    def test_worktree_enables_version_aware(self):
        config = RemoteConfig(name="r", url="s3://bucket", worktree=True)
        assert config.version_aware is True

    def test_validate_missing_url(self):
        config = RemoteConfig(name="bad", url="")
        with pytest.raises(ValueError, match="no URL configured"):
            config.validate()

    def test_validate_bad_jobs(self):
        config = RemoteConfig(name="bad", url="s3://bucket", jobs=0)
        with pytest.raises(ValueError, match="Must be >= 1"):
            config.validate()

    def test_validate_success(self):
        config = RemoteConfig(name="ok", url="s3://bucket", jobs=4)
        config.validate()  # Should not raise


class TestSyncStatus:
    """Tests for SyncStatus dataclass."""

    def test_import(self):
        from src.index.comparator import SyncStatus
        status = SyncStatus(ok=[1, 2], new=[3], deleted=[], missing=[])
        assert status.needs_push == 1
        assert status.needs_fetch == 0
        assert not status.is_synced

    def test_synced(self):
        from src.index.comparator import SyncStatus
        status = SyncStatus(ok=[1, 2, 3], new=[], deleted=[], missing=[])
        assert status.is_synced

    def test_summary(self):
        from src.index.comparator import SyncStatus
        status = SyncStatus(ok=[1], new=[2, 3], deleted=[4], missing=[])
        summary = status.summary()
        assert "2 to push" in summary
        assert "1 to fetch" in summary


class TestCheckoutResult:
    """Tests for CheckoutResult dataclass."""

    def test_total_changes(self):
        from src.transfer.checkout import CheckoutResult
        result = CheckoutResult(added=["a"], modified=["b", "c"], deleted=["d"])
        assert result.total_changes == 4

    def test_success(self):
        from src.transfer.checkout import CheckoutResult
        result = CheckoutResult(added=["a"])
        assert result.success is True

    def test_failure(self):
        from src.transfer.checkout import CheckoutResult
        result = CheckoutResult(failed=["a"])
        assert result.success is False


class TestTransferResult:
    """Tests for TransferResult dataclass."""

    def test_success(self):
        from src.transfer.executor import TransferResult
        result = TransferResult(transferred=5, failed=0, operation="push")
        assert result.success is True

    def test_failure(self):
        from src.transfer.executor import TransferResult
        result = TransferResult(transferred=3, failed=2, operation="fetch")
        assert result.success is False

    def test_summary(self):
        from src.transfer.executor import TransferResult
        result = TransferResult(transferred=10, failed=0, operation="push")
        assert "Push completed" in result.summary()
        assert "10 file(s)" in result.summary()
