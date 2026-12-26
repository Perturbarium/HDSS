from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parents[1] / ".." / "examples" / "web-chat"
FIXTURE = FIXTURE.resolve()


@pytest.fixture
def fixture_path() -> Path:
    assert FIXTURE.is_dir(), f"Missing fixture: {FIXTURE}"
    return FIXTURE
