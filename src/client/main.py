import os
import sys

from src.client.args import get_config_overrides, parse_main_arguments
from src.common.config import load_client_config
from src.common.env import DEFAULT_CLIENT_CONFIG_PATH
from src.common.logger import logger, setup_logging


def main():
    try:
        # Parse command-line arguments
        args = parse_main_arguments()

        # Create configs directory if it doesn't exist
        os.makedirs("configs", exist_ok=True)

        # Load configuration with any command-line overrides
        config_path = args.config_file or DEFAULT_CLIENT_CONFIG_PATH
        config_overrides = get_config_overrides(args)

        config = load_client_config(
            config_path, config_overrides
        )  # By now, config is a ClientConfig object, and should have fully merged with the config overrides

        # Set up logging
        setup_logging(
            console_level=config.log.level,
            file_level=config.log.level,
            file_path=config.log.file_path,
            enable_file=True,
        )

        logger.info(f"Client starting with config: {config}")

        ui_type = args.ui
        if ui_type == "cli":
            from src.client.ui.cli.main import main

            main(config)
        # TODO: add tui and web uis
        # elif ui_type == "tui":
        #     from src.client.ui.tui.main import run_tui_with_config

        #     await run_tui_with_config(config, args)
        # elif ui_type == "web":
        #     from src.client.ui.web.main import run_web_with_config

        #     await run_web_with_config(config, args)
        else:
            raise ValueError(f"Unknown UI type: {ui_type}")

    except KeyboardInterrupt:
        logger.info("Client shutdown by user (Ctrl+C)")
    except Exception as e:
        raise
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
