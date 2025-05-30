"""
Test module for protocol utils functionality.

This module tests all utility functions for message serialization and
deserialization, including error handling and edge cases.
"""

import json
import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.common.errors import ErrorCode
from src.utils.protocol.enums import MessageType
from src.utils.protocol.messages import (
    ErrorResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    RegisterRequestMessage,
    RegisterResponseMessage,
)
from src.utils.protocol.payloads import (
    ErrorResponsePayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    RegisterRequestPayload,
)
from src.utils.protocol.utils import (
    dict2message,
    json2message,
    message2dict,
    message2json,
)


@pytest.mark.unit
class TestJson2Message:
    """Test json2message function."""

    def test_parse_register_request(self):
        """Test parsing a valid register request JSON."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "REGISTER_REQUEST",
                "timestamp": "2023-01-01T12:00:00Z",
                "payload": {
                    "username": "testuser",
                    "password": "password123",
                    "identity_public_key": "base64key",
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, RegisterRequestMessage)
        assert message.type == MessageType.REGISTER_REQUEST
        assert message.payload.username == "testuser"
        assert message.payload.password == "password123"
        assert message.payload.identity_public_key == "base64key"

    def test_parse_login_request(self):
        """Test parsing a valid login request JSON."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "LOGIN_REQUEST",
                "timestamp": "2023-01-01T12:00:00Z",
                "payload": {
                    "username": "testuser",
                    "password": "password123",
                    "ephemeral_public_key": "ephemeral_key",
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, LoginRequestMessage)
        assert message.type == MessageType.LOGIN_REQUEST
        assert message.payload.username == "testuser"

    def test_parse_login_response(self):
        """Test parsing a valid login response JSON."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "LOGIN_RESPONSE",
                "timestamp": "2023-01-01T12:00:00Z",
                "token": "session_token_123",
                "payload": {
                    "success": True,
                    "message": "Login successful",
                    "user_id": str(uuid.uuid4()),
                    "username": "testuser",
                    "low_opk_count_warning": False,
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, LoginResponseMessage)
        assert message.type == MessageType.LOGIN_RESPONSE
        assert message.token == "session_token_123"
        assert message.payload.success is True

    def test_parse_error_response(self):
        """Test parsing a valid error response JSON."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "ERROR_RESPONSE",
                "timestamp": "2023-01-01T12:00:00Z",
                "payload": {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "Bad Request",
                    "error_details": {"field": "username"},
                    "retry_after": 30,
                    "request_id": "req_123",
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, ErrorResponseMessage)
        assert message.payload.error_code == ErrorCode.UNKNOWN_ERROR
        assert message.payload.error_message == "Bad Request"

    def test_parse_malformed_json(self):
        """Test parsing malformed JSON raises appropriate error."""
        malformed_json = '{"type": "LOGIN_REQUEST", "payload": {'

        with pytest.raises(json.JSONDecodeError):
            json2message(malformed_json)

    def test_parse_invalid_message_type(self):
        """Test parsing JSON with invalid message type."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "INVALID_TYPE",
                "timestamp": "2023-01-01T12:00:00Z",
                "payload": {},
            }
        )

        with pytest.raises(ValidationError):
            json2message(json_str)

    def test_parse_missing_required_fields(self):
        """Test parsing JSON missing required fields."""
        json_str = json.dumps(
            {
                "type": "REGISTER_REQUEST",
                "payload": {
                    "username": "test"
                    # Missing password
                },
            }
        )

        with pytest.raises(ValidationError):
            json2message(json_str)

    def test_parse_extra_fields_forbidden(self):
        """Test parsing JSON with extra fields (should be forbidden)."""
        json_str = json.dumps(
            {
                "message_id": str(uuid.uuid4()),
                "type": "LOGIN_REQUEST",
                "timestamp": "2023-01-01T12:00:00Z",
                "extra_field": "not_allowed",
                "payload": {"username": "testuser", "password": "password123"},
            }
        )

        with pytest.raises(ValidationError):
            json2message(json_str)


@pytest.mark.unit
class TestMessage2Json:
    """Test message2json function."""

    def test_serialize_register_request(self):
        """Test serializing a register request message."""
        payload = RegisterRequestPayload(
            username="testuser", password="password123", identity_public_key="base64key"
        )
        message = RegisterRequestMessage(payload=payload)

        json_str = message2json(message)
        data = json.loads(json_str)

        assert data["type"] == "REGISTER_REQUEST"
        assert data["payload"]["username"] == "testuser"
        assert data["payload"]["password"] == "password123"
        assert "message_id" in data
        assert "timestamp" in data

    def test_serialize_login_response(self):
        """Test serializing a login response message."""
        payload = LoginResponsePayload(
            success=True,
            message="Login successful",
            user_id=str(uuid.uuid4()),
            username="testuser",
            low_opk_count_warning=False,
        )
        message = LoginResponseMessage(payload=payload, token="session_token_123")

        json_str = message2json(message)
        data = json.loads(json_str)

        assert data["type"] == "LOGIN_RESPONSE"
        assert data["token"] == "session_token_123"
        assert data["payload"]["success"] is True

    def test_serialize_error_response(self):
        """Test serializing an error response message."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Not Found",
            error_details={"resource": "user"},
            retry_after=60,
        )
        message = ErrorResponseMessage(payload=payload)

        json_str = message2json(message)
        data = json.loads(json_str)

        assert data["type"] == "ERROR_RESPONSE"
        assert data["payload"]["error_code"] == ErrorCode.UNKNOWN_ERROR.value
        assert data["payload"]["error_details"]["resource"] == "user"

    def test_serialize_with_correlation_id(self):
        """Test serializing message with correlation_id."""
        correlation_id = uuid.uuid4()
        payload = LogoutRequestPayload()
        message = LogoutRequestMessage(payload=payload, correlation_id=correlation_id)

        json_str = message2json(message)
        data = json.loads(json_str)

        assert data["correlation_id"] == str(correlation_id)


