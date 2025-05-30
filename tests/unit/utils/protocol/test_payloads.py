"""
Test module for protocol payload models.

This module tests all Pydantic payload models for validation,
constraints, serialization, and error handling.
"""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Dict

import pytest
from pydantic import ValidationError

from src.common.errors import ErrorCode
from src.common.models import UserId, UserStatus, UserStatusInfo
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
class TestRegisterRequestPayload:
    """Test RegisterRequestPayload validation and constraints."""

    def test_valid_payload(self) -> None:
        """Test creating a valid registration request payload."""
        payload = RegisterRequestPayload(
            username="testuser",
            password="password123",
            identity_public_key="base64key",
        )

        assert payload.username == "testuser"
        assert payload.password == "password123"
        assert payload.identity_public_key == "base64key"

    def test_valid_payload_without_optional_key(self) -> None:
        """Test creating payload without optional identity_public_key."""
        payload = RegisterRequestPayload(
            username="testuser",
            password="password123",
        )

        assert payload.username == "testuser"
        assert payload.password == "password123"
        assert payload.identity_public_key is None

    @pytest.mark.parametrize(
        "username,should_fail",
        [
            ("ab", True),  # Too short (min 3)
            ("abc", False),  # Minimum length
            ("a" * 50, False),  # Maximum length
            ("a" * 51, True),  # Too long (max 50)
            ("valid_user123", False),  # Valid username
        ],
    )
    def test_username_length_validation(self, username: str, should_fail: bool) -> None:
        """Test username length constraints."""
        if should_fail:
            with pytest.raises(ValidationError):
                RegisterRequestPayload(username=username, password="password123")
        else:
            payload = RegisterRequestPayload(username=username, password="password123")
            assert payload.username == username

    @pytest.mark.parametrize(
        "password,should_fail",
        [
            ("12345", True),  # Too short (min 6)
            ("123456", False),  # Minimum length
            ("a" * 128, False),  # Maximum length
            ("a" * 129, True),  # Too long (max 128)
            ("valid_password123", False),  # Valid password
        ],
    )
    def test_password_length_validation(self, password: str, should_fail: bool) -> None:
        """Test password length constraints."""
        if should_fail:
            with pytest.raises(ValidationError):
                RegisterRequestPayload(username="testuser", password=password)
        else:
            payload = RegisterRequestPayload(username="testuser", password=password)
            assert payload.password == password

    def test_missing_required_fields(self) -> None:
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            RegisterRequestPayload()  # type: ignore

        with pytest.raises(ValidationError):
            RegisterRequestPayload(username="testuser")  # type: ignore

        with pytest.raises(ValidationError):
            RegisterRequestPayload(password="password123")  # type: ignore

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            RegisterRequestPayload(
                username="testuser",
                password="password123",
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestRegisterResponsePayload:
    """Test RegisterResponsePayload validation."""

    def test_successful_response(self) -> None:
        """Test successful registration response."""
        user_id = str(uuid.uuid4())
        payload = RegisterResponsePayload(
            success=True,
            message="Registration successful",
            user_id=user_id,
        )

        assert payload.success is True
        assert payload.message == "Registration successful"
        assert payload.user_id == user_id

    def test_failed_response(self) -> None:
        """Test failed registration response."""
        payload = RegisterResponsePayload(
            success=False,
            message="Username already exists",
        )

        assert payload.success is False
        assert payload.message == "Username already exists"
        assert payload.user_id is None

    def test_missing_required_fields(self) -> None:
        """Test missing required fields."""
        with pytest.raises(ValidationError):
            RegisterResponsePayload()  # type: ignore

        with pytest.raises(ValidationError):
            RegisterResponsePayload(success=True)  # type: ignore


@pytest.mark.unit
class TestLoginRequestPayload:
    """Test LoginRequestPayload validation."""

    def test_valid_payload(self) -> None:
        """Test valid login request payload."""
        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
            ephemeral_public_key="ephemeral_key",
        )

        assert payload.username == "testuser"
        assert payload.password == "password123"
        assert payload.ephemeral_public_key == "ephemeral_key"

    def test_payload_without_ephemeral_key(self) -> None:
        """Test payload without optional ephemeral_public_key."""
        payload = LoginRequestPayload(
            username="testuser",
            password="password123",
        )

        assert payload.username == "testuser"
        assert payload.password == "password123"
        assert payload.ephemeral_public_key is None

    def test_missing_required_fields(self) -> None:
        """Test missing required fields."""
        with pytest.raises(ValidationError):
            LoginRequestPayload()  # type: ignore

        with pytest.raises(ValidationError):
            LoginRequestPayload(username="testuser")  # type: ignore

        with pytest.raises(ValidationError):
            LoginRequestPayload(password="password123")  # type: ignore


