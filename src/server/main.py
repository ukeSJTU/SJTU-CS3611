import argparse
import asyncio
import signal
import sys
from typing import Optional

from src.common.config import load_server_config
from src.common.logger import DEFAULT_FILE_LOG_LEVEL, logger, setup_logging
from src.server.app import ChatServerApplication


async def main_async():
    parser = argparse.ArgumentParser(description="Chat Server Application")
    parser.add_argument(
        "--config_file",
        type=str,
        help="Path to server configuration file (TOML format)",
    )
    parser.add_argument(
        "--host",
        type=str,
        help="Host to bind",
    )
    parser.add_argument(
        "--port",
        type=int,
        help="Port to bind",
    )
    parser.add_argument(
        "--log_level",
        type=str,
        choices=["TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Console logging level.",
    )
    parser.add_argument(
        "--log_file",
        type=str,
        help="Log file path.",
    )
    # --help is added automatically

    args = parser.parse_args()

    # Load configuration from TOML file
    try:
        # Create a dict of overrides from command line arguments
        config_overrides = {}
        if args.host is not None:
            config_overrides["server_host"] = args.host
        if args.port is not None:
            config_overrides["server_port"] = args.port

        # Load the server configuration
        app_config = load_server_config(
            config_path=args.config_file,  # Will use default path if None
            config_overrides=config_overrides,
        )

        # Setup logging with values from the configuration
        log_level = args.log_level if args.log_level else app_config.log.level
        log_file = args.log_file if args.log_file else app_config.log.file_path

        # Setup logging
        setup_logging(
            console_level=log_level,
            file_level=DEFAULT_FILE_LOG_LEVEL,
            file_path=log_file,
        )

        logger.info(
            f"Server configured to run at {app_config.server_host}:{app_config.server_port}"
        )

        # Create and Run Application
        application = ChatServerApplication(config=app_config)

        # Setup signal handlers for graceful shutdown
        loop = asyncio.get_running_loop()

        signals_to_handle = []
        if sys.platform.startswith("win"):
            signals_to_handle.extend([signal.SIGINT])
        else:
            signals_to_handle.extend([signal.SIGINT, signal.SIGTERM])

        registered_signal_names = []
        for sig_value in signals_to_handle:
            try:
                # Correctly capture sig_value in lambda for the shutdown task
                loop.add_signal_handler(
                    sig_value,
                    lambda s=sig_value: asyncio.create_task(
                        shutdown(application, loop, s)
                    ),
                )
                registered_signal_names.append(signal.Signals(sig_value).name)
            except Exception as e:
                # ValueError for unsupported signals (like SIGTERM on Windows if we hadn't excluded it)
                # NotImplementedError or RuntimeError if signal handling isn't supported by the loop/platform
                # OSError for other potential system-level issues during registration
                logger.warning(
                    f"Could not set up signal handler for {signal.Signals(sig_value).name} on {sys.platform}: {e}. "
                    f"Graceful shutdown for this signal via asyncio might not work."
                )

        if registered_signal_names:
            logger.info(
                f"Successfully registered asyncio signal handlers for: {', '.join(registered_signal_names)}."
            )
        elif signals_to_handle:  # If we attempted to register but failed for all
            logger.warning("Failed to register any asyncio signal handlers.")
            logger.info("Graceful shutdown for this signal via asyncio might not work.")

        # Run the application
        await application.run_application()

    except Exception as e:
        logger.critical(f"Failed to start server: {e}", exc_info=True)
        sys.exit(1)


async def shutdown(
    application: ChatServerApplication,
    loop: asyncio.AbstractEventLoop,
    sig: Optional[int] = None,
):
    """Handle graceful shutdown of the server."""
    signal_name_str = ""
    if sig:
        try:
            # Convert signal number to its name (e.g., SIGINT, SIGTERM)
            signal_name_str = f" by signal {signal.Signals(sig).name}"
        except ValueError:
            signal_name_str = f" by signal number {sig}"  # Fallback if not a standard signal.Signals member

    logger.info(f"Server shutdown initiated{signal_name_str}...")

    # Stop the application
    await application.stop()

    # Stop the event loop
    loop.stop()
    logger.info("Event loop stopped. Server shutdown complete.")


def run_server_main():  # Synchronous wrapper for asyncio.run
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        # This should be handled by our signal handler, but as a fallback
        logger.info("Server shutting down due to KeyboardInterrupt...")
    except (
        Exception
    ) as e:  # Catch errors from asyncio.run itself if any before logger is fully up
        print(
            f"Failed to run server: {e}", file=sys.stderr
        )  # Use stderr for early critical errors
        sys.exit(1)


if __name__ == "__main__":
    import signal

    run_server_main()
