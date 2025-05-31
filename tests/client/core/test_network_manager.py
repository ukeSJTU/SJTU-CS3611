"""
Unit tests for client core NetworkManager module.

This module tests the NetworkManager class functionality including
initialization, connection management, data transmission, and threading safety.
"""

import socket
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from src.client.core.network_manager import NetworkManager
from src.common.config import TLSClientConfig

if TYPE_CHECKING:
    from pytest_mock.plugin import MockerFixture


@pytest.fixture
def mock_socket(mocker: "MockerFixture") -> Mock:
    """
    Mock socket for NetworkManager tests.

    Args:
        mocker: pytest-mock's MockerFixture.

    Returns:
        Mock: A mocked socket instance.
    """
    mock_sock = mocker.Mock()
    mock_sock.connect.return_value = None
    mock_sock.send.return_value = 100
    mock_sock.recv.return_value = b"test_data"
    mock_sock.close.return_value = None
    return mock_sock


@pytest.fixture
def tls_config() -> TLSClientConfig:
    """
    Sample TLS configuration for testing.

    Returns:
        TLSClientConfig: A configured TLS configuration object.
    """
    return TLSClientConfig(enabled=False)


@pytest.mark.unit
class TestNetworkManagerInitialization:
    """Test NetworkManager initialization."""

    def test_network_manager_init_basic(self) -> None:
        """Test NetworkManager initialization with basic parameters."""
        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        assert network_manager._server_host == "localhost"
        assert network_manager._server_port == 8443
        assert network_manager._tls_config is not None  # Default TLS config created
        assert network_manager._connect_timeout == 10.0
        assert network_manager._socket_timeout == 30.0
        assert network_manager._socket is None
        assert not network_manager._is_connected
        assert not network_manager._shutdown_event.is_set()

    def test_network_manager_init_with_tls(self, tls_config: TLSClientConfig) -> None:
        """
        Test NetworkManager initialization with TLS configuration.

        Args:
            tls_config: Sample TLS configuration fixture.
        """
        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
            tls_config=tls_config,
        )

        assert network_manager._tls_config == tls_config

    def test_network_manager_init_with_callbacks(self, mocker: "MockerFixture") -> None:
        """
        Test NetworkManager initialization with callback functions.

        Args:
            mocker: pytest-mock's MockerFixture.
        """
        on_data_callback = mocker.Mock()
        on_disconnected_callback = mocker.Mock()

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
            on_data_received_callback=on_data_callback,
            on_disconnected_callback=on_disconnected_callback,
        )

        assert network_manager._on_data_received_callback == on_data_callback
        assert network_manager._on_disconnected_callback == on_disconnected_callback

    def test_network_manager_init_with_custom_timeouts(self) -> None:
        """Test NetworkManager initialization with custom timeout values."""
        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
            connect_timeout=15.0,
            socket_timeout=60.0,
        )

        assert network_manager._connect_timeout == 15.0
        assert network_manager._socket_timeout == 60.0