@pytest.mark.unit
class TestDict2Message:
    """Test dict2message function."""

    def test_parse_dict_register_request(self):
        """Test parsing a dictionary into register request message."""
        data = {
            "message_id": str(uuid.uuid4()),
            "type": "REGISTER_REQUEST",
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {"username": "testuser", "password": "password123"},
        }

        message = dict2message(data)
        assert isinstance(message, RegisterRequestMessage)
        assert message.payload.username == "testuser"

    def test_parse_dict_invalid_type(self):
        """Test parsing dictionary with invalid message type."""
        data = {"type": "INVALID_TYPE", "payload": {}}

        with pytest.raises(ValidationError):
            dict2message(data)

    def test_parse_dict_missing_type(self):
        """Test parsing dictionary missing type field."""
        data = {"payload": {"username": "test"}}

        with pytest.raises(ValidationError):
            dict2message(data)


@pytest.mark.unit
class TestMessage2Dict:
    """Test message2dict function."""

    def test_convert_register_request_to_dict(self):
        """Test converting a register request message to dict."""
        payload = RegisterRequestPayload(
            username="testuser", password="password123", identity_public_key="base64key"
        )
        message = RegisterRequestMessage(payload=payload)

        data = message2dict(message)

        assert data["type"] == "REGISTER_REQUEST"
        assert data["payload"]["username"] == "testuser"
        assert data["payload"]["password"] == "password123"

    def test_convert_with_optional_fields(self):
        """Test converting message with optional fields to dict."""
        # The payload below does not have user_id and username fields because it is mocking a failed login response
        payload = LoginResponsePayload(
            success=False,
            message="Invalid credentials",
            low_opk_count_warning=False,
        )
        message = LoginResponseMessage(
            payload=payload, token="some_token", correlation_id=uuid.uuid4()
        )

        data = message2dict(message)

        assert data["token"] == "some_token"
        assert "correlation_id" in data
        assert data["payload"]["user_id"] is None


@pytest.mark.unit
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_json_object(self):
        """Test parsing empty JSON object."""
        json_str = "{}"

        with pytest.raises(ValidationError):
            json2message(json_str)

    def test_null_payload_fields(self):
        """Test handling null values in optional payload fields."""
        json_str = json.dumps(
            {
                "type": "REGISTER_RESPONSE",
                "payload": {
                    "success": False,
                    "message": "Registration failed",
                    "user_id": None,
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, RegisterResponseMessage)
        assert message.payload.user_id is None

    def test_unicode_in_messages(self):
        """Test handling Unicode characters in message fields."""
        json_str = json.dumps(
            {
                "type": "ERROR_RESPONSE",
                "payload": {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "用户名包含无效字符",
                    "error_details": {"field": "用户名"},
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, ErrorResponseMessage)
        assert "用户名" in message.payload.error_message

    def test_large_message_handling(self):
        """Test handling messages with large payload data."""
        large_details = {f"field_{i}": f"value_{i}" * 100 for i in range(100)}

        json_str = json.dumps(
            {
                "type": "ERROR_RESPONSE",
                "payload": {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "Internal server error",
                    "error_details": large_details,
                },
            }
        )

        message = json2message(json_str)
        assert isinstance(message, ErrorResponseMessage)
        assert message.payload.error_details is not None
        assert message.payload.error_details == large_details
        assert len(message.payload.error_details) == 100


@pytest.mark.unit
class TestTimestampHandling:
    """Test timestamp handling in messages."""

    def test_various_timestamp_formats(self):
        """Test parsing various timestamp formats."""
        timestamp_formats = [
            "2023-01-01T12:00:00Z",
            "2023-01-01T12:00:00+00:00",
            "2023-01-01T12:00:00.123456Z",
            "2023-01-01T12:00:00.123456+00:00",
        ]

        for timestamp in timestamp_formats:
            json_str = json.dumps(
                {
                    "type": "LOGIN_REQUEST",
                    "timestamp": timestamp,
                    "payload": {"username": "testuser", "password": "password123"},
                }
            )

            message = json2message(json_str)
            assert isinstance(message.timestamp, datetime)
            assert message.timestamp.tzinfo == UTC

    def test_default_timestamp_generation(self):
        """Test that messages get default UTC timestamps when not provided."""
        json_str = json.dumps({"type": "LOGOUT_REQUEST", "payload": {}})

        before_parse = datetime.now(UTC)
        message = json2message(json_str)
        after_parse = datetime.now(UTC)

        assert before_parse <= message.timestamp <= after_parse
        assert message.timestamp.tzinfo == UTC
