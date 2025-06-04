import os
import subprocess
import sys
import time

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from src.client.args import get_config_overrides, parse_streamlit_arguments
from src.client.ui.web.pages.dashboard import dashboard_page
from src.client.ui.web.pages.group_chat import group_chat_page
from src.client.ui.web.pages.login import login_page
from src.client.ui.web.pages.logout import logout_page
from src.client.ui.web.pages.private_chat import private_chat_page
from src.client.ui.web.pages.registration import registration_page
from src.client.ui.web.services.state_manager import (
    check_authentication_state,
    setup_client_core,
)
from src.client.ui.web.utils.session import (
    clear_operation_state,
    initialize_session_state,
)
from src.common.config import ClientConfig, load_client_config
from src.common.env import (
    AUTO_REFRESH_INTERVAL,
    AUTO_REFRESH_LIMIT,
    OPERATION_TIMEOUT_SECONDS,
)
from src.common.logger import logger, setup_logging


def run_streamlit_ui(
    config: ClientConfig, host: str = "localhost", port: int = 8501
) -> None:
    """
    Run the Streamlit UI.

    Args:
        config: Client configuration.
        host: Host for Streamlit UI.
        port: Port for Streamlit UI.
    """

    # Note: below is a workaround to pass config to streamlit UI.
    env = os.environ.copy()
    env["CHAT_CLIENT_CONFIG"] = config.model_dump_json()

    # Build streamlit command with host and port
    cmd = [
        "streamlit",
        "run",
        "src/client/ui/web/main.py",
        "--server.address",
        host,
        "--server.port",
        str(port),
    ]

    logger.info(
        f"Starting Streamlit UI at http://{host}:{port} with config: {config.model_dump_json()}"
    )
    process = subprocess.Popen(cmd, env=env)
    process.wait()


def main_entry() -> None:
    """
    Entry point for the Streamlit chat client application.

    Parses command-line arguments, loads configuration, sets up logging,
    and starts the Streamlit interface.
    """
    try:
        args = parse_streamlit_arguments()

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

        # Start the Streamlit interface
        run_streamlit_ui(config, args.host_ui, args.port_ui)

    except KeyboardInterrupt:
        logger.info("Streamlit Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in Streamlit client: {e}", exc_info=True)
        sys.exit(1)


def main() -> None:
    """Main Streamlit application."""
    st.set_page_config(
        page_title="Chat Client",
        page_icon="💬",
        layout="centered",
        initial_sidebar_state="auto",
    )

    # Initialize session state
    initialize_session_state()

    # Setup client core and state notifications
    setup_client_core()

    st_autorefresh(
        interval=AUTO_REFRESH_INTERVAL,
        limit=AUTO_REFRESH_LIMIT,
        debounce=True,
        key="whisper-client-ui",
    )

    # Clear any pending operations on each run to prevent stale state
    # Only clear operations that might have completed but weren't cleaned up
    if st.session_state.operation_pending and st.session_state.operation_start_time:
        if (
            time.time() - st.session_state.operation_start_time
            > OPERATION_TIMEOUT_SECONDS
        ):
            clear_operation_state()

    # Check for authentication state changes ONLY after initial setup is complete
    # This prevents st.rerun() from being called during page configuration
    if st.session_state.has_initialized:
        check_authentication_state()

    # Main application logic
    if not st.session_state.authenticated:
        if st.session_state.registration_mode:
            pg = st.navigation(
                {
                    "Account": [
                        st.Page(
                            registration_page,
                            title="Register",
                            icon=":material/app_registration:",
                        ),
                        # st.Page(
                        #     login_page,
                        #     title="Login",
                        #     icon=":material/login:",
                        # ),
                    ],
                    "Dashboard": [
                        st.Page(
                            dashboard_page,
                            title="Dashboard",
                            icon=":material/dashboard:",
                        )
                    ],
                }
            )
        else:
            pg = st.navigation(
                {
                    "Account": [
                        # st.Page(
                        #     registration_page,
                        #     title="Register",
                        #     icon=":material/app_registration:",
                        # ),
                        st.Page(
                            login_page,
                            title="Login",
                            icon=":material/login:",
                        ),
                    ],
                    "Dashboard": [
                        st.Page(
                            dashboard_page,
                            title="Dashboard",
                            icon=":material/dashboard:",
                        )
                    ],
                }
            )
    else:
        pg = st.navigation(
            {
                "Chatting": [
                    st.Page(
                        private_chat_page, title="Private Chat", icon=":material/chat:"
                    ),
                    st.Page(
                        group_chat_page, title="Group Chat", icon=":material/group:"
                    ),
                ],
                "Account": [
                    st.Page(logout_page, title="Logout", icon=":material/logout:"),
                ],
                "Dashboard": [
                    st.Page(
                        dashboard_page, title="Dashboard", icon=":material/dashboard:"
                    )
                ],
            }
        )

    pg.run()


if __name__ == "__main__":
    main()
