"""
Test module for protocol union types.

This module tests the discriminated union functionality, including
MessageWrapper parsing and type discrimination based on the 'type' field.
"""

import json
import uuid
from datetime import UTC

import pytest
from pydantic import ValidationError

from src.utils.protocol.enums import MessageType
from src.utils.protocol.messages import (
    ErrorResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    RegisterRequestMessage,
    RegisterResponseMessage,
)
from src.utils.protocol.payloads import (
    ErrorResponsePayload,
    LoginRequestPayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    LogoutResponsePayload,
    RegisterRequestPayload,
    RegisterResponsePayload,
)
from src.utils.protocol.unions import AnyMessage, MessageWrapper
from src.utils.protocol.utils import dict2message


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
                MessageType.ERROR_RESPONSE,
                ErrorResponseMessage,
                {
                    "error_code": 400,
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
                    # TODO: see if we need a fixture to generate a valid identity_public_key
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
                    # TODO: see if we need a fixture to generate a valid ephemeral_public_key
                    # ephemeral_public_key="ephemeral_key",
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
                payload=ErrorResponsePayload(error_code=500, error_message="Error")
            ),
        ]

        # Verify each message is a valid AnyMessage type
        for message in messages:
            # This should not raise a type error
            any_message: AnyMessage = message
            assert isinstance(any_message, type(message))

    def test_any_message_serialization_roundtrip(self) -> None:
        """Test that AnyMessage types can be serialized and deserialized."""
        original_message = LoginRequestMessage(
            payload=LoginRequestPayload(username="testuser", password="password123")
        )

        # Serialize to dict
        message_dict = original_message.model_dump()

        # Parse back through MessageWrapper
        wrapper = MessageWrapper(message=dict2message(message_dict))
        parsed_message = wrapper.message

        assert isinstance(parsed_message, LoginRequestMessage)
        assert parsed_message.type == original_message.type
        assert parsed_message.payload.username == original_message.payload.username
        assert parsed_message.payload.password == original_message.payload.password

    def test_any_message_json_roundtrip(self) -> None:
        """Test AnyMessage JSON serialization roundtrip."""
        original_message = ErrorResponseMessage(
            payload=ErrorResponsePayload(
                error_code=404,
                error_message="Not Found",
                error_details={"resource": "user"},
                retry_after=60,
                request_id="req_456",
            )
        )

        # Serialize to JSON
        json_str = original_message.model_dump_json()

        # Parse JSON back to dict
        message_dict = json.loads(json_str)

        # Parse back through MessageWrapper
        wrapper = MessageWrapper(message=message_dict)
        parsed_message = wrapper.message

        assert isinstance(parsed_message, ErrorResponseMessage)
        assert parsed_message.payload.error_code == 404
        assert parsed_message.payload.error_message == "Not Found"
        assert parsed_message.payload.error_details == {"resource": "user"}
        assert parsed_message.payload.retry_after == 60
        assert parsed_message.payload.request_id == "req_456"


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
                "error_code": 422,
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
