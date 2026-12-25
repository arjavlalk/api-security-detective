"""Phase 1 package smoke tests for asd-cli."""

from asd_cli import __version__


def test_cli_package_version() -> None:
    assert __version__ == "0.1.0"
