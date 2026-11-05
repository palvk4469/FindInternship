"""Two pull requests that each add a migration on the same parent leave Alembic with two heads,
and the server's `alembic upgrade head` then refuses to start. Catch that before it ships."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parents[1]


def test_migrations_form_one_chain() -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    heads = ScriptDirectory.from_config(config).get_heads()
    assert len(heads) == 1, f"several migration heads, chain them: {heads}"
