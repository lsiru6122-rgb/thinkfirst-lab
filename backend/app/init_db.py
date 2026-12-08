"""Initialize the configured local SQLite database without adding records."""

from app.config import Settings
from app.services.store import Store


def main() -> None:
    database = Settings.load().database
    Store(database).initialize()
    print(f"SQLite schema ready: {database}")


if __name__ == "__main__":
    main()
