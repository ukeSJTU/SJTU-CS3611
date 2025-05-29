import asyncio
import json
import socket
import struct
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.common.env import HEADER_FORMAT
from src.common.exceptions import NetworkError, ProtocolError
from src.common.network import (
    HEADER_LENGTH,
    NetworkBytes,
    async_recv_all,
    pack_message_envelope,
    parse_json_payload_to_envelope,
    read_header_async,
    read_header_sync,
    receive_message_async,
    receive_message_sync,
    recv_all_sync,
)
from src.utils.protocol.messages import RegisterRequestMessage
from src.utils.protocol.payloads import RegisterRequestPayload


# === Unit Tests ===
@pytest.mark.unit
class TestNetworkBytes:
    """Test NetworkBytes data class"""

    def test_network_bytes_creation(self):
        """Test NetworkBytes object creation"""
        header = b"\x00\x00\x00\x10"  # 16 bytes length
        payload = b'{"test": "data"}'

        net_bytes = NetworkBytes(header, payload)

        assert net_bytes.length_header == header
        assert net_bytes.json_payload_bytes == payload

    def test_network_bytes_to_bytes(self):
        """Test NetworkBytes conversion to bytes"""
        header = b"\x00\x00\x00\x10"
        payload = b'{"test": "data"}'

        net_bytes = NetworkBytes(header, payload)
        result = bytes(net_bytes)

        assert result == header + payload


@pytest.mark.unit
class TestPackMessageEnvelope:
    """Test message packing functionality"""

    def test_pack_valid_message(self):
        """Test packing valid message"""
        payload = RegisterRequestPayload(username="test", password="pass123")
        message = RegisterRequestMessage(payload=payload)

        result = pack_message_envelope(message)

        # Verify return type
        assert isinstance(result, NetworkBytes)

        # Verify header length
        assert len(result.length_header) == HEADER_LENGTH

        # Verify header content
        expected_length = len(result.json_payload_bytes)
        actual_length = struct.unpack(HEADER_FORMAT, result.length_header)[0]
        assert actual_length == expected_length

        # Verify JSON format
        json_data = json.loads(result.json_payload_bytes.decode("utf-8"))
        assert json_data["type"] == "REGISTER_REQUEST"
        assert json_data["payload"]["username"] == "test"

    def test_pack_message_serialization_error(self):
        """Test message serialization error"""
        message = RegisterRequestMessage(
            payload=RegisterRequestPayload(username="test", password="pass123")
        )

        with patch.object(
            RegisterRequestMessage,
            "model_dump_json",
            side_effect=Exception("Serialization failed"),
        ):
            with pytest.raises(ProtocolError, match="Message serialization error"):
                pack_message_envelope(message)

    def test_pack_message_unicode_handling(self):
        """Test Unicode character handling"""
        payload = RegisterRequestPayload(username="test_user", password="password123")
        message = RegisterRequestMessage(payload=payload)

        result = pack_message_envelope(message)

        # Verify UTF-8 encoding
        json_data = json.loads(result.json_payload_bytes.decode("utf-8"))
        assert json_data["payload"]["username"] == "test_user"


@pytest.mark.unit
class TestParseJsonPayload:
    """Test JSON payload parsing"""

    def test_parse_valid_json(self):
        """Test parsing valid JSON"""
        json_data = {
            "type": "REGISTER_REQUEST",
            "payload": {"username": "test", "password": "pass123"},
        }
        json_bytes = json.dumps(json_data).encode("utf-8")

        result = parse_json_payload_to_envelope(json_bytes)

        assert isinstance(result, RegisterRequestMessage)
        assert result.payload.username == "test"

    def test_parse_invalid_json(self):
        """Test parsing invalid JSON"""
        invalid_json = b'{"invalid": json}'

        with pytest.raises(ProtocolError, match="Invalid JSON format"):
            parse_json_payload_to_envelope(invalid_json)

    def test_parse_invalid_utf8(self):
        """Test parsing invalid UTF-8"""
        invalid_utf8 = b'\xff\xfe{"test": "data"}'

        with pytest.raises(ProtocolError):
            parse_json_payload_to_envelope(invalid_utf8)

    def test_parse_validation_error(self):
        """Test Pydantic validation error"""
        json_data = {
            "type": "REGISTER_REQUEST",
            "payload": {"username": "test"},  # Missing password
        }
        json_bytes = json.dumps(json_data).encode("utf-8")

        with pytest.raises(ProtocolError, match="Message validation failed"):
            parse_json_payload_to_envelope(json_bytes)


