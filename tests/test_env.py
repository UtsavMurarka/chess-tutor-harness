import os

from backend import load_env


def test_load_env_reads_values_and_skips_blanks_and_comments(tmp_path, monkeypatch):
    for name in ("CHESS_TEST_KEY", "CHESS_TEST_EMPTY", "CHESS_TEST_SET"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CHESS_TEST_SET", "from shell")
    env = tmp_path / ".env"
    env.write_text("# a comment\nCHESS_TEST_KEY = abc123\nCHESS_TEST_EMPTY=\nCHESS_TEST_SET=from file\n")
    load_env(env)
    assert os.environ["CHESS_TEST_KEY"] == "abc123"
    assert "CHESS_TEST_EMPTY" not in os.environ
    assert os.environ["CHESS_TEST_SET"] == "from shell"  # a real environment variable wins


def test_load_env_without_file_does_nothing(tmp_path):
    load_env(tmp_path / "missing.env")
