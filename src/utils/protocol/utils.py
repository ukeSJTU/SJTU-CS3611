"""
Protocol Utility Functions

This module provides utility functions for message serialization and
deserialization, following the protocol specifications.

These functions handle the JSON conversion and parsing of protocol messages,
but do not handle network framing (that's handled by common.network).
"""

import json
from typing import Any, Dict

from .unions import AnyMessage, MessageWrapper


def json2message(json_str: str) -> AnyMessage:
    """
    Parse a JSON string into the appropriate message envelope type.

    This function uses Pydantic's discriminated union capability to automatically
    determine the correct message type based on the 'type' field in the JSON.

    Args:
        json_str: JSON string representing a message

    Returns:
        The parsed message object of the appropriate specific type

    Raises:
        ValidationError: If the message doesn't match any defined schema
        json.JSONDecodeError: If the JSON is malformed
    """
    data = json.loads(json_str)
    wrapper = MessageWrapper(message=data)
    return wrapper.message


def message2json(message: AnyMessage) -> str:
    """
    Serialize a message envelope object to JSON string.

    Args:
        message: A message envelope object inheriting from BaseMessageEnvelope

    Returns:
        JSON string representation of the message

    Raises:
        ValueError: If message serialization fails
    """
    try:
        return message.model_dump_json()
    except Exception as e:
        raise ValueError(f"Message serialization error: {e}") from e


def dict2message(data: Dict[str, Any]) -> AnyMessage:
    """
    Parse a dictionary into the appropriate message envelope type.

    This is useful when you already have parsed JSON data as a dictionary.

    Args:
        data: Dictionary representing a message

    Returns:
        The parsed message object of the appropriate specific type

    Raises:
        ValidationError: If the message doesn't match any defined schema
    """
    wrapper = MessageWrapper(message=data)  # type: ignore
    return wrapper.message


def message2dict(message: AnyMessage) -> Dict[str, Any]:
    """
    Convert a message envelope object to dictionary.

    Args:
        message: A message envelope object inheriting from BaseMessageEnvelope

    Returns:
        Dictionary representation of the message

    Raises:
        ValueError: If message serialization fails
    """
    try:
        return message.model_dump()
    except Exception as e:
        raise ValueError(f"Message serialization error: {e}") from e


def process_incoming_json_string(json_str: str) -> AnyMessage:
    """
    Example function to parse and process an incoming JSON message.

    This is a convenience wrapper around json2message with error handling.

    Args:
        json_str: The JSON string to parse

    Returns:
        The parsed message of the appropriate type

    Raises:
        Exception: If parsing fails
    """
    try:
        return json2message(json_str)
    except Exception as e:
        print(f"Error parsing message: {str(e)}")
        raise
