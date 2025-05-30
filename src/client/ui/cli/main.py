import os
import sys

from src.client.args import get_config_overrides, parse_cli_arguments
from src.client.core.client import ClientCore
from src.client.state import ApplicationState
from src.common.config import ClientConfig, load_client_config
from src.common.logger import logger, setup_logging

# Global client core, app state, and config
client_core: ClientCore
app_state: ApplicationState
client_config: ClientConfig


def main(config: ClientConfig):
    global client_config, app_state, client_core
    client_config = config
    app_state = ApplicationState()
    client_core = ClientCore(client_config=config, app_state=app_state)


def main_entry() -> None:
    """
    Entry point for the CLI chat client application.

    Parses command-line arguments, loads configuration, sets up logging,
    and starts the CLI interface.
    """
    try:
        args = parse_cli_arguments()

        # Create configs directory if it doesn't exist
        os.makedirs("configs", exist_ok=True)

        # Load configuration with any command-line overrides
        config_path = args.config_file
        config_overrides = get_config_overrides(args)

        config = load_client_config(config_path, config_overrides)

        # Set up logging
        setup_logging(
            console_level=config.log.level,
            file_level=config.log.level,
            file_path=config.log.file_path,
            enable_file=True,
        )

        logger.info(
            f"CLI Client starting with server target: {config.server_host}:{config.server_port}"
        )

        # Start the CLI interface
        main(config)

    except KeyboardInterrupt:
        logger.info("CLI Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in CLI client: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main_entry()
