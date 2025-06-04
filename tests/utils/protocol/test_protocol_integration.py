"""
Integration tests for the protocol module.

This module tests the integration between different protocol components:
- Messages + Payloads + Utils + Unions working together
- End-to-end serialization/deserialization workflows
- Cross-component data flow and compatibility
"""

import json
import uuid
from typing import Any, Dict

import pytest
from pydantic import ValidationError

from src.common.errors import ErrorCode
from src.utils.protocol import (
    AnyMessage,
    ErrorResponseMessage,
    ErrorResponsePayload,
    LoginRequestMessage,
    LoginRequestPayload,
    LoginResponseMessage,
    LoginResponsePayload,
    LogoutRequestMessage,
    LogoutRequestPayload,
    LogoutResponseMessage,
    LogoutResponsePayload,
    MessageType,
    RegisterRequestMessage,
    RegisterRequestPayload,
    RegisterResponseMessage,
    RegisterResponsePayload,
    dict2message,
    json2message,
    message2dict,
    message2json,
    process_incoming_json_string,
)
from src.utils.protocol.unions import MessageWrapper


@pytest.mark.integration
class TestFullProtocolWorkflow:
    """Test complete protocol workflows from JSON to parsed messages and back."""

    @pytest.mark.parametrize(
        "message_type,payload_data",
        [
            (
                MessageType.REGISTER_REQUEST,
                {
                    "username": "testuser",
                    "password": "password123",
                    "identity_public_key": "base64key",
                },
            ),
            (
                MessageType.REGISTER_RESPONSE,
                {
                    "success": True,
                    "message": "Registration successful",
                    "user_id": str(uuid.uuid4()),
                },
            ),
            (
                MessageType.LOGIN_REQUEST,
                {
                    "username": "testuser",
                    "password": "password123",
                    "ephemeral_public_key": "ephemeral_key",
                },
            ),
            (
                MessageType.LOGIN_RESPONSE,
                {
                    "success": True,
                    "message": "Login successful",
                    "user_id": str(uuid.uuid4()),
                    "username": "testuser",
                    "low_opk_count_warning": False,
                },
            ),
            (MessageType.LOGOUT_REQUEST, {}),
            (
                MessageType.LOGOUT_RESPONSE,
                {"success": True, "message": "Logout successful"},
            ),
            (
                MessageType.ERROR_RESPONSE,
                {
                    "error_code": 1000,
                    "error_message": "Internal server error",
                    "error_details": {"trace": "stack_trace_here"},
                    "retry_after": 60,
                    "request_id": "req_456",
                },
            ),
        ],
    )
    def test_json_to_message_to_json_roundtrip(
        self, message_type: MessageType, payload_data: Dict[str, Any]
    ) -> None:
        """Test full JSON -> message -> JSON roundtrip through all protocol components."""
        # Create original JSON data
        original_data = {
            "message_id": str(uuid.uuid4()),
            "type": message_type.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "token": "auth_token_123",
            "correlation_id": str(uuid.uuid4()),
            "payload": payload_data,
        }
        original_json = json.dumps(original_data)

        # JSON -> Message (uses utils + unions + messages + payloads)
        parsed_message = json2message(original_json)

        # Message -> JSON (uses utils + messages + payloads)
        result_json = message2json(parsed_message)
        result_data = json.loads(result_json)

        # Verify roundtrip preserved essential data
        assert result_data["type"] == original_data["type"]
        assert result_data["message_id"] == original_data["message_id"]
        assert result_data["token"] == original_data["token"]
        assert result_data["correlation_id"] == original_data["correlation_id"]
        assert result_data["payload"] == original_data["payload"]

    def test_dict_to_message_to_dict_roundtrip(self) -> None:
        """Test dict -> message -> dict roundtrip preserves data."""
        original_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.ERROR_RESPONSE.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {
                "error_code": ErrorCode.UNKNOWN_ERROR.value,
                "error_message": "Validation failed",
                "error_details": {"field": "username", "constraint": "min_length"},
                "retry_after": 30,
                "request_id": "req_123",
            },
        }

        # Dict -> Message -> Dict (through utils + unions + messages + payloads)
        message = dict2message(original_data)
        result_data = message2dict(message)

        # Verify roundtrip preserved data
        assert result_data["type"] == original_data["type"]
        assert result_data["message_id"] == original_data["message_id"]
        assert result_data["payload"] == original_data["payload"]

    def test_message_wrapper_integration_with_utils(self) -> None:
        """Test MessageWrapper working with utility functions."""
        # Create message using standard workflow
        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
            ephemeral_public_key="ephemeral_key",
        )
        original_message = LoginRequestMessage(payload=payload)

        # Convert to dict using utils
        message_dict = message2dict(original_message)

        # Parse through MessageWrapper (uses unions)
        wrapper = MessageWrapper(message=dict2message(message_dict))
        parsed_message = wrapper.message

        # Verify integration worked correctly
        assert isinstance(parsed_message, LoginRequestMessage)
        assert parsed_message.type == original_message.type
        assert parsed_message.payload.username == original_message.payload.username
        assert parsed_message.payload.password == original_message.payload.password
        assert (
            parsed_message.payload.ephemeral_public_key
            == original_message.payload.ephemeral_public_key
        )

    def test_process_incoming_json_string_integration(self) -> None:
        """Test the high-level process_incoming_json_string function."""
        json_str = json.dumps(
            {
                "type": MessageType.REGISTER_RESPONSE.value,
                "payload": {
                    "success": True,
                    "message": "Registration successful",
                    "user_id": str(uuid.uuid4()),
                },
            }
        )

        # This function integrates json2message with error handling
        message = process_incoming_json_string(json_str)

        assert isinstance(message, RegisterResponseMessage)
        assert message.payload.success is True
        assert message.payload.user_id is not None

    def test_process_incoming_json_string_error_handling(self) -> None:
        """Test error handling in process_incoming_json_string."""
        # Test invalid JSON
        with pytest.raises(Exception):
            process_incoming_json_string('{"type": "INVALID", "payload":')

        # Test invalid message format
        with pytest.raises(Exception):
            process_incoming_json_string('{"type": "UNKNOWN_TYPE", "payload": {}}')


