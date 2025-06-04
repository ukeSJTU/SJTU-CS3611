from abc import ABC
from unittest.mock import AsyncMock

import pytest

from src.server.communication import ClientCommunicator, IClientCommunicator


class TestIClientCommunicator:
    """Test IClientCommunicator interface"""

    @pytest.mark.unit
    def test_is_abstract_base_class(self):
        """Test that IClientCommunicator is an abstract base class"""
        assert issubclass(IClientCommunicator, ABC)

    @pytest.mark.unit
    def test_cannot_instantiate_interface_directly(self):
        """Test that the interface cannot be instantiated directly"""
        with pytest.raises(TypeError):
            IClientCommunicator()  # type: ignore This is intentional

    @pytest.mark.unit
    def test_send_response_is_abstract_method(self):
        """Test that send_response is an abstract method"""
        assert hasattr(IClientCommunicator, "send_response")
        assert getattr(IClientCommunicator.send_response, "__isabstractmethod__", False)


class TestClientCommunicatorInit:
    """Test ClientCommunicator initialization"""

    @pytest.mark.unit
    def test_init_with_valid_functions(self):
        """Test initialization with valid functions"""
        send_to_current = AsyncMock()
        send_to_listed = AsyncMock()

        communicator = ClientCommunicator(
            send_to_current_client_func=send_to_current,
            send_to_listed_users_func=send_to_listed,
        )

        assert communicator._send_to_current_client_func == send_to_current
        assert communicator._send_to_listed_users_func == send_to_listed
