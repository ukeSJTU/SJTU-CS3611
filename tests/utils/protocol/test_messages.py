"""
Test module for protocol message envelope models.

This module tests all message envelope classes, including BaseMessageEnvelope
functionality, timestamp handling, auto-generated fields, and message validation.
"""

import json
import uuid
from datetime import UTC, datetime, timezone
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from src.common.errors import ErrorCode
from src.common.models import UserId, UserStatus, UserStatusInfo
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
    QueryUserStatusRequestPayload,
    QueryUserStatusResponsePayload,
    RegisterRequestPayload,
    RegisterResponsePayload,
    UserStatusUpdateNotificationPayload,
)

if TYPE_CHECKING:
    pass


@pytest.mark.unit
class TestBaseMessageEnvelope:
    """Test BaseMessageEnvelope functionality."""

    def test_auto_generated_fields(self) -> None:
        """Test that message_id and timestamp are auto-generated."""
        payload = LoginRequestPayload(username="test", password="password123")
        message = LoginRequestMessage(payload=payload)

        assert message.message_id is not None
        assert isinstance(message.message_id, uuid.UUID)
        assert message.timestamp is not None
        assert isinstance(message.timestamp, datetime)
        assert message.timestamp.tzinfo == UTC

    def test_custom_message_id_and_timestamp(self) -> None:
        """Test providing custom message_id and timestamp."""
        custom_id = uuid.uuid4()
        custom_timestamp = datetime(2023, 1, 1, 12, 0, 0, tzinfo=UTC)
        payload = LoginRequestPayload(username="test", password="password123")

        message = LoginRequestMessage(
            message_id=custom_id,
            timestamp=custom_timestamp,
            payload=payload,
        )

        assert message.message_id == custom_id
        assert message.timestamp == custom_timestamp

    @pytest.mark.parametrize(
        "timestamp_input,expected_tz",
        [
            ("2023-01-01T12:00:00Z", UTC),
            ("2023-01-01T12:00:00+00:00", UTC),
            ("2023-01-01T12:00:00.123456Z", UTC),
            ("2023-01-01T12:00:00.123456+00:00", UTC),
            ("2023-01-01T12:00:00+05:00", UTC),  # Should be converted to UTC
        ],
    )
    def test_timestamp_validation_and_conversion(
        self, timestamp_input: str, expected_tz: timezone
    ) -> None:
        """Test timestamp validation and UTC conversion."""
        payload = LoginRequestPayload(username="test", password="password123")
        message = LoginRequestMessage(timestamp=timestamp_input, payload=payload)  # type: ignore

        assert message.timestamp.tzinfo == expected_tz

    def test_timestamp_validation_invalid_format(self) -> None:
        """Test that invalid timestamp format raises ValidationError."""
        payload = LoginRequestPayload(username="test", password="password123")

        with pytest.raises(ValidationError):
            LoginRequestMessage(timestamp="invalid_timestamp", payload=payload)  # type: ignore

    def test_optional_fields(self) -> None:
        """Test optional fields (token, correlation_id)."""
        payload = LoginRequestPayload(username="test", password="password123")
        correlation_id = uuid.uuid4()

        message = LoginRequestMessage(
            token="auth_token_123",
            correlation_id=correlation_id,
            payload=payload,
        )

        assert message.token == "auth_token_123"
        assert message.correlation_id == correlation_id

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        payload = LoginRequestPayload(username="test", password="password123")

        with pytest.raises(ValidationError):
            LoginRequestMessage(
                payload=payload,
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestRegisterRequestMessage:
    """Test RegisterRequestMessage functionality."""

    def test_valid_message_creation(self) -> None:
        """Test creating a valid register request message."""
        payload = RegisterRequestPayload(
            username="testuser",
            password="password123",
            identity_public_key="base64key",
        )
        message = RegisterRequestMessage(payload=payload)

        assert message.type == MessageType.REGISTER_REQUEST
        assert isinstance(message.payload, RegisterRequestPayload)
        assert message.payload.username == "testuser"

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        payload = RegisterRequestPayload(username="test", password="password123")
        message = RegisterRequestMessage(payload=payload)

        # The type should be fixed and not modifiable
        assert message.type == MessageType.REGISTER_REQUEST


@pytest.mark.unit
class TestRegisterResponseMessage:
    """Test RegisterResponseMessage functionality."""

    def test_successful_response(self) -> None:
        """Test successful registration response message."""
        user_id = str(uuid.uuid4())
        payload = RegisterResponsePayload(
            success=True,
            message="Registration successful",
            user_id=user_id,
        )
        message = RegisterResponseMessage(payload=payload)

        assert message.type == MessageType.REGISTER_RESPONSE
        assert message.payload.success is True
        assert message.payload.user_id == user_id

    def test_failed_response(self) -> None:
        """Test failed registration response message."""
        payload = RegisterResponsePayload(
            success=False,
            message="Username already exists",
        )
        message = RegisterResponseMessage(payload=payload)

        assert message.type == MessageType.REGISTER_RESPONSE
        assert message.payload.success is False
        assert message.payload.user_id is None


@pytest.mark.unit
class TestLoginRequestMessage:
    """Test LoginRequestMessage functionality."""

    def test_basic_login_request(self) -> None:
        """Test basic login request message."""
        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
        )
        message = LoginRequestMessage(payload=payload)

        assert message.type == MessageType.LOGIN_REQUEST
        assert message.payload.username == "testuser"
        assert message.payload.ephemeral_public_key is None

    def test_login_request_with_ephemeral_key(self) -> None:
        """Test login request with ephemeral public key."""
        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
            ephemeral_public_key="ephemeral_key",
        )
        message = LoginRequestMessage(payload=payload)

        assert message.payload.ephemeral_public_key == "ephemeral_key"


