import pytest

from backend import engine, memory


@pytest.fixture(autouse=True, scope="session")
def quit_engines():
    """Stop any Stockfish processes at the end of the run, so pytest can exit."""
    yield
    engine.close()


@pytest.fixture(autouse=True)
def temp_memory(tmp_path, monkeypatch):
    """Every test gets an empty memory folder, so the real memory/ is never touched."""
    monkeypatch.setattr(memory, "DIR", tmp_path / "memory")