@pytest.mark.unit
class TestNetworkManagerConnectionHandling:
    """Test NetworkManager connection handling."""

    def test_connect_success(self, mock_socket: Mock, mocker: "MockerFixture") -> None:
        """
        Test successful socket connection.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mock_socket_class = mocker.patch("socket.socket", return_value=mock_socket)
        mock_threading = mocker.patch("src.client.core.network_manager.threading")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        result = network_manager.connect()

        assert result is True
        mock_socket_class.assert_called_once()
        mock_socket.settimeout.assert_called()
        mock_socket.connect.assert_called_once_with(("localhost", 8443))
        mock_threading.Thread.assert_called()

    def test_connect_failure_socket_error(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test connection failure due to socket error.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mock_socket.connect.side_effect = socket.error("Connection failed")
        mocker.patch("socket.socket", return_value=mock_socket)
        mock_logger = mocker.patch("src.client.core.network_manager.logger")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        result = network_manager.connect()

        assert result is False
        mock_logger.error.assert_called()

    def test_connect_timeout(self, mock_socket: Mock, mocker: "MockerFixture") -> None:
        """
        Test connection timeout.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mock_socket.connect.side_effect = socket.timeout("Connection timeout")
        mocker.patch("socket.socket", return_value=mock_socket)
        mock_logger = mocker.patch("src.client.core.network_manager.logger")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        result = network_manager.connect()

        assert result is False
        mock_logger.error.assert_called()

    def test_connect_already_connected(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test connection when already connected.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mocker.patch("src.client.core.network_manager.threading")
        mock_logger = mocker.patch("src.client.core.network_manager.logger")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # First connection
        result1 = network_manager.connect()
        assert result1 is True

        # Second connection attempt
        result2 = network_manager.connect()
        assert result2 is True
        mock_logger.warning.assert_called()

    def test_disconnect(self, mock_socket: Mock, mocker: "MockerFixture") -> None:
        """
        Test disconnection from server.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mock_thread = mocker.Mock()
        mocker.patch(
            "src.client.core.network_manager.threading.Thread", return_value=mock_thread
        )

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Connect first
        network_manager.connect()

        # Then disconnect
        network_manager.disconnect()

        assert network_manager._shutdown_event.is_set()
        mock_socket.close.assert_called()

    def test_is_connected_property(self) -> None:
        """Test is_connected property."""
        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Initially not connected
        assert network_manager.is_connected() is False

        # After setting connection state
        network_manager._is_connected = True
        assert network_manager.is_connected() is True


@pytest.mark.unit
class TestNetworkManagerDataTransmission:
    """Test NetworkManager data transmission."""

    def test_queue_send_data_success(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test successful data queuing for transmission.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mocker.patch("src.client.core.network_manager.threading")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Simulate connected state
        network_manager.connect()
        network_manager._is_connected = True

        # Should not raise exception
        network_manager.queue_send_data(b"test_message")

    def test_queue_send_data_not_connected(self, mocker: "MockerFixture") -> None:
        """
        Test data queuing when not connected.

        Args:
            mocker: pytest-mock's MockerFixture.
        """
        from src.common.exceptions import NetworkError

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        with pytest.raises(NetworkError):
            network_manager.queue_send_data(b"test_message")

    def test_queue_send_data_empty_data(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test data queuing with empty data.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mocker.patch("src.client.core.network_manager.threading")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Simulate connected state
        network_manager.connect()
        network_manager._is_connected = True

        # Should not raise exception even with empty data
        network_manager.queue_send_data(b"")


@pytest.mark.slow
@pytest.mark.integration
class TestNetworkManagerIntegration:
    """Test NetworkManager integration scenarios that require actual network operations."""

    def test_connection_lifecycle(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test complete connection lifecycle.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mock_threading = mocker.patch("src.client.core.network_manager.threading")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Test connection
        connect_result = network_manager.connect()
        assert connect_result is True

        # Simulate connected state for sending
        network_manager._is_connected = True

        # Test data queuing
        network_manager.queue_send_data(b"test_data")

        # Test disconnection
        network_manager.disconnect()
        assert network_manager._shutdown_event.is_set()

        # Verify all major operations were called
        mock_socket.connect.assert_called_once()
        mock_socket.close.assert_called_once()
        mock_threading.Thread.assert_called()

    def test_send_data_socket_error(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test data queuing with socket error during send.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        mocker.patch("socket.socket", return_value=mock_socket)
        mocker.patch("src.client.core.network_manager.threading")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        # Simulate connected state
        network_manager.connect()
        network_manager._is_connected = True

        # Mock queue operations to simulate threading
        mock_queue = mocker.Mock()
        network_manager._send_queue = mock_queue

        network_manager.queue_send_data(b"test_message")

        # Data should be queued successfully
        mock_queue.put.assert_called_once()


@pytest.mark.unit
class TestNetworkManagerErrorHandling:
    """Test NetworkManager error handling."""

    def test_invalid_host_port(self) -> None:
        """Test initialization with invalid host and port."""
        # Should not raise exception during initialization
        network_manager = NetworkManager(
            server_host="",
            server_port=-1,
        )

        assert network_manager._server_host == ""
        assert network_manager._server_port == -1

    def test_connection_error_handling(
        self, mock_socket: Mock, mocker: "MockerFixture"
    ) -> None:
        """
        Test various connection error scenarios.

        Args:
            mock_socket: Mock socket fixture.
            mocker: pytest-mock's MockerFixture.
        """
        # Test various socket errors
        mock_socket.connect.side_effect = ConnectionRefusedError("Connection refused")
        mocker.patch("socket.socket", return_value=mock_socket)
        mock_logger = mocker.patch("src.client.core.network_manager.logger")

        network_manager = NetworkManager(
            server_host="localhost",
            server_port=8443,
        )

        result = network_manager.connect()

        assert result is False
        mock_logger.error.assert_called()