@pytest.mark.unit
class TestLoginResponseMessage:
    """Test LoginResponseMessage functionality."""

    def test_successful_login_response(self) -> None:
        """Test successful login response message."""
        user_id = str(uuid.uuid4())
        payload = LoginResponsePayload(
            success=True,
            message="Login successful",
            user_id=user_id,
            username="testuser",
            low_opk_count_warning=True,
        )
        message = LoginResponseMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.type == MessageType.LOGIN_RESPONSE
        assert message.token == "session_token_123"
        assert message.payload.success is True
        assert message.payload.low_opk_count_warning is True

    def test_failed_login_response(self) -> None:
        """Test failed login response message."""
        payload = LoginResponsePayload(
            success=False,
            message="Invalid credentials",
            low_opk_count_warning=False,
        )
        message = LoginResponseMessage(payload=payload)

        assert message.type == MessageType.LOGIN_RESPONSE
        assert message.token is None
        assert message.payload.success is False


@pytest.mark.unit
class TestLogoutRequestMessage:
    """Test LogoutRequestMessage functionality."""

    def test_logout_request(self) -> None:
        """Test logout request message."""
        payload = LogoutRequestPayload()
        message = LogoutRequestMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.type == MessageType.LOGOUT_REQUEST
        assert message.token == "session_token_123"
        assert isinstance(message.payload, LogoutRequestPayload)


@pytest.mark.unit
class TestLogoutResponseMessage:
    """Test LogoutResponseMessage functionality."""

    def test_successful_logout_response(self) -> None:
        """Test successful logout response message."""
        payload = LogoutResponsePayload(
            success=True,
            message="Logout successful",
        )
        message = LogoutResponseMessage(payload=payload)

        assert message.type == MessageType.LOGOUT_RESPONSE
        assert message.payload.success is True

    def test_failed_logout_response(self) -> None:
        """Test failed logout response message."""
        payload = LogoutResponsePayload(
            success=False,
            message="Session not found",
        )
        message = LogoutResponseMessage(payload=payload)

        assert message.type == MessageType.LOGOUT_RESPONSE
        assert message.payload.success is False


@pytest.mark.unit
class TestErrorResponseMessage:
    """Test ErrorResponseMessage functionality."""

    def test_basic_error_response(self) -> None:
        """Test basic error response message."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Bad Request",
        )
        message = ErrorResponseMessage(payload=payload)

        assert message.type == MessageType.ERROR_RESPONSE
        assert message.payload.error_code == ErrorCode.UNKNOWN_ERROR
        assert message.payload.error_message == "Bad Request"

    def test_detailed_error_response(self) -> None:
        """Test error response with all optional fields."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Validation failed",
            error_details={"field": "username", "constraint": "min_length"},
            retry_after=30,
            request_id="req_123",
        )
        correlation_id = uuid.uuid4()
        message = ErrorResponseMessage(
            correlation_id=correlation_id,
            payload=payload,
        )

        assert message.correlation_id == correlation_id
        assert message.payload.retry_after == 30
        assert message.payload.request_id == "req_123"