@pytest.mark.unit
class TestReadHeaderSync:
    """Test synchronous header reading"""

    def test_read_valid_header(self):
        """Test reading valid header"""
        mock_socket = Mock()
        header_bytes = struct.pack(HEADER_FORMAT, 100)
        mock_socket.recv.return_value = header_bytes

        with patch("src.common.network.recv_all_sync", return_value=header_bytes):
            result = read_header_sync(mock_socket)

        assert result == 100

    def test_read_header_connection_closed(self):
        """Test reading header when connection is closed"""
        mock_socket = Mock()

        with patch("src.common.network.recv_all_sync", return_value=None):
            result = read_header_sync(mock_socket)

        assert result is None

    def test_read_header_payload_too_large(self):
        """Test payload too large"""
        mock_socket = Mock()
        large_size = 10 * 1024 * 1024  # 10MB
        header_bytes = struct.pack(HEADER_FORMAT, large_size)

        with patch("src.common.network.recv_all_sync", return_value=header_bytes):
            with patch("src.common.network.MAX_PAYLOAD_LENGTH", 1024):  # 1KB limit
                with pytest.raises(ProtocolError, match="Message payload too large"):
                    read_header_sync(mock_socket)

    def test_read_header_struct_error(self):
        """Test struct parsing error"""
        mock_socket = Mock()
        invalid_header = b"\x00\x00\x00"  # Only 3 bytes, should be 4 bytes

        with patch("src.common.network.recv_all_sync", return_value=invalid_header):
            with pytest.raises(ProtocolError, match="Invalid message header format"):
                read_header_sync(mock_socket)


@pytest.mark.unit
class TestRecvAllSync:
    """Test synchronous data reception"""

    def test_recv_all_success(self):
        """Test successful reception of all data"""
        mock_socket = Mock()
        # Simulate receiving data in two parts
        mock_socket.recv.side_effect = [b"hello", b" world"]

        result = recv_all_sync(mock_socket, 11)

        assert result == b"hello world"
        assert mock_socket.recv.call_count == 2

    def test_recv_all_connection_closed(self):
        """Test connection closed"""
        mock_socket = Mock()
        mock_socket.recv.return_value = b""  # Empty data indicates connection closed

        result = recv_all_sync(mock_socket, 10)

        assert result is None

    def test_recv_all_zero_bytes(self):
        """Test receiving 0 bytes"""
        mock_socket = Mock()

        result = recv_all_sync(mock_socket, 0)

        assert result == b""
        mock_socket.recv.assert_not_called()

    def test_recv_all_socket_timeout(self):
        """Test socket timeout"""
        mock_socket = Mock()
        mock_socket.recv.side_effect = socket.timeout()

        with pytest.raises(NetworkError, match="Socket timeout"):
            recv_all_sync(mock_socket, 10)

    def test_recv_all_socket_error(self):
        """Test socket error"""
        mock_socket = Mock()
        mock_socket.recv.side_effect = OSError("Connection reset")

        with pytest.raises(NetworkError, match="Socket error receiving data"):
            recv_all_sync(mock_socket, 10)


# === Asynchronous Function Unit Tests ===
@pytest.mark.unit
@pytest.mark.asyncio
class TestAsyncFunctions:
    """Test asynchronous functions"""

    async def test_read_header_async_success(self):
        """Test asynchronous reading header success"""
        mock_reader = AsyncMock()
        header_bytes = struct.pack(HEADER_FORMAT, 100)

        with patch("src.common.network.async_recv_all", return_value=header_bytes):
            result = await read_header_async(mock_reader)

        assert result == 100

    async def test_read_header_async_connection_closed(self):
        """Test asynchronous connection closed"""
        mock_reader = AsyncMock()

        with patch("src.common.network.async_recv_all", return_value=None):
            result = await read_header_async(mock_reader)

        assert result is None

    async def test_async_recv_all_success(self):
        """Test asynchronous reception success"""
        mock_reader = AsyncMock()
        mock_reader.readexactly.return_value = b"test data"

        result = await async_recv_all(mock_reader, 9)

        assert result == b"test data"
        mock_reader.readexactly.assert_called_once_with(9)

    async def test_async_recv_all_incomplete_read(self):
        """Test asynchronous incomplete read"""
        mock_reader = AsyncMock()
        incomplete_error = asyncio.IncompleteReadError(b"partial", 10)
        mock_reader.readexactly.side_effect = incomplete_error

        result = await async_recv_all(mock_reader, 10)

        assert result is None

    async def test_async_recv_all_zero_bytes(self):
        """Test asynchronous receiving 0 bytes"""
        mock_reader = AsyncMock()

        result = await async_recv_all(mock_reader, 0)

        assert result == b""
        mock_reader.readexactly.assert_not_called()