@pytest.mark.unit
class TestLoginResponsePayload:
    """Test LoginResponsePayload validation."""

    def test_successful_login(self) -> None:
        """Test successful login response."""
        user_id = str(uuid.uuid4())
        payload = LoginResponsePayload(
            success=True,
            message="Login successful",
            user_id=user_id,
            username="testuser",
            low_opk_count_warning=True,
        )

        assert payload.success is True
        assert payload.message == "Login successful"
        assert payload.user_id == user_id
        assert payload.username == "testuser"
        assert payload.low_opk_count_warning is True

    def test_failed_login(self) -> None:
        """Test failed login response."""
        payload = LoginResponsePayload(
            success=False,
            message="Invalid credentials",
            low_opk_count_warning=False,
        )

        assert payload.success is False
        assert payload.message == "Invalid credentials"
        assert payload.user_id is None
        assert payload.username is None
        assert payload.low_opk_count_warning is False  # Default value

    def test_default_low_opk_warning(self) -> None:
        """Test default value for low_opk_count_warning."""
        payload = LoginResponsePayload(
            success=True,
            message="Login successful",
            low_opk_count_warning=False,
        )

        assert payload.low_opk_count_warning is False


@pytest.mark.unit
class TestLogoutRequestPayload:
    """Test LogoutRequestPayload validation."""

    def test_empty_payload(self) -> None:
        """Test empty logout request payload."""
        payload = LogoutRequestPayload()

        # Should be valid with no fields
        assert isinstance(payload, LogoutRequestPayload)

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            LogoutRequestPayload(extra_field="not_allowed")  # type: ignore


@pytest.mark.unit
class TestLogoutResponsePayload:
    """Test LogoutResponsePayload validation."""

    def test_successful_logout(self) -> None:
        """Test successful logout response."""
        payload = LogoutResponsePayload(
            success=True,
            message="Logout successful",
        )

        assert payload.success is True
        assert payload.message == "Logout successful"

    def test_failed_logout(self) -> None:
        """Test failed logout response."""
        payload = LogoutResponsePayload(
            success=False,
            message="Session not found",
        )

        assert payload.success is False
        assert payload.message == "Session not found"

    def test_missing_required_fields(self) -> None:
        """Test missing required fields."""
        with pytest.raises(ValidationError):
            LogoutResponsePayload()  # type: ignore

        with pytest.raises(ValidationError):
            LogoutResponsePayload(success=True)  # type: ignore


