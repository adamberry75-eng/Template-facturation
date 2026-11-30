import pytest
from facturation.base import ouvrir


@pytest.fixture
def cx(tmp_path):
    return ouvrir(tmp_path / "test.db")
