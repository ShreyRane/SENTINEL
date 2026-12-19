import logging

from sentinel.cli import main
from sentinel.common.config import Settings


def test_missing_optional_postgres_driver_has_actionable_message(monkeypatch, capsys, caplog):
    def missing_driver(_settings):
        raise ModuleNotFoundError(
            "No module named psycopg2 for "
            "postgresql+psycopg2://user:password@localhost/db?token=secret"
        )

    monkeypatch.setattr("sentinel.cli.make_engine", missing_driver)
    with caplog.at_level(logging.ERROR, logger="sentinel"):
        result = main(["--database-url", "postgresql+psycopg2://user:password@localhost/db", "health"])

    captured = capsys.readouterr()
    assert result == 1
    assert "install the postgres extra" in captured.err
    assert "password" not in captured.err + caplog.text
    assert "secret" not in captured.err + caplog.text


def test_cli_disposes_engine_when_health_check_fails(monkeypatch, capsys):
    class FakeEngine:
        disposed = False

        def dispose(self):
            self.disposed = True

    engine = FakeEngine()
    monkeypatch.setattr("sentinel.cli.make_engine", lambda _settings: engine)
    monkeypatch.setattr(
        "sentinel.cli.check_database",
        lambda _engine: (_ for _ in ()).throw(RuntimeError("database unavailable")),
    )

    assert main(["health"]) == 1
    assert engine.disposed is True
    assert "database unavailable" in capsys.readouterr().err


def test_cli_generates_sample_fixture_under_project_data(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        Settings,
        "from_env",
        classmethod(
            lambda cls, *, database_url=None: Settings(
                database_url or "sqlite:///data/test.db", "INFO", tmp_path
            )
        ),
    )

    assert main(["sample-data", "--rows", "5", "--name", "cli-sample.csv"]) == 0
    output = tmp_path / "data" / "samples" / "cli-sample.csv"
    assert output.exists()
    assert "Generated 5 rows" in capsys.readouterr().out
