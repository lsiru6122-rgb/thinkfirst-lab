"""Initialize the configured local SQLite schema and default classroom."""

from app.config import Settings
from app.services.store import Store


def main() -> None:
    settings = Settings.load()
    Store(settings.database).initialize(settings.class_id)
    print(f"SQLite schema ready: {settings.database}")


if __name__ == "__main__":
    main()
