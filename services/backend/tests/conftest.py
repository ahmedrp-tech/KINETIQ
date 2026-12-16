import pytest
from app import auth

@pytest.fixture(autouse=True)
def isolated_local_account(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "auth", auth.LocalAuth(tmp_path / "operator.sqlite3"))
