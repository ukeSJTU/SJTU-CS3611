"""
Network utilities for message serialization and transport.

This module handles low-level network operations for both client and server:
- Message serialization/deserialization
- Network byte packing/unpacking with headers
- Socket I/O operations (both synchronous for client and asynchronous for server)

The protocol uses a simple format:
1. A 4-byte header containing the length of the JSON payload (network byte order)
2. A JSON payload containing the serialized message

Note: Client uses synchronous socket+threading while server uses asyncio.
"""

import asyncio
import json
import socket
import struct
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError

from src.common.env import HEADER_FORMAT, MAX_PAYLOAD_LENGTH
from src.common.exceptions import NetworkError, ProtocolError
from src.common.logger import logger
from src.utils.protocol import AnyMessage, BaseMessageEnvelope, json2message

# Header format: 4-byte unsigned integer in network byte order (big-endian)
# This header only contains the length of the JSON payload
HEADER_LENGTH = struct.calcsize(HEADER_FORMAT)


@dataclass
class NetworkBytes:
    """Container for the bytes to be sent over the network, including header and payload."""

    length_header: bytes
    json_payload_bytes: bytes

    def __bytes__(self) -> bytes:
        return self.length_header + self.json_payload_bytes


def pack_message_envelope(message_envelope: BaseMessageEnvelope) -> NetworkBytes:
    """
    Serialize a Pydantic message envelope object to JSON bytes and add a length header.
    This function constructs the complete byte stream ready to be sent over the network.

    Args:
        message_envelope: A Pydantic model instance inheriting from BaseMessageEnvelope.

    Returns:
        Bytes containing the 4-byte length header and JSON payload.

    Raises:
        ProtocolError: If Pydantic model serialization fails.
    """
    try:
        # Pydantic's model_dump_json() converts MessageType enum members to their string values
        json_payload_bytes = message_envelope.model_dump_json().encode("utf-8")
    except Exception as e:  # Catch potential errors during Pydantic serialization
        logger.error(f"Failed to serialize message envelope to JSON: {e}")
        raise ProtocolError(f"Message serialization error: {e}") from e

    length_header = struct.pack(HEADER_FORMAT, len(json_payload_bytes))
    return NetworkBytes(length_header, json_payload_bytes)


def parse_json_payload_to_envelope(json_payload_bytes: bytes) -> AnyMessage:
    """
    Parse received JSON payload bytes into a specific Pydantic message envelope object.
    Uses AnyMessage (Union of all specific message envelope types) for parsing,
    Pydantic will automatically select the correct model based on the "type" field in JSON.

    Args:
        json_payload_bytes: Raw JSON payload bytes received from the network.

    Returns:
        A specific Pydantic message envelope object instance (e.g., LoginRequestMessage).

    Raises:
        ProtocolError: If JSON parsing or Pydantic model validation fails.
    """
    try:
        json_string = json_payload_bytes.decode("utf-8")
        # model_validate_json handles conversion and validation from string to Pydantic model
        # AnyMessage is a Union, Pydantic will automatically differentiate based on the "type" field
        parsed_envelope = json2message(json_string)
        return parsed_envelope
    except json.JSONDecodeError as e:
        logger.error(f"JSON decoding failed: {e.msg} at pos {e.pos}")
        logger.debug(
            f"Problematic JSON data (first 100 bytes): {json_payload_bytes[:100]!r}"
        )
        raise ProtocolError(f"Invalid JSON format: {e.msg}", error_code=1002) from e
    except ValidationError as e:
        logger.error(f"Pydantic model validation failed: {e.errors()}")
        logger.debug(
            f"Problematic JSON data for Pydantic (first 100 bytes): {json_payload_bytes[:100]!r}"
        )
        raise ProtocolError(
            f"Message validation failed: {e.errors()}", error_code=1003
        ) from e
    except Exception as e:  # Catch any other unexpected errors during parsing
        logger.error(f"Unexpected error parsing message envelope: {e}")
        logger.debug(
            f"Problematic JSON data (first 100 bytes): {json_payload_bytes[:100]!r}"
        )
        raise ProtocolError(
            f"Unexpected error parsing message: {e}", error_code=1004
        ) from e