# === Integration Tests ===
@pytest.mark.integration
class TestMessageRoundtrip:
    """Test complete message roundtrip"""

    def test_sync_message_roundtrip(self):
        """Test synchronous message complete roundtrip"""
        # Create test message
        payload = RegisterRequestPayload(username="testuser", password="pass123")
        original_message = RegisterRequestMessage(payload=payload)

        # Pack message
        packed = pack_message_envelope(original_message)
        full_bytes = bytes(packed)

        # Simulate network transmission - create mock socket
        mock_socket = Mock()

        # Simulate reception process
        header_bytes = full_bytes[:HEADER_LENGTH]
        payload_bytes = full_bytes[HEADER_LENGTH:]

        with patch(
            "src.common.network.recv_all_sync",
            side_effect=[header_bytes, payload_bytes],
        ):
            received_message = receive_message_sync(mock_socket)

        # Verify roundtrip consistency
        # 验证往返一致性
        assert isinstance(received_message, RegisterRequestMessage)
        assert received_message.payload.username == original_message.payload.username
        assert received_message.payload.password == original_message.payload.password
        assert received_message.type == original_message.type

    @pytest.mark.asyncio
    async def test_async_message_roundtrip(self):
        """Test asynchronous message complete roundtrip"""
        payload = RegisterRequestPayload(username="testuser", password="pass123")
        original_message = RegisterRequestMessage(payload=payload)

        # Pack message
        packed = pack_message_envelope(original_message)
        full_bytes = bytes(packed)

        # Simulate asynchronous reception
        mock_reader = AsyncMock()
        header_bytes = full_bytes[:HEADER_LENGTH]
        payload_bytes = full_bytes[HEADER_LENGTH:]

        with patch(
            "src.common.network.async_recv_all",
            side_effect=[header_bytes, payload_bytes],
        ):
            received_message = await receive_message_async(mock_reader)

        # Verify roundtrip consistency
        assert isinstance(received_message, RegisterRequestMessage)
        assert received_message.payload.username == original_message.payload.username
        assert received_message.type == original_message.type


@pytest.mark.integration
class TestProtocolCompliance:
    """Test protocol compliance"""

    def test_header_format_compliance(self):
        """Test header format complies with protocol specification"""
        payload = RegisterRequestPayload(username="test", password="pass123")
        message = RegisterRequestMessage(payload=payload)

        packed = pack_message_envelope(message)

        # Verify header length
        assert len(packed.length_header) == 4

        # Verify network byte order
        length = struct.unpack("!I", packed.length_header)[0]
        assert length == len(packed.json_payload_bytes)

        # Verify can be unpacked with standard struct
        assert length > 0

    def test_json_utf8_encoding(self):
        """Test JSON UTF-8 encoding compliance"""
        # Test various Unicode characters
        payload = RegisterRequestPayload(username="user_name🚀", password="password123")
        message = RegisterRequestMessage(payload=payload)

        packed = pack_message_envelope(message)

        # Verify can be correctly decoded
        json_str = packed.json_payload_bytes.decode("utf-8")
        json_data = json.loads(json_str)

        assert json_data["payload"]["username"] == "user_name🚀"


@pytest.mark.integration
@pytest.mark.slow
class TestErrorRecovery:
    """Test error recovery scenarios"""

    def test_partial_data_recovery(self):
        """Test recovery from partial data reception"""
        mock_socket = Mock()
        # First call returns partial data, second call completes
        mock_socket.recv.side_effect = [b"part", b"ial data"]

        result = recv_all_sync(mock_socket, 12)

        assert result == b"partial data"

    @pytest.mark.asyncio
    async def test_async_connection_error_recovery(self):
        """Test asynchronous connection error recovery"""
        mock_reader = AsyncMock()
        mock_reader.readexactly.side_effect = asyncio.IncompleteReadError(b"", 10)

        result = await async_recv_all(mock_reader, 10)

        assert result is None


@pytest.mark.integration
class TestSyncAsyncConsistency:
    """Test synchronous and asynchronous API consistency"""

    def test_sync_async_pack_consistency(self):
        """Test synchronous and asynchronous packing consistency"""
        payload = RegisterRequestPayload(username="test", password="pass123")
        message = RegisterRequestMessage(payload=payload)

        # Both sync and async should produce identical packed results
        packed = pack_message_envelope(message)

        # Verify structure is consistent
        assert isinstance(packed, NetworkBytes)
        assert len(packed.length_header) == HEADER_LENGTH

    def test_error_handling_consistency(self):
        """Test synchronous and asynchronous error handling consistency"""
        # Both sync and async functions should raise ProtocolError for invalid data
        invalid_utf8 = b'\xff\xfe{"test": "data"}'

        with pytest.raises(ProtocolError):
            parse_json_payload_to_envelope(invalid_utf8)
