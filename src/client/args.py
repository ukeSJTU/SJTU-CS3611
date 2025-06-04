"""
Argument parsing utilities for the whisper client application.

This module provides common argument parsing functionality for different client UIs.
"""

import argparse
from typing import Any, Dict


def create_base_parser(
    description: str = "Whisper Client Application",
    add_ui_choice: bool = False,
) -> argparse.ArgumentParser:
    """
    Create a base argument parser with common client arguments.

    Args:
        description: Description for the argument parser.
        add_ui_choice: Whether to add UI selection argument (for main entry in src/client/main.py).

    Returns:
        ArgumentParser: Configured argument parser.
    """
    parser = argparse.ArgumentParser(description=description)

    # UI choice argument (only for main entry)
    if add_ui_choice:
        parser.add_argument(
            "--ui",
            type=str,
            choices=["cli"],  # TODO add web ui
            default="cli",
            help="Choose UI interface type (default: cli)",
        )

    # Common arguments
    parser.add_argument(
        "--config_file",
        type=str,
        help="Path to the client configuration file",
    )
    parser.add_argument(
        "--host",
        type=str,
        help="Server hostname or IP address",
    )
    parser.add_argument(
        "--port",
        type=int,
        help="Server port number",
    )
    parser.add_argument(
        "--log_level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging level",
    )

    return parser


def create_cli_parser() -> argparse.ArgumentParser:
    """
    Create argument parser specifically for CLI interface.

    Returns:
        ArgumentParser: CLI-specific argument parser.
    """
    parser = create_base_parser("Whisper CLI Client")

    # TODO: add cli-specific arguments
    _subparsers = parser.add_subparsers(dest="command", help="Available commands")

    return parser


def create_streamlit_parser() -> argparse.ArgumentParser:
    """
    Create argument parser specifically for Streamlit interface.

    Returns:
        ArgumentParser: Streamlit-specific argument parser.
    """

    parser = create_base_parser("Whisper Streamlit Client")

    parser.add_argument(
        "--host_ui",
        type=str,
        default="localhost",
        help="Host for Streamlit UI",
    )
    parser.add_argument(
        "--port_ui",
        type=int,
        default=8501,
        help="Port for Streamlit UI",
    )

    return parser


def create_tkinter_parser() -> argparse.ArgumentParser:
    """
    Create argument parser specifically for Tkinter interface.

    Returns:
        ArgumentParser: Tkinter-specific argument parser.
    """
    parser = create_base_parser("Whisper Tkinter Client")

    # TODO: add theme choice argument
    parser.add_argument(
        "--theme",
        type=str,
        default="solarized_light",
        help="Theme for Tkinter UI",
    )

    return parser


def get_config_overrides(args: argparse.Namespace) -> Dict[str, Any]:
    """
    Extract configuration overrides from parsed arguments.

    Args:
        args: Parsed command-line arguments.

    Returns:
        Dict containing configuration overrides.
    """
    overrides = {}

    if args.host is not None:
        overrides["server_host"] = args.host
    if args.port is not None:
        overrides["server_port"] = args.port
    if args.log_level is not None:
        overrides["log"] = {"level": args.log_level}

    return overrides


def parse_main_arguments() -> argparse.Namespace:
    """Parse arguments for main client entry point."""
    parser = create_base_parser("Whisper Client", add_ui_choice=True)
    return parser.parse_args()


def parse_cli_arguments() -> argparse.Namespace:
    """Parse arguments for CLI interface."""
    parser = create_cli_parser()
    return parser.parse_args()


def parse_streamlit_arguments() -> argparse.Namespace:
    """Parse arguments for Streamlit interface."""
    parser = create_streamlit_parser()
    return parser.parse_args()


def parse_tkinter_arguments() -> argparse.Namespace:
    """Parse arguments for Tkinter interface."""
    parser = create_tkinter_parser()
    return parser.parse_args()