def read_header_sync(sock: socket.socket) -> Optional[int]:
    """
    Synchronously read the message header from a socket and parse the JSON payload length.

    Used by the client side with blocking sockets.

    Args:
        sock: A connected socket object.

    Returns:
        The length of the JSON payload, or None if connection closed.

    Raises:
        ProtocolError: If header format is invalid or payload size exceeds maximum.
        NetworkError: If socket connection errors occur.
    """
    try:
        header_bytes = recv_all_sync(sock, HEADER_LENGTH)
        if header_bytes is None:
            return None  # Connection closed or error
        json_payload_length = struct.unpack(HEADER_FORMAT, header_bytes)[0]

        # Check if payload exceeds maximum allowed size
        if json_payload_length > MAX_PAYLOAD_LENGTH:
            logger.error(
                f"Payload length {json_payload_length} exceeds max allowed {MAX_PAYLOAD_LENGTH}"
            )
            raise ProtocolError(
                f"Message payload too large (max: {MAX_PAYLOAD_LENGTH} bytes)",
                error_code=3002,  # PAYLOAD_TOO_LARGE
            )

        return json_payload_length
    except struct.error as e:
        logger.error(f"Error unpacking header: {e}")
        raise ProtocolError(
            f"Invalid message header format: {e}", error_code=1001
        ) from e
    except ProtocolError:  # Propagate ProtocolError from recv_all_sync
        raise
    except NetworkError:  # Propagate NetworkError from recv_all_sync
        raise
    except Exception as e:  # Catch any other unexpected errors
        logger.error(f"Unexpected error reading header synchronously: {e}")
        raise NetworkError(f"Unexpected error during sync header read: {e}") from e


async def read_header_async(reader: asyncio.StreamReader) -> Optional[int]:
    """
    Asynchronously read the message header from a StreamReader and parse the JSON payload length.

    Used by the server side with asyncio streams.

    Args:
        reader: An asyncio StreamReader object.

    Returns:
        The length of the JSON payload, or None if connection closed.

    Raises:
        ProtocolError: If header format is invalid or payload size exceeds maximum.
        NetworkError: If stream connection errors occur.
    """
    try:
        header_bytes = await async_recv_all(reader, HEADER_LENGTH)
        if header_bytes is None:
            return None  # Connection closed or error
        json_payload_length = struct.unpack(HEADER_FORMAT, header_bytes)[0]

        # Check if payload exceeds maximum allowed size
        if json_payload_length > MAX_PAYLOAD_LENGTH:
            logger.error(
                f"Payload length {json_payload_length} exceeds max allowed {MAX_PAYLOAD_LENGTH}"
            )
            raise ProtocolError(
                f"Message payload too large (max: {MAX_PAYLOAD_LENGTH} bytes)",
                error_code=3002,  # PAYLOAD_TOO_LARGE
            )

        return json_payload_length
    except struct.error as e:
        logger.error(f"Error unpacking header: {e}")
        raise ProtocolError(
            f"Invalid message header format: {e}", error_code=1001
        ) from e
    except NetworkError:  # Propagate NetworkError from async_recv_all
        raise
    except asyncio.IncompleteReadError as e:  # Specific to asyncio streams
        logger.warning(
            f"Connection closed while reading header (IncompleteReadError): {e.partial}"
        )
        return None  # Treat as connection closed
    except Exception as e:  # Catch any other unexpected errors
        logger.error(f"Unexpected error reading header asynchronously: {e}")
        raise NetworkError(f"Unexpected error during async header read: {e}") from e


def recv_all_sync(sock: socket.socket, n_bytes: int) -> Optional[bytes]:
    """
    Ensure exactly n_bytes are received from a blocking socket.

    Used by the client side with synchronous socket operations.
    Returns None if the connection is closed before receiving all bytes.

    Args:
        sock: A connected socket object.
        n_bytes: Number of bytes to receive.

    Returns:
        The received bytes, or None if connection closed prematurely.

    Raises:
        NetworkError: If socket errors occur during reception.
    """
    if n_bytes == 0:
        return b""
    data = b""
    try:
        while len(data) < n_bytes:
            packet = sock.recv(n_bytes - len(data))
            if not packet:  # Socket connection broken
                logger.warning(
                    f"Connection closed by peer while expecting {n_bytes} bytes, got {len(data)}."
                )
                return None
            data += packet
        return data
    except socket.timeout:
        logger.error("Socket timeout during recv_all_sync.")
        raise NetworkError("Socket timeout receiving data.", error_code=2002)
    except OSError as e:  # Covers various socket errors like ConnectionResetError
        logger.error(f"Socket error during recv_all_sync: {e}")
        raise NetworkError(f"Socket error receiving data: {e}", error_code=2003) from e


