import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine

from northwind_runlog.storage import open_engine


def migration_config(engine: Engine) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).with_name("migrations")))
    config.attributes["engine"] = engine
    return config


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply Northwind Runlog schema migrations.")
    parser.add_argument("direction", choices=("upgrade", "downgrade"))
    parser.add_argument("revision", nargs="?")
    args = parser.parse_args()
    engine = open_engine()
    try:
        config = migration_config(engine)
        if args.direction == "upgrade":
            command.upgrade(config, args.revision or "head")
        else:
            command.downgrade(config, args.revision or "base")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
