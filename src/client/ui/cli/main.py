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


def handle_logout():
    """Handle user logout."""
    global client_core
    print("\n--- Logout ---")
    if client_core.logout():
        print("Logout request sent. Waiting for server response...")
        logger.info("Logout request sent.")
        auth_event.clear()
        auth_event.wait(timeout=10)  # Wait for logout response to be processed
        if not auth_event.is_set():
            print("No response from server for logout.")
            logger.warning("Timeout waiting for logout response from server.")
        # App state will be updated by callback
    else:
        print("Failed to send logout request.")
        logger.error("ClientCore failed to send logout request.")


def main_menu():
    """Display the main menu and handle user choices after login."""
    global client_core, app_state
    while True:
        print("\n--- Main Menu ---")
        print("1. Send Private Message")
        print("2. Create Group")
        print("3. Join Group")
        print("4. Send Group Message")
        print("5. List Conversations / View Recent Messages")
        print("6. List Known Users")
        print("7. List Your Groups")
        print("8. Logout")
        print("0. Exit")

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            pass
            # handle_send_private_message()
        elif choice == "2":
            pass
            # handle_create_group()
        elif choice == "3":
            pass
            # handle_join_group()
        elif choice == "4":
            pass
            # handle_send_group_message()
        elif choice == "5":
            pass
            # list_conversations()
        elif choice == "6":
            pass
            # list_known_users()
        elif choice == "7":
            pass
            # list_groups()
        elif choice == "8":
            handle_logout()
            return  # Go back to pre-login menu
        elif choice == "0":
            print("Exiting...")
            logger.info("User chose to exit from main menu.")
            if client_core.app_state.is_authenticated():
                handle_logout()
            break
        else:
            print("Invalid choice. Please try again.")
        time.sleep(0.1)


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
        while True:
            if pre_login_menu():
                if client_core.app_state.is_authenticated():
                    main_menu()
                    # After main_menu, check if still authenticated
                    if not client_core.app_state.is_authenticated():
                        # If not authenticated (i.e. user logged out), continue outer loop to pre_login_menu
                        continue
                    else:
                        # If still authenticated, user chose to exit
                        break
                else:
                    logger.warning(
                        "Authentication failed after pre_login_menu. Exiting."
                    )
                    print("Authentication failed. Exiting.")
            else:
                logger.warning("User chose to exit from pre_login_menu. Exiting.")
                break
    except KeyboardInterrupt:
        print("\nCtrl+C detected. Exiting...")
        logger.info("Ctrl+C detected, initiating shutdown.")
    except Exception as e:
        logger.exception(f"Unhandled exception in demo main loop: {e}")
    finally:
        logger.info("Demo client shutting down...")
        if client_core:
            if client_core.app_state.is_authenticated():
                client_core.logout()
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