async def async_recv_all(reader: asyncio.StreamReader, n_bytes: int) -> Optional[bytes]:
    """
    Ensure exactly n_bytes are received from an asyncio StreamReader.

    Used by the server side with asynchronous stream operations.
    Returns None if the connection is closed before receiving all bytes (EOF).

    Args:
        reader: An asyncio StreamReader object.
        n_bytes: Number of bytes to receive.

    Returns:
        The received bytes, or None if connection closed prematurely.

    Raises:
        NetworkError: If stream errors occur during reception.
    """
    if n_bytes == 0:
        return b""
    try:
        data = await reader.readexactly(n_bytes)
        return data
    except asyncio.IncompleteReadError as e:
        # This means the connection was closed before n_bytes were received.
        # e.partial contains the bytes received before EOF.
        logger.warning(
            f"Connection closed by peer. Expected {n_bytes} bytes, got {len(e.partial)} bytes."
        )
        return None
    except OSError as e:  # Covers various stream errors
        logger.error(f"Stream error during async_recv_all: {e}")
        raise NetworkError(f"Stream error receiving data: {e}", error_code=2003) from e


async def receive_message_async(reader: asyncio.StreamReader) -> Optional[AnyMessage]:
    """
    Receive a complete message asynchronously through StreamReader.

    This is a high-level function that handles the entire receive process:
    1. Read the length header
    2. Read the JSON payload
    3. Parse the message into a Pydantic model

    Args:
        reader: An asyncio StreamReader object

    Returns:
        Parsed message envelope, or None if connection closed

    Raises:
        ProtocolError: If the message format is invalid
        NetworkError: If network errors occur
    """
    payload_length = await read_header_async(reader)
    if payload_length is None:
        return None  # Connection closed

    if payload_length == 0:  # Handle zero-length payload if meaningful
        # This might indicate a keep-alive or an empty JSON object "{}"
        json_payload_bytes = b""
    else:
        json_payload_bytes = await async_recv_all(reader, payload_length)
        if json_payload_bytes is None:
            return None  # Connection closed during payload read

    return parse_json_payload_to_envelope(json_payload_bytes)


async def send_message_async(
    writer: asyncio.StreamWriter, message: BaseMessageEnvelope
) -> None:
    """
    Send a complete message asynchronously through StreamWriter.

    This is a high-level function that handles the entire send process:
    1. Serialize the message to JSON
    2. Pack with length header
    3. Send over the network

    Args:
        writer: An asyncio StreamWriter object
        message: Pydantic message envelope to send

    Raises:
        ProtocolError: If message serialization fails
    """
    packed_bytes_obj = pack_message_envelope(message)
    writer.write(packed_bytes_obj.length_header)
    writer.write(packed_bytes_obj.json_payload_bytes)
    await writer.drain()


def receive_message_sync(sock: socket.socket) -> Optional[AnyMessage]:
    """
    Receive a complete message synchronously through socket.

    This is a high-level function that handles the entire receive process:
    1. Read the length header
    2. Read the JSON payload
    3. Parse the message into a Pydantic model

    Args:
        sock: A connected socket object

    Returns:
        Parsed message envelope, or None if connection closed

    Raises:
        ProtocolError: If the message format is invalid
        NetworkError: If network errors occur
    """
    payload_length = read_header_sync(sock)
    if payload_length is None:
        return None  # Connection closed

    if payload_length == 0:  # Handle zero-length payload if meaningful
        json_payload_bytes = b""
    else:
        json_payload_bytes = recv_all_sync(sock, payload_length)
        if json_payload_bytes is None:
            return None  # Connection closed during payload read

    return parse_json_payload_to_envelope(json_payload_bytes)


def send_message_sync(sock: socket.socket, message: BaseMessageEnvelope) -> None:
    """
    Send a complete message synchronously through socket.

    This is a high-level function that handles the entire send process:
    1. Serialize the message to JSON
    2. Pack with length header
    3. Send over the network

    Args:
        sock: A connected socket object
        message: Pydantic message envelope to send

    Raises:
        ProtocolError: If message serialization fails
        NetworkError: If socket errors occur
    """
    packed_bytes_obj = pack_message_envelope(message)
    try:
        sock.sendall(
            packed_bytes_obj.length_header + packed_bytes_obj.json_payload_bytes
        )
    except OSError as e:
        logger.error(f"Socket error during send_message_sync: {e}")
        raise NetworkError(f"Socket error sending data: {e}", error_code=2003) from e
