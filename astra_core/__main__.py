import argparse
import asyncio
import json

import uvicorn

from .api import create_app
from .home.client import HomeAssistant
from .home.lighting import Lighting
from .operations import ConfigurationError, check_storage, diagnostics, load_configuration


def main():
    parser = argparse.ArgumentParser(description="ASTRA Core")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-config", action="store_true", help="Validate configuration and SQLite access.")
    mode.add_argument("--diagnostics", action="store_true", help="Check the service and optional integrations locally.")
    mode.add_argument("--check-ready", action="store_true", help="Check the service without contacting integrations.")
    args = parser.parse_args()

    try:
        settings = load_configuration()
    except ConfigurationError as error:
        parser.exit(2, f"ASTRA Core: {error}\n")
    if args.check_config:
        if not check_storage(settings.ai.db):
            parser.exit(2, "ASTRA Core: SQLite is unavailable. Check ASTRA_MEMORY_DB and directory permissions.\n")
        print("ASTRA Core configuration is valid and SQLite is writable.")
        return
    if args.diagnostics or args.check_ready:
        report = asyncio.run(diagnostics(settings, include_integrations=args.diagnostics))
        print(json.dumps(report, indent=2))
        raise SystemExit(int(report["readiness"] != "ok" or report["storage"] != "writable"))

    lighting = Lighting(settings.home, HomeAssistant(settings.home))
    uvicorn.run(create_app(settings.core, router=settings.router, lighting=lighting),
                host=settings.core.host, port=settings.core.port, log_level="info",
                access_log=False, limit_concurrency=16, timeout_keep_alive=5, timeout_graceful_shutdown=30)


if __name__ == "__main__":
    main()
