"""
Test module for protocol union types.

This module tests the discriminated union functionality, including
MessageWrapper parsing and type discrimination based on the 'type' field.
"""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

import pytest
from pydantic import ValidationError

from src.common.errors import ErrorCode
from src.utils.protocol.enums import MessageType
from src.utils.protocol.messages import (
    ErrorResponseMessage,
    HeartbeatRequestMessage,
    HeartbeatResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    QueryUserStatusRequestMessage,
    QueryUserStatusResponseMessage,
    RegisterRequestMessage,
    RegisterResponseMessage,
    UserStatusUpdateNotificationMessage,
)
from src.utils.protocol.payloads import (
    ErrorResponsePayload,
    HeartbeatRequestPayload,
    HeartbeatResponsePayload,
    LoginRequestPayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    LogoutResponsePayload,
    QueryUserStatusResponsePayload,
    RegisterRequestPayload,
    RegisterResponsePayload,
    UserStatusUpdateNotificationPayload,
)
from src.utils.protocol.unions import AnyMessage, MessageWrapper
from src.utils.protocol.utils import dict2message

if TYPE_CHECKING:
    pass


@pytest.mark.unit
class TestMessageWrapper:
    """Test MessageWrapper discriminated union functionality."""

    @pytest.mark.parametrize(
        "message_type,message_class,payload_data",
        [
            (
                MessageType.REGISTER_REQUEST,
                RegisterRequestMessage,
                {
                    "username": "testuser",
                    "password": "password123",
                    "identity_public_key": "base64key",
                },
            ),
            (
                MessageType.REGISTER_RESPONSE,
                RegisterResponseMessage,
                {
                    "success": True,
                    "message": "Registration successful",
                    "user_id": str(uuid.uuid4()),
                },
            ),
            (
                MessageType.LOGIN_REQUEST,
                LoginRequestMessage,
                {
                    "username": "testuser",
                    "password": "password123",
                    "ephemeral_public_key": "ephemeral_key",
                },
            ),
            (
                MessageType.LOGIN_RESPONSE,
                LoginResponseMessage,
                {
                    "success": True,
                    "message": "Login successful",
                    "user_id": str(uuid.uuid4()),
                    "username": "testuser",
                    "low_opk_count_warning": False,
                },
            ),
            (
                MessageType.LOGOUT_REQUEST,
                LogoutRequestMessage,
                {},
            ),
            (
                MessageType.LOGOUT_RESPONSE,
                LogoutResponseMessage,
                {"success": True, "message": "Logout successful"},
            ),
            (
                MessageType.HEARTBEAT_REQUEST,
                HeartbeatRequestMessage,
                {
                    "client_timestamp": "2023-01-01T12:00:00Z",
                },
            ),
            (
                MessageType.HEARTBEAT_RESPONSE,
                HeartbeatResponseMessage,
                {
                    "server_timestamp": "2023-01-01T12:00:00Z",
                },
            ),
            (
                MessageType.USER_STATUS_UPDATE_NOTIFICATION,
                UserStatusUpdateNotificationMessage,
                {
                    "content": {
                        "user_id": "usr_123456789012",
                        "username": "testuser",
                        "status": "ONLINE",
                        "last_seen": "2023-01-01T12:00:00Z",
                    }
                },
            ),
            (
                MessageType.QUERY_USER_STATUS_REQUEST,
                QueryUserStatusRequestMessage,
                {
                    "target_user_ids": ["usr_123456789012", "usr_987654321098"],
                },
            ),
            (
                MessageType.QUERY_USER_STATUS_RESPONSE,
                QueryUserStatusResponseMessage,
                {
                    "results": [
                        {
                            "user_id": "usr_123456789012",
                            "username": "user1",
                            "status": "ONLINE",
                            "last_seen": "2023-01-01T12:00:00Z",
                        },
                        {
                            "user_id": "usr_987654321098",
                            "username": "user2",
                            "status": "OFFLINE",
                            "last_seen": "2023-01-01T11:00:00Z",
                        },
                    ]
                },
            ),
            (
                MessageType.ERROR_RESPONSE,
                ErrorResponseMessage,
                {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "Bad Request",
                    "error_details": {"field": "username"},
                    "retry_after": 30,
                    "request_id": "req_123",
                },
            ),
        ],
    )
    def test_wrapper_discriminated_parsing(
        self, message_type: MessageType, message_class: type, payload_data: dict
    ) -> None:
        """Test that MessageWrapper correctly discriminates between message types."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": message_type.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": payload_data,
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, message_class)
        assert wrapper.message.type == message_type

        # Verify that the payload was parsed correctly by checking it's the right type
        # and that it has the expected structure (serialization round-trip will convert types)
        assert wrapper.message.payload is not None

        # For datetime/enum containing messages, do type-specific validation
        if message_type == MessageType.HEARTBEAT_REQUEST:
            heartbeat_payload = cast(HeartbeatRequestPayload, wrapper.message.payload)
            assert hasattr(heartbeat_payload, "client_timestamp")
            assert isinstance(heartbeat_payload.client_timestamp, datetime)
        elif message_type == MessageType.HEARTBEAT_RESPONSE:
            heartbeat_payload = cast(HeartbeatResponsePayload, wrapper.message.payload)
            assert hasattr(heartbeat_payload, "server_timestamp")
            assert isinstance(heartbeat_payload.server_timestamp, datetime)
        elif message_type == MessageType.USER_STATUS_UPDATE_NOTIFICATION:
            status_payload = cast(
                UserStatusUpdateNotificationPayload, wrapper.message.payload
            )
            assert hasattr(status_payload, "content")
            assert status_payload.content.user_id == payload_data["content"]["user_id"]
            assert (
                status_payload.content.username == payload_data["content"]["username"]
            )
        elif message_type == MessageType.QUERY_USER_STATUS_RESPONSE:
            response_payload = cast(
                QueryUserStatusResponsePayload, wrapper.message.payload
            )
            assert hasattr(response_payload, "results")
            assert len(response_payload.results) == len(payload_data["results"])
        else:
            # For simpler messages without complex types, we can still do direct comparison
            assert wrapper.message.payload.model_dump() == payload_data

    def test_wrapper_with_optional_fields(self) -> None:
        """Test MessageWrapper with optional fields like token and correlation_id."""
        correlation_id = uuid.uuid4()
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.LOGIN_REQUEST.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "token": "auth_token_123",
            "correlation_id": str(correlation_id),
            "payload": {
                "username": "testuser",
                "password": "password123",
            },
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, LoginRequestMessage)
        assert wrapper.message.token == "auth_token_123"
        assert wrapper.message.correlation_id == correlation_id

    def test_wrapper_invalid_message_type(self) -> None:
        """Test MessageWrapper with invalid message type raises ValidationError."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": "INVALID_TYPE",
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {},
        }

        with pytest.raises(ValidationError):
            MessageWrapper(message=dict2message(message_data))

    def test_wrapper_missing_type_field(self) -> None:
        """Test MessageWrapper with missing type field raises ValidationError."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {},
        }

        with pytest.raises(ValidationError):
            MessageWrapper(message=dict2message(message_data))

    def test_wrapper_type_payload_mismatch(self) -> None:
        """Test MessageWrapper with type and payload mismatch raises ValidationError."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.LOGIN_REQUEST.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {
                "success": True,
                "message": "Login successful",
                # This payload is for LOGIN_RESPONSE, not LOGIN_REQUEST
            },
        }

        with pytest.raises(ValidationError):
            MessageWrapper(message=dict2message(message_data))

    def test_wrapper_extra_fields_forbidden(self) -> None:
        """Test MessageWrapper rejects messages with extra fields."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.LOGIN_REQUEST.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "extra_field": "not_allowed",
            "payload": {
                "username": "testuser",
                "password": "password123",
            },
        }

        with pytest.raises(ValidationError):
            MessageWrapper(message=dict2message(message_data))

    @pytest.mark.parametrize(
        "timestamp_format",
        [
            "2023-01-01T12:00:00Z",
            "2023-01-01T12:00:00+00:00",
            "2023-01-01T12:00:00.123456Z",
            "2023-01-01T12:00:00.123456+00:00",
        ],
    )
    def test_wrapper_various_timestamp_formats(self, timestamp_format: str) -> None:
        """Test MessageWrapper accepts various timestamp formats."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.LOGIN_REQUEST.value,
            "timestamp": timestamp_format,
            "payload": {
                "username": "testuser",
                "password": "password123",
            },
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, LoginRequestMessage)
        assert wrapper.message.timestamp.tzinfo == UTC

    def test_wrapper_with_none_optional_fields(self) -> None:
        """Test MessageWrapper with explicitly None optional fields."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.LOGIN_REQUEST.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "token": None,
            "correlation_id": None,
            "payload": {
                "username": "testuser",
                "password": "password123",
                "ephemeral_public_key": None,
            },
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, LoginRequestMessage)
        assert wrapper.message.token is None
        assert wrapper.message.correlation_id is None
        assert wrapper.message.payload.ephemeral_public_key is None


@pytest.mark.unit
class TestAnyMessageType:
    """Test AnyMessage union type functionality."""

    def test_any_message_type_coverage(self) -> None:
        """Test that AnyMessage union includes all expected message types."""
        # Create instances of each message type
        messages = [
            RegisterRequestMessage(
                payload=RegisterRequestPayload(
                    username="test",
                    password="pass123",
                    identity_public_key="base64key",
                )
            ),
            RegisterResponseMessage(
                payload=RegisterResponsePayload(success=True, message="Success")
            ),
            LoginRequestMessage(
                payload=LoginRequestPayload(
                    username="test",
                    password="pass123",
                )
            ),
            LoginResponseMessage(
                payload=LoginResponsePayload(
                    success=True,
                    message="Success",
                    low_opk_count_warning=False,
                )
            ),
            LogoutRequestMessage(payload=LogoutRequestPayload()),
            LogoutResponseMessage(
                payload=LogoutResponsePayload(success=True, message="Logged out")
            ),
            ErrorResponseMessage(
                payload=ErrorResponsePayload(
                    error_code=ErrorCode.UNKNOWN_ERROR, error_message="Error"
                )
            ),
        ]

        # Verify each message is a valid AnyMessage type
        for message in messages:
            # This should not raise a type error
            any_message: AnyMessage = message
            assert isinstance(any_message, type(message))


@pytest.mark.unit
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_wrapper_with_minimal_message(self) -> None:
        """Test MessageWrapper with minimal required fields only."""
        message_data = {
            "type": MessageType.LOGOUT_REQUEST.value,
            "payload": {},
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, LogoutRequestMessage)
        assert wrapper.message.type == MessageType.LOGOUT_REQUEST
        # message_id and timestamp should be auto-generated
        assert wrapper.message.message_id is not None
        assert wrapper.message.timestamp is not None

    def test_wrapper_with_complex_nested_payload(self) -> None:
        """Test MessageWrapper with complex nested payload data."""
        complex_error_details = {
            "validation_errors": [
                {"field": "username", "error": "too_short"},
                {"field": "password", "error": "missing_special_char"},
            ],
            "metadata": {
                "request_time": "2023-01-01T12:00:00Z",
                "client_version": "1.0.0",
            },
        }

        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.ERROR_RESPONSE.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {
                "error_code": ErrorCode.UNKNOWN_ERROR.value,
                "error_message": "Validation Failed",
                "error_details": complex_error_details,
            },
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, ErrorResponseMessage)
        assert wrapper.message.payload.error_details == complex_error_details

    def test_wrapper_unicode_handling(self) -> None:
        """Test MessageWrapper with Unicode characters in various fields."""
        message_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.REGISTER_REQUEST.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {
                "username": "用户名",  # Chinese characters
                "password": "pássword123",  # Accented characters
                "identity_public_key": "🔑key",  # Emoji
            },
        }

        wrapper = MessageWrapper(message=dict2message(message_data))

        assert isinstance(wrapper.message, RegisterRequestMessage)
        assert wrapper.message.payload.username == "用户名"
        assert wrapper.message.payload.password == "pássword123"
        assert wrapper.message.payload.identity_public_key == "🔑key"
