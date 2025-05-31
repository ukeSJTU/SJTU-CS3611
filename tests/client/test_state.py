"""
Unit tests for client ApplicationState module.

This module tests the ApplicationState class for proper initialization,
thread safety, and state management functionality.
"""

import threading
import time

import pytest

from src.client.state import ApplicationState


@pytest.mark.unit
class TestApplicationState:
    """Test ApplicationState functionality."""

    def test_application_state_init(self, app_state: ApplicationState) -> None:
        """
        Test ApplicationState initialization with default values.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        assert not app_state.is_authenticated()
        assert app_state._user_id is None
        assert app_state._username is None
        assert app_state._auth_token is None
        assert app_state._authenticated is False
        assert isinstance(app_state._lock, type(threading.RLock()))

    def test_is_authenticated_default(self, app_state: ApplicationState) -> None:
        """
        Test default authentication state is False.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        assert app_state.is_authenticated() is False

    def test_str_representation(self, app_state: ApplicationState) -> None:
        """
        Test string representation of ApplicationState.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        str_repr = str(app_state)
        assert "ApplicationState(" in str_repr
        assert "authenticated=False" in str_repr
        assert "user_id=None" in str_repr
        assert "username=None" in str_repr
        assert "auth_token=None" in str_repr

    def test_repr_representation(self, app_state: ApplicationState) -> None:
        """
        Test repr representation of ApplicationState.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        repr_str = repr(app_state)
        assert repr_str == str(app_state)


@pytest.mark.integration
class TestApplicationStateThreadSafety:
    """Test ApplicationState thread safety."""

    def test_thread_safety_concurrent_access(self, app_state: ApplicationState) -> None:
        """
        Test thread safety with concurrent access to authentication state.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        results = []

        def check_auth_state() -> None:
            """Check authentication state multiple times."""
            for _ in range(100):
                result = app_state.is_authenticated()
                results.append(result)
                time.sleep(0.001)  # Small delay to encourage race conditions

        # Create multiple threads accessing the same state
        threads = []
        for _ in range(5):
            thread = threading.Thread(target=check_auth_state)
            threads.append(thread)

        # Start all threads
        for thread in threads:
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # All results should be consistent (False in this case)
        assert all(result is False for result in results)
        assert len(results) == 500  # 5 threads * 100 checks each

    def test_lock_acquisition(self, app_state: ApplicationState) -> None:
        """
        Test that the lock can be acquired and released properly.

        Args:
            app_state: Fresh ApplicationState instance fixture.
        """
        # Test that lock can be acquired
        with app_state._lock:
            # Inside the lock context
            assert app_state.is_authenticated() is False

        # Test reentrant lock (can be acquired multiple times by same thread)
        with app_state._lock:
            with app_state._lock:
                assert app_state.is_authenticated() is False