@pytest.mark.integration
class TestCrossComponentCompatibility:
    """Test compatibility between different protocol components."""

    def test_any_message_type_with_all_message_classes(self) -> None:
        """Test that AnyMessage union works with all message types."""
        # Create instances of all message types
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
                payload=LoginRequestPayload(username="test", password="pass123")
            ),
            LoginResponseMessage(
                payload=LoginResponsePayload(
                    success=True, message="Success", low_opk_count_warning=False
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

        # Test each message can be treated as AnyMessage and serialized
        for message in messages:
            any_message: AnyMessage = message

            # Test utils functions work with AnyMessage
            json_str = message2json(any_message)
            dict_data = message2dict(any_message)

            # Test they can be parsed back
            parsed_from_json = json2message(json_str)
            parsed_from_dict = dict2message(dict_data)

            assert type(parsed_from_json) is type(message)
            assert type(parsed_from_dict) is type(message)

    def test_message_wrapper_with_utils_functions(self) -> None:
        """Test MessageWrapper discriminator works with all utils functions."""
        test_cases = [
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
                MessageType.ERROR_RESPONSE,
                ErrorResponseMessage,
                {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "Not Found",
                    "error_details": {"resource": "user"},
                },
            ),
        ]

        for message_type, message_class, payload_data in test_cases:
            # Create message data
            message_data = {
                "message_id": str(uuid.uuid4()),
                "type": message_type.value,
                "timestamp": "2023-01-01T12:00:00Z",
                "payload": payload_data,
            }

            # Test dict2message -> MessageWrapper workflow
            parsed_message = dict2message(message_data)
            wrapper = MessageWrapper(message=parsed_message)

            assert isinstance(wrapper.message, message_class)
            assert wrapper.message.type == message_type

    def test_complex_nested_data_through_full_stack(self) -> None:
        """Test complex nested payload data through the entire protocol stack."""
        complex_error_details = {
            "validation_errors": [
                {"field": "username", "error": "too_short", "min_length": 3},
                {"field": "password", "error": "missing_special_char"},
            ],
            "suggested_actions": ["Use longer username", "Add special character"],
            "metadata": {
                "request_time": "2023-01-01T12:00:00Z",
                "client_version": "1.0.0",
                "nested_data": {"level1": {"level2": {"level3": "deep_value"}}},
            },
        }

        original_data = {
            "message_id": str(uuid.uuid4()),
            "type": MessageType.ERROR_RESPONSE.value,
            "timestamp": "2023-01-01T12:00:00Z",
            "payload": {
                "error_code": ErrorCode.UNKNOWN_ERROR.value,
                "error_message": "Complex validation failed",
                "error_details": complex_error_details,
                "retry_after": 30,
                "request_id": "req_complex_123",
            },
        }

        # Test full workflow: JSON -> utils -> unions -> messages -> payloads -> back
        json_str = json.dumps(original_data)

        # Parse with json2message (utils + unions + messages + payloads)
        message = json2message(json_str)
        assert isinstance(message, ErrorResponseMessage)

        # Verify complex nested data preserved
        assert message.payload.error_details == complex_error_details

        # Convert back through full stack
        result_dict = message2dict(message)
        assert result_dict["payload"]["error_details"] == complex_error_details

        # Test through MessageWrapper as well
        wrapper = MessageWrapper(message=dict2message(result_dict))
        assert isinstance(wrapper.message, ErrorResponseMessage)
        assert wrapper.message.payload.error_details == complex_error_details


@pytest.mark.integration
class TestEndToEndScenarios:
    """Test realistic end-to-end protocol scenarios."""

    def test_authentication_flow_messages(self) -> None:
        """Test a complete authentication flow with multiple message types."""
        # 1. Registration request
        register_request_json = json.dumps(
            {
                "type": MessageType.REGISTER_REQUEST.value,
                "payload": {
                    "username": "newuser",
                    "password": "securepass123",
                    "identity_public_key": "user_identity_key",
                },
            }
        )

        register_request = json2message(register_request_json)
        assert isinstance(register_request, RegisterRequestMessage)

        # 2. Registration response
        register_response = RegisterResponseMessage(
            correlation_id=register_request.message_id,
            payload=RegisterResponsePayload(
                success=True,
                message="Registration successful",
                user_id=str(uuid.uuid4()),
            ),
        )

        register_response_json = message2json(register_response)
        register_response_parsed = json2message(register_response_json)
        assert register_response_parsed.correlation_id == register_request.message_id

        # 3. Login request
        login_request = LoginRequestMessage(
            payload=LoginRequestPayload(
                username="newuser",
                password="securepass123",
                ephemeral_public_key="ephemeral_login_key",
            ),
        )

        login_dict = message2dict(login_request)
        login_parsed = dict2message(login_dict)
        assert isinstance(login_parsed, LoginRequestMessage)

        # 4. Login response with session token
        login_response = LoginResponseMessage(
            token="session_token_abc123",
            correlation_id=login_request.message_id,
            payload=LoginResponsePayload(
                success=True,
                message="Login successful",
                user_id=register_response.payload.user_id,
                username="newuser",
                low_opk_count_warning=True,
            ),
        )

        # Test full serialization workflow
        login_response_json = message2json(login_response)
        login_response_parsed = json2message(login_response_json)

        assert login_response_parsed.token == "session_token_abc123"
        assert isinstance(login_response_parsed, LoginResponseMessage)
        assert login_response_parsed.payload.low_opk_count_warning is True

    def test_error_handling_across_components(self) -> None:
        """Test error handling integration across all components."""
        # Test invalid JSON through process_incoming_json_string
        with pytest.raises(Exception):
            process_incoming_json_string('{"invalid": json}')

        # Test invalid message type through MessageWrapper
        with pytest.raises(ValidationError):
            MessageWrapper(
                message=dict2message(
                    {
                        "type": "INVALID_MESSAGE_TYPE",
                        "payload": {},
                    }
                )
            )

        # Test type/payload mismatch through full stack
        invalid_data = {
            "type": MessageType.LOGIN_REQUEST.value,
            "payload": {
                "success": True,  # This is a response payload, not request
                "message": "Wrong payload type",
            },
        }

        with pytest.raises(ValidationError):
            json2message(json.dumps(invalid_data))
