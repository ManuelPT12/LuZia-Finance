from pathlib import Path


def test_config_imports():
    from luzia_finance import config

    assert isinstance(config.BASE_DIR, Path)
    assert isinstance(config.DATA_DIR, Path)
    assert isinstance(config.OUTPUTS_DIR, Path)
    assert isinstance(config.LOGS_DIR, Path)


def test_config_paths_are_relative_to_project():
    from luzia_finance.config import BASE_DIR, DATA_DIR, LOGS_DIR, OUTPUTS_DIR

    assert DATA_DIR == BASE_DIR / "data"
    assert OUTPUTS_DIR == BASE_DIR / "outputs"
    assert LOGS_DIR == BASE_DIR / "logs"


def test_app_is_callable():
    from luzia_finance.main import app

    assert callable(app)


def test_modules_importable():
    pass
