"""Polling utilities for handling long-running operations in Streamlit UI."""

import time
from typing import Any, Callable

import streamlit as st

from src.common.env import OPERATION_TIMEOUT_SECONDS, POLL_INTERVAL


def handle_operation_polling(
    # Functions to check status and get data from ApplicationState
    # These are called from the main thread but read data set by background threads
    check_success_func: Callable,  # -> bool: Returns True if operation succeeded
    get_error_func: Callable,  # -> Optional[Dict[str, Any]]: Returns error dict or None
    clear_error_func: Callable,  # -> None: Clears the error in ApplicationState
    # Callbacks to update st.session_state and UI based on polling results
    # These are called from the main thread
    on_success_callback: Callable,  # -> None: Called when check_success_func is True
    on_failure_callback: Callable,  # -> None: Called when error or timeout occurs
) -> bool:
    """
    Handles generic operation polling.
    Returns True if polling is active or has just resolved (and likely reran),
    otherwise False.
    """
    if not st.session_state.get("operation_pending"):
        return False

    current_operation = st.session_state.operation_pending
    spinner_message = st.session_state.get(
        "operation_message", f"Processing {current_operation}..."
    )

    with st.spinner(spinner_message):
        # 1. Check for success
        if check_success_func():
            st.session_state.operation_pending = None  # Clear pending state
            on_success_callback()  # This callback should handle st.rerun() if needed
            return True  # Polling resolved (success)

        # 2. Check for errors from ApplicationState
        error_info = get_error_func()
        if error_info:
            st.error(
                f"{current_operation.capitalize()} failed: {error_info.get('error_message', 'Unknown error')}"
            )
            clear_error_func()
            st.session_state.operation_pending = None  # Clear pending state
            on_failure_callback()  # This callback might call st.rerun()
            st.rerun()  # Ensure UI updates to show error and remove spinner
            return True  # Polling resolved (error)

        # 3. Check for timeout
        if st.session_state.operation_start_time and (
            time.time() - st.session_state.operation_start_time
            > OPERATION_TIMEOUT_SECONDS
        ):
            st.error(
                f"{current_operation.capitalize()} request timed out. Please try again."
            )
            st.session_state.operation_pending = None  # Clear pending state
            on_failure_callback()
            st.rerun()  # Ensure UI updates for timeout
            return True  # Polling resolved (timeout)

        # 4. If still pending, continue polling
        time.sleep(POLL_INTERVAL)
        st.rerun()  # Key: Rerun the script to poll again
        return True  # Actively polling