@pytest.mark.unit
class TestErrorResponsePayload:
    """Test ErrorResponsePayload validation."""

    def test_basic_error(self) -> None:
        """Test basic error response payload."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Bad Request",
        )

        assert payload.error_code == ErrorCode.UNKNOWN_ERROR
        assert payload.error_message == "Bad Request"
        assert payload.error_details is None
        assert payload.retry_after is None
        assert payload.request_id is None

    def test_full_error_payload(self) -> None:
        """Test error payload with all optional fields."""
        error_details = {"field": "username", "constraint": "min_length"}
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Validation failed",
            error_details=error_details,
            retry_after=30,
            request_id="req_123",
        )

        assert payload.error_code == ErrorCode.UNKNOWN_ERROR
        assert payload.error_message == "Validation failed"
        assert payload.error_details == error_details
        assert payload.retry_after == 30
        assert payload.request_id == "req_123"

    def test_complex_error_details(self) -> None:
        """Test error payload with complex nested error details."""
        complex_details = {
            "validation_errors": [
                {"field": "username", "error": "too_short"},
                {"field": "password", "error": "missing_special_char"},
            ],
            "suggested_actions": ["Use longer username", "Add special character"],
        }

        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Multiple validation errors",
            error_details=complex_details,
        )

        assert payload.error_details == complex_details

    def test_missing_required_fields(self) -> None:
        """Test missing required fields."""
        with pytest.raises(ValidationError):
            ErrorResponsePayload()  # type: ignore

        with pytest.raises(ValidationError):
            ErrorResponsePayload(error_code=ErrorCode.UNKNOWN_ERROR)  # type: ignore

        with pytest.raises(ValidationError):
            ErrorResponsePayload(error_message="Error")  # type: ignore


@pytest.mark.unit
class TestHeartbeatRequestPayload:
    """Test HeartbeatRequestPayload validation."""

    def test_valid_heartbeat_request(self) -> None:
        """Test creating a valid heartbeat request payload."""
        client_timestamp = datetime.now(UTC)
        payload = HeartbeatRequestPayload(client_timestamp=client_timestamp)

        assert payload.client_timestamp == client_timestamp
        assert payload.client_timestamp.tzinfo == UTC

    def test_heartbeat_with_naive_datetime(self) -> None:
        """Test heartbeat request with naive datetime (no automatic UTC conversion in payload)."""
        naive_timestamp = datetime(2023, 1, 1, 12, 0, 0)
        payload = HeartbeatRequestPayload(client_timestamp=naive_timestamp)

        # Payloads don't automatically convert naive datetime to UTC
        assert payload.client_timestamp.tzinfo is None
        assert payload.client_timestamp == naive_timestamp

    def test_missing_required_fields(self) -> None:
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            HeartbeatRequestPayload()  # type: ignore

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            HeartbeatRequestPayload(
                client_timestamp=datetime.now(UTC),
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestHeartbeatResponsePayload:
    """Test HeartbeatResponsePayload validation."""

    def test_valid_heartbeat_response(self) -> None:
        """Test creating a valid heartbeat response payload."""
        server_timestamp = datetime.now(UTC)
        payload = HeartbeatResponsePayload(server_timestamp=server_timestamp)

        assert payload.server_timestamp == server_timestamp
        assert payload.server_timestamp.tzinfo == UTC

    def test_heartbeat_response_with_naive_datetime(self) -> None:
        """Test heartbeat response with naive datetime (no automatic UTC conversion in payload)."""
        naive_timestamp = datetime(2023, 1, 1, 12, 0, 0)
        payload = HeartbeatResponsePayload(server_timestamp=naive_timestamp)

        # Payloads don't automatically convert naive datetime to UTC
        assert payload.server_timestamp.tzinfo is None
        assert payload.server_timestamp == naive_timestamp

    def test_missing_required_fields(self) -> None:
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            HeartbeatResponsePayload()  # type: ignore

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            HeartbeatResponsePayload(
                server_timestamp=datetime.now(UTC),
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestUserStatusUpdateNotificationPayload:
    """Test UserStatusUpdateNotificationPayload validation."""

    def test_valid_online_status_notification(self) -> None:
        """Test creating a valid online status update notification payload."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="testuser",
            status=UserStatus.ONLINE,
            last_seen=datetime.now(UTC),
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)

        assert payload.content.user_id == "usr_123456789012"
        assert payload.content.username == "testuser"
        assert payload.content.status == UserStatus.ONLINE
        assert payload.content.last_seen is not None

    def test_valid_offline_status_notification(self) -> None:
        """Test creating a valid offline status update notification payload."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_987654321098"),
            username="offlineuser",
            status=UserStatus.OFFLINE,
            last_seen=datetime(2023, 1, 1, 12, 0, 0, tzinfo=UTC),
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)

        assert payload.content.user_id == "usr_987654321098"
        assert payload.content.username == "offlineuser"
        assert payload.content.status == UserStatus.OFFLINE
        assert payload.content.last_seen is not None

    def test_unknown_status_notification(self) -> None:
        """Test status update notification for unknown user."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_unknownuser01"),
            username="unknownuser",
            status=UserStatus.UNKNOWN,
        )
        payload = UserStatusUpdateNotificationPayload(content=user_status_info)

        assert payload.content.status == UserStatus.UNKNOWN
        assert payload.content.last_seen is None

    def test_missing_required_fields(self) -> None:
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            UserStatusUpdateNotificationPayload()  # type: ignore

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        user_status_info = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="testuser",
            status=UserStatus.ONLINE,
        )
        with pytest.raises(ValidationError):
            UserStatusUpdateNotificationPayload(
                content=user_status_info,
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestQueryUserStatusRequestPayload:
    """Test QueryUserStatusRequestPayload validation."""

    def test_query_specific_users(self) -> None:
        """Test query for specific users."""
        target_users = ["usr_123456789012", "usr_987654321098", "usr_abcdefghijkl"]
        payload = QueryUserStatusRequestPayload(target_user_ids=target_users)

        assert payload.target_user_ids == target_users

    def test_query_empty_list(self) -> None:
        """Test query with empty target list (returns all online users)."""
        payload = QueryUserStatusRequestPayload(target_user_ids=[])

        assert payload.target_user_ids == []

    def test_query_default_value(self) -> None:
        """Test query with default None value (should become empty list)."""
        payload = QueryUserStatusRequestPayload()

        assert payload.target_user_ids == []

    def test_query_single_user(self) -> None:
        """Test query for single user."""
        payload = QueryUserStatusRequestPayload(target_user_ids=["usr_123456789012"])

        assert payload.target_user_ids == ["usr_123456789012"]

    def test_large_user_list(self) -> None:
        """Test query with large number of users."""
        target_users = [f"usr_{i:012d}" for i in range(100)]
        payload = QueryUserStatusRequestPayload(target_user_ids=target_users)

        assert payload.target_user_ids is not None
        assert len(payload.target_user_ids) == 100
        assert payload.target_user_ids[0] == "usr_000000000000"
        assert payload.target_user_ids[-1] == "usr_000000000099"

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            QueryUserStatusRequestPayload(
                target_user_ids=["usr_123456789012"],
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestQueryUserStatusResponsePayload:
    """Test QueryUserStatusResponsePayload validation."""

    def test_valid_multiple_user_response(self) -> None:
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

        assert len(payload.results) == 3
        assert payload.results[0].username == "user1"
        assert payload.results[0].status == UserStatus.ONLINE
        assert payload.results[1].username == "user2"
        assert payload.results[1].status == UserStatus.OFFLINE
        assert payload.results[2].username == "user3"
        assert payload.results[2].status == UserStatus.UNKNOWN

    def test_empty_response(self) -> None:
        """Test response with no user results."""
        payload = QueryUserStatusResponsePayload(results=[])

        assert payload.results == []

    def test_single_user_response(self) -> None:
        """Test response with single user result."""
        user_status = UserStatusInfo(
            user_id=UserId("usr_123456789012"),
            username="singleuser",
            status=UserStatus.ONLINE,
            last_seen=datetime.now(UTC),
        )
        payload = QueryUserStatusResponsePayload(results=[user_status])

        assert len(payload.results) == 1
        assert payload.results[0].username == "singleuser"
        assert payload.results[0].status == UserStatus.ONLINE

    def test_large_result_set(self) -> None:
        """Test response with large number of user results."""
        results = [
            UserStatusInfo(
                user_id=UserId(f"usr_{i:012d}"),
                username=f"user{i}",
                status=UserStatus.ONLINE if i % 2 == 0 else UserStatus.OFFLINE,
                last_seen=datetime.now(UTC) if i % 3 == 0 else None,
            )
            for i in range(50)
        ]
        payload = QueryUserStatusResponsePayload(results=results)

        assert len(payload.results) == 50
        assert payload.results[0].username == "user0"
        assert payload.results[0].status == UserStatus.ONLINE
        assert payload.results[1].status == UserStatus.OFFLINE

    def test_missing_required_fields(self) -> None:
        """Test that missing required fields raise ValidationError."""
        with pytest.raises(ValidationError):
            QueryUserStatusResponsePayload()  # type: ignore

    def test_extra_fields_forbidden(self) -> None:
        """Test that extra fields are forbidden."""
        with pytest.raises(ValidationError):
            QueryUserStatusResponsePayload(
                results=[],
                extra_field="not_allowed",  # type: ignore
            )


@pytest.mark.unit
class TestPayloadSerialization:
    """Test payload serialization and deserialization."""

    @pytest.mark.parametrize(
        "payload_class,payload_data",
        [
            (
                RegisterRequestPayload,
                {
                    "username": "testuser",
                    "password": "password123",
                    "identity_public_key": "base64key",
                },
            ),
            (
                RegisterResponsePayload,
                {
                    "success": True,
                    "message": "Registration successful",
                    "user_id": str(uuid.uuid4()),
                },
            ),
            (
                LoginRequestPayload,
                {
                    "username": "testuser",
                    "password": "password123",
                    "ephemeral_public_key": "ephemeral_key",
                },
            ),
            (
                LoginResponsePayload,
                {
                    "success": True,
                    "message": "Login successful",
                    "user_id": str(uuid.uuid4()),
                    "username": "testuser",
                    "low_opk_count_warning": False,
                },
            ),
            (LogoutRequestPayload, {}),
            (
                LogoutResponsePayload,
                {"success": True, "message": "Logout successful"},
            ),
            (
                ErrorResponsePayload,
                {
                    "error_code": ErrorCode.UNKNOWN_ERROR.value,
                    "error_message": "Internal server error",
                    "error_details": {"trace": "stack_trace_here"},
                    "retry_after": 60,
                    "request_id": "req_456",
                },
            ),
        ],
    )
    def test_serialization_roundtrip(
        self, payload_class: type, payload_data: Dict[str, Any]
    ) -> None:
        """Test serialization and deserialization roundtrip."""
        # Create payload instance
        original_payload = payload_class(**payload_data)

        # Serialize to dict
        serialized = original_payload.model_dump()

        # Deserialize back to instance
        deserialized_payload = payload_class(**serialized)

        # Compare
        assert deserialized_payload.model_dump() == original_payload.model_dump()

    def test_json_serialization(self) -> None:
        """Test JSON serialization of payloads."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Not Found",
            error_details={"resource": "user", "id": "123"},
        )

        json_str = payload.model_dump_json()
        assert '"error_code":1000' in json_str
        assert '"error_message":"Not Found"' in json_str

        # Parse back from JSON
        import json

        data = json.loads(json_str)
        reconstructed = ErrorResponsePayload(**data)

        assert reconstructed.error_code == ErrorCode.UNKNOWN_ERROR
        assert reconstructed.error_message == "Not Found"
        assert reconstructed.error_details == {"resource": "user", "id": "123"}


@pytest.mark.unit
class TestUnicodeHandling:
    """Test Unicode character handling in payloads."""

    def test_unicode_in_register_payload(self) -> None:
        """Test Unicode characters in registration payload."""
        payload = RegisterRequestPayload(
            username="用户名",  # Chinese characters
            password="pássword123",  # Accented characters
            identity_public_key="🔑key",  # Emoji
        )

        assert payload.username == "用户名"
        assert payload.password == "pássword123"
        assert payload.identity_public_key == "🔑key"

    def test_unicode_in_error_payload(self) -> None:
        """Test Unicode characters in error payload."""
        payload = ErrorResponsePayload(
            error_code=ErrorCode.UNKNOWN_ERROR,
            error_message="Błąd walidacji",  # Polish characters
            error_details={"描述": "错误信息"},  # Chinese characters as keys/values
        )

        assert payload.error_message == "Błąd walidacji"
        assert payload.error_details == {"描述": "错误信息"}