@pytest.mark.unit
class TestMessageSerialization:
    """Test message serialization and deserialization."""

    def test_json_serialization(self) -> None:
        """Test JSON serialization of messages."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Not Found",
            error_details={"resource": "user"},
        )
        message = ErrorResponseMessage(payload=payload)

        json_str = message.model_dump_json()

        # Parse back from JSON
        data = json.loads(json_str)
        reconstructed = ErrorResponseMessage(**data)

        assert reconstructed.type == MessageType.ERROR_RESPONSE
        assert reconstructed.payload.error_code == ErrorCode.UNKNOWN_ERROR
        assert reconstructed.payload.error_message == "Not Found"

    def test_message_with_all_optional_fields(self) -> None:
        """Test message serialization with all optional fields set."""
        correlation_id = uuid.uuid4()
        custom_timestamp = datetime(2023, 1, 1, 12, 0, 0, tzinfo=UTC)

        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
            ephemeral_public_key="ephemeral_key",
        )
        message = LoginRequestMessage(
            message_id=uuid.uuid4(),
            timestamp=custom_timestamp,
            token="auth_token_123",
            correlation_id=correlation_id,
            payload=payload,
        )

        serialized = message.model_dump()

        assert serialized["token"] == "auth_token_123"
        assert serialized["correlation_id"] == str(correlation_id)
        assert serialized["timestamp"] == custom_timestamp.isoformat()


@pytest.mark.unit
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_message_with_unicode_in_payload(self) -> None:
        """Test message with Unicode characters in payload."""
        payload = RegisterRequestPayload(
            username="用户名",  # Chinese characters
            password="pássword123",  # Accented characters
            identity_public_key="🔑key",  # Emoji
        )
        message = RegisterRequestMessage(payload=payload)

        # Should serialize and deserialize properly
        json_str = message.model_dump_json()
        data = json.loads(json_str)
        reconstructed = RegisterRequestMessage(**data)

        assert reconstructed.payload.username == "用户名"
        assert reconstructed.payload.password == "pássword123"
        assert reconstructed.payload.identity_public_key == "🔑key"

    def test_message_with_large_payload(self) -> None:
        """Test message with large payload data."""
        large_error_details = {
            "errors": [f"Error {i}" for i in range(1000)],
            "large_data": "x" * 10000,
        }

        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Large error response",
            error_details=large_error_details,
        )
        message = ErrorResponseMessage(payload=payload)

        # Should handle large payloads
        serialized = message.model_dump()
        assert len(serialized["payload"]["error_details"]["errors"]) == 1000
        assert len(serialized["payload"]["error_details"]["large_data"]) == 10000

    def test_message_timestamp_precision(self) -> None:
        """Test timestamp precision handling."""
        precise_timestamp = datetime(2023, 1, 1, 12, 0, 0, 123456, tzinfo=UTC)

        payload = LoginRequestPayload(username="test", password="password123")
        message = LoginRequestMessage(timestamp=precise_timestamp, payload=payload)

        # Should preserve microsecond precision
        assert message.timestamp.microsecond == 123456

        # Should serialize and deserialize with precision
        json_str = message.model_dump_json()
        data = json.loads(json_str)
        reconstructed = LoginRequestMessage(**data)

        assert reconstructed.timestamp.microsecond == 123456


@pytest.mark.unit
class TestHeartbeatRequestMessage:
    """Test HeartbeatRequestMessage functionality."""

    def test_valid_heartbeat_request(self) -> None:
        """Test creating a valid heartbeat request message."""
        client_timestamp = datetime.now(UTC)
        payload = HeartbeatRequestPayload(client_timestamp=client_timestamp)
        message = HeartbeatRequestMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.type == MessageType.HEARTBEAT_REQUEST
        assert isinstance(message.payload, HeartbeatRequestPayload)
        assert message.payload.client_timestamp == client_timestamp
        assert message.token == "session_token_123"

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        payload = HeartbeatRequestPayload(client_timestamp=datetime.now(UTC))
        message = HeartbeatRequestMessage(payload=payload)

        assert message.type == MessageType.HEARTBEAT_REQUEST


@pytest.mark.unit
class TestHeartbeatResponseMessage:
    """Test HeartbeatResponseMessage functionality."""

    def test_valid_heartbeat_response(self) -> None:
        """Test creating a valid heartbeat response message."""
        server_timestamp = datetime.now(UTC)
        payload = HeartbeatResponsePayload(server_timestamp=server_timestamp)
        correlation_id = uuid.uuid4()

        message = HeartbeatResponseMessage(
            correlation_id=correlation_id,
            payload=payload,
        )

        assert message.type == MessageType.HEARTBEAT_RESPONSE
        assert isinstance(message.payload, HeartbeatResponsePayload)
        assert message.payload.server_timestamp == server_timestamp
        assert message.correlation_id == correlation_id

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        payload = HeartbeatResponsePayload(server_timestamp=datetime.now(UTC))
        message = HeartbeatResponseMessage(payload=payload)

        assert message.type == MessageType.HEARTBEAT_RESPONSE


@pytest.mark.unit
class TestUserStatusUpdateNotificationMessage:
    """Test UserStatusUpdateNotificationMessage functionality."""

    def test_valid_status_update_notification(self) -> None:
        """Test creating a valid user status update notification message."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="testuser",
            status=UserStatus.ONLINE,
            last_seen=datetime.now(UTC),
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)
        message = UserStatusUpdateNotificationMessage(payload=payload)

        assert message.type == MessageType.USER_STATUS_UPDATE_NOTIFICATION
        assert isinstance(message.payload, UserStatusUpdateNotificationPayload)
        assert message.payload.content.user_id == "usr_123456789012"
        assert message.payload.content.username == "testuser"
        assert message.payload.content.status == UserStatus.ONLINE

    def test_offline_status_notification(self) -> None:
        """Test status update notification for offline user."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_987654321098"),
            username="offlineuser",
            status=UserStatus.OFFLINE,
            last_seen=datetime(2023, 1, 1, 12, 0, 0, tzinfo=UTC),
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)
        message = UserStatusUpdateNotificationMessage(payload=payload)

        assert message.payload.content.status == UserStatus.OFFLINE
        assert message.payload.content.last_seen is not None

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="testuser",
            status=UserStatus.ONLINE,
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)
        message = UserStatusUpdateNotificationMessage(payload=payload)

        assert message.type == MessageType.USER_STATUS_UPDATE_NOTIFICATION


@pytest.mark.unit
class TestQueryUserStatusRequestMessage:
    """Test QueryUserStatusRequestMessage functionality."""

    def test_query_specific_users(self) -> None:
        """Test querying status for specific users."""
        target_users = ["usr_123456789012", "usr_987654321098", "usr_abcdefghijkl"]
        payload = QueryUserStatusRequestPayload(target_user_ids=target_users)
        message = QueryUserStatusRequestMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.type == MessageType.QUERY_USER_STATUS_REQUEST
        assert isinstance(message.payload, QueryUserStatusRequestPayload)
        assert message.payload.target_user_ids == target_users
        assert message.token == "session_token_123"

    def test_query_all_users_empty_list(self) -> None:
        """Test querying all users with empty target list."""
        payload = QueryUserStatusRequestPayload(target_user_ids=[])
        message = QueryUserStatusRequestMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.payload.target_user_ids == []

    def test_query_all_users_default(self) -> None:
        """Test querying all users with default None value."""
        payload = QueryUserStatusRequestPayload()
        message = QueryUserStatusRequestMessage(
            token="session_token_123",
            payload=payload,
        )

        assert message.payload.target_user_ids == []

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        payload = QueryUserStatusRequestPayload(target_user_ids=["usr_123456789012"])
        message = QueryUserStatusRequestMessage(payload=payload)

        assert message.type == MessageType.QUERY_USER_STATUS_REQUEST


@pytest.mark.unit
class TestQueryUserStatusResponseMessage:
    """Test QueryUserStatusResponseMessage functionality."""

    def test_valid_status_response_multiple_users(self) -> None:
        """Test response with multiple user status results."""
        results = [
            UserStatusInfo(
                user_id=UserId("usr_123456789012"),
                username="user1",
                status=UserStatus.ONLINE,
                last_seen=datetime.now(UTC),
            ),
            UserStatusInfo(
                user_id=UserId("usr_987654321098"),
                username="user2",
                status=UserStatus.OFFLINE,
                last_seen=datetime(2023, 1, 1, 12, 0, 0, tzinfo=UTC),
            ),
            UserStatusInfo(
                user_id=UserId("usr_abcdefghijkl"),
                username="user3",
                status=UserStatus.UNKNOWN,
            ),
        ]
        payload = QueryUserStatusResponsePayload(results=results)
        correlation_id = uuid.uuid4()

        message = QueryUserStatusResponseMessage(
            correlation_id=correlation_id,
            payload=payload,
        )

        assert message.type == MessageType.QUERY_USER_STATUS_RESPONSE
        assert isinstance(message.payload, QueryUserStatusResponsePayload)
        assert len(message.payload.results) == 3
        assert message.payload.results[0].status == UserStatus.ONLINE
        assert message.payload.results[1].status == UserStatus.OFFLINE
        assert message.payload.results[2].status == UserStatus.UNKNOWN
        assert message.correlation_id == correlation_id

    def test_empty_status_response(self) -> None:
        """Test response with no user results."""
        payload = QueryUserStatusResponsePayload(results=[])
        message = QueryUserStatusResponseMessage(payload=payload)

        assert message.payload.results == []

    def test_single_user_status_response(self) -> None:
        """Test response with single user status result."""
        user_status = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="singleuser",
            status=UserStatus.ONLINE,
            last_seen=datetime.now(UTC),
        )
        payload = QueryUserStatusResponsePayload(results=[user_status])
        message = QueryUserStatusResponseMessage(payload=payload)

        assert len(message.payload.results) == 1
        assert message.payload.results[0].username == "singleuser"

    def test_type_field_is_literal(self) -> None:
        """Test that type field is correctly set as literal."""
        payload = QueryUserStatusResponsePayload(results=[])
        message = QueryUserStatusResponseMessage(payload=payload)

        assert message.type == MessageType.QUERY_USER_STATUS_RESPONSE
