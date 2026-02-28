from __future__ import annotations

import asyncio
import logging

from .config import SettingsError, load_settings
from .service import MarketIngestionService


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


async def _run() -> None:
    settings = load_settings()
    service = MarketIngestionService(settings)
    await service.run()


def main() -> None:
    configure_logging()
    try:
        asyncio.run(_run())
    except SettingsError as exc:
        raise SystemExit(f"Configuration error: {exc}") from exc
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
