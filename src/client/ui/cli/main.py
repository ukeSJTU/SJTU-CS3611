import os
import sys
import threading
import time

from src.client.args import get_config_overrides, parse_cli_arguments
from src.client.core.client import ClientCore
from src.client.state import ApplicationState, NotificationType
from src.common.config import ClientConfig, load_client_config
from src.common.logger import logger, setup_logging

# Global client core, app state, and config
client_core: ClientCore
app_state: ApplicationState
client_config: ClientConfig

# Event to signal when login/registration is complete, to break out of input loop
auth_event = threading.Event()


def connect_to_server():
    """Attempt to connect to the server."""
    global client_core, client_config
    print(
        f"Attempting to connect to {client_config.server_host}:{client_config.server_port}..."
    )
    if not client_core.connect(client_config.server_host, client_config.server_port):
        logger.error(
            f"Failed to connect to server at {client_config.server_host}:{client_config.server_port}."
        )
        print("Failed to connect. Please check server and configuration.")
        return False
    logger.info(
        f"Connection attempt to {client_config.server_host}:{client_config.server_port} initiated."
    )
    return True


def on_auth_state_changed_ui(notification_type: NotificationType, data: dict):
    """Callback for authentication state changes."""
    if notification_type == NotificationType.AUTH_STATE_CHANGED:
        is_authed = data.get("authenticated", False)
        username = data.get("username")
        if is_authed:
            print(f"\n[AUTH] Successfully logged in as {username}.")
            logger.info(f"User {username} logged in.")
            auth_event.set()  # Signal that auth is complete
        else:
            # This could be a logout or a failed login if not handled by REGISTRATION_RESULT
            print("\n[AUTH] Logged out or authentication failed.")
            logger.info("User logged out or auth failed.")
            auth_event.set()  # Also signal if auth fails to break loops

    elif notification_type == NotificationType.REGISTRATION_RESULT:
        success = data.get("success", False)
        message = data.get("message", "No message.")
        if success:
            print(f"\n[AUTH] Registration successful: {message}")
            logger.info(f"Registration successful: {message}")
        else:
            print(f"\n[AUTH] Registration failed: {message}")
            logger.warning(f"Registration failed: {message}")
        auth_event.set()  # Signal that auth attempt (reg) is complete


def handle_registration():
    """Handle user registration."""
    global client_core
    print("\n--- Register ---")
    username = input("Enter desired username: ").strip()
    password = input("Enter desired password: ").strip()
    if username and password:
        auth_event.clear()
        if client_core.register(username, password):
            print("Registration request sent. Waiting for server response...")
            logger.info(f"Registration request sent for username: {username}")
            auth_event.wait(timeout=10)  # Wait for server response
            if not auth_event.is_set():
                print("No response from server for registration.")
                logger.warning("Timeout waiting for registration response from server.")
        else:
            print("Failed to send registration request.")
            logger.error("ClientCore failed to send registration request.")
    else:
        print("Username and password cannot be empty.")


def handle_login():
    """Handle user login."""
    global client_core
    print("\n--- Login ---")
    username = input("Enter username: ").strip()
    password = input("Enter password: ").strip()
    if username and password:
        auth_event.clear()
        if client_core.login(username, password):
            print("Login request sent. Waiting for server response...")
            logger.info(f"Login request sent for username: {username}")
            auth_event.wait(timeout=10)  # Wait for server response
            if not auth_event.is_set():
                print("No response from server for login.")
                logger.warning("Timeout waiting for login response from server.")
        else:
            print("Failed to send login request.")
            logger.error("ClientCore failed to send login request.")
    else:
        print("Username and password cannot be empty.")


def pre_login_menu():
    """Display menu for registration or login."""
    global client_core
    while not client_core.app_state.is_authenticated():
        print("\n--- Welcome ---")
        print("1. Register")
        print("2. Login")
        print("0. Exit")
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            pass
            handle_registration()
        elif choice == "2":
            pass
            handle_login()
        elif choice == "0":
            print("Exiting...")
            logger.info("User chose to exit from pre-login menu.")
            return False
        else:
            print("Invalid choice.")

        if client_core.app_state.is_authenticated():
            return True
        time.sleep(0.1)
    return True


def main(config: ClientConfig):
    global client_config, app_state, client_core
    client_config = config
    app_state = ApplicationState()
    client_core = ClientCore(client_config=config, app_state=app_state)

    # Register ApplicationState listeners
    app_state.add_notification_listener(on_auth_state_changed_ui)

    if not connect_to_server():
        logger.critical("Could not connect to server. Exiting demo.")
        sys.exit(1)

    try:
        if pre_login_menu():
            if client_core.app_state.is_authenticated():
                logger.error(
                    "Authentication successful. Following steps not implemented. Exiting."
                )
                # main_menu() # TODO: add main_menu after implementing auth_services - main_menu
            else:
                logger.warning("Authentication failed after pre_login_menu. Exiting.")
                print("Authentication failed. Exiting.")
    except KeyboardInterrupt:
        print("\nCtrl+C detected. Exiting...")
        logger.info("Ctrl+C detected, initiating shutdown.")
    except Exception as e:
        logger.exception(f"Unhandled exception in demo main loop: {e}")
    finally:
        logger.info("Demo client shutting down...")
        if client_core:
            if client_core.app_state.is_authenticated():
                # client_core.logout()  # TODO: add logout after implementing auth_services - logout
                time.sleep(0.5)
            client_core.disconnect()
        logger.info("Demo client shutdown complete.")
        print("Goodbye!")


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

        logger.info(f"CLI Client starting with config: {config}")

        # Start the CLI interface
        main(config)

    except KeyboardInterrupt:
        logger.info("CLI Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in CLI client: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main_entry()
