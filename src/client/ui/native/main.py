import os
import sys
import tkinter as tk


from src.client.args import get_config_overrides, parse_tkinter_arguments
from src.client.core.client import ClientCore
from src.client.state import ApplicationState
from src.common.config import ClientConfig, load_client_config
from src.common.logger import logger, setup_logging


class WhisperApp:
    def __init__(self, config: ClientConfig) -> None:
        self.root = tk.Tk()
        self.root.title("Whisper")
        self.root.state("zoomed")

        self._app_state = ApplicationState()

        self._client_core = ClientCore(client_config=config, app_state=self._app_state)

    def unauthenticated_view(self) -> None:
        pass

    def authenticated_view(self) -> None:
        pass


def main_entry() -> None:
    """
    Entry point for the Streamlit chat client application.

    Parses command-line arguments, loads configuration, sets up logging,
    and starts the Streamlit interface.
    """
    try:
        args = parse_tkinter_arguments()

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
            f"Streamlit Client starting with server target: {config.server_host}:{config.server_port}"
        )

        # Start the tkinter interface
        main(config)

    except KeyboardInterrupt:
        logger.info("Streamlit Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in Streamlit client: {e}", exc_info=True)
        sys.exit(1)


def main(config: ClientConfig) -> None:
    app = WhisperApp(config)
    app.root.mainloop()


if __name__ == "__main__":
    main_entry()
