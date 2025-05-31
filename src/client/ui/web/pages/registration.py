"""Registration page for Streamlit UI."""

import time

import streamlit as st

from src.client.state import ApplicationState
from src.client.ui.web.pages.login import login_page
from src.client.ui.web.services.state_manager import setup_client_core
from src.client.ui.web.utils.polling import handle_operation_polling


def registration_page() -> None:
    """Display user registration page."""
    st.title("Register New Account")

    client_core = setup_client_core()
    app_state: ApplicationState = st.session_state.app_state

    # ---- Define callbacks for registration polling ----
    def is_registration_successful() -> bool:
        # Check if registration was successful by looking at registration result
        # instead of authentication status
        registration_result = app_state.get_registration_result()
        return registration_result is not None and registration_result.get(
            "success", False
        )

    def on_registration_success():
        # Registration successful - return to login page with username auto-filled
        st.session_state.registration_mode = False
        registration_result = app_state.get_registration_result()
        if registration_result:
            login_page()
            st.rerun()
        # Note: The registered username will be auto-filled in the login page
        # through get_registered_username_for_autofill()

    def on_registration_failure():
        # This callback is invoked on an error or timeout during registration.
        # The error message itself is already displayed by handle_operation_polling.
        # This can be used for any specific cleanup or logging for registration failures.
        pass

    # No need to check authentication state since we want to return to login page
    # after successful registration, not auto-login to dashboard

    # Handle ongoing registration polling if "register" operation is pending
    if st.session_state.get("operation_pending") == "register":
        if handle_operation_polling(
            check_success_func=is_registration_successful,
            get_error_func=app_state.get_last_error,
            clear_error_func=app_state.clear_error,
            on_success_callback=on_registration_success,
            on_failure_callback=on_registration_failure,
        ):
            return  # Polling logic is active or has resolved; stop rendering the rest of this page.

    # --- Display page content if not currently polling for registration ---

    # Connect to server if not connected
    if not client_core.is_connected:
        with st.spinner("Connecting to server..."):
            success = client_core.connect(
                st.session_state.config.server_host, st.session_state.config.server_port
            )
            if not success:
                st.error("Failed to connect to server")
                return

    with st.form("registration_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")

        col1, col2 = st.columns(2)
        with col1:
            register_button = st.form_submit_button("Register", type="primary")
        with col2:
            back_button = st.form_submit_button("Back to Login")

        if back_button:
            st.session_state.registration_mode = False
            # If a registration operation was pending, cancel it
            if st.session_state.get("operation_pending") == "register":
                st.session_state.operation_pending = None
            st.rerun()

        if register_button:
            # Perform client-side validation
            valid_input = True
            if not username or not password:
                st.error("Username and password are required.")
                valid_input = False
            elif len(username) < 3 or len(username) > 50:  # Example length constraints
                st.error("Username must be between 3 and 50 characters.")
                valid_input = False
            elif len(password) < 6:  # Example length constraint
                st.error("Password must be at least 6 characters.")
                valid_input = False
            elif password != confirm_password:
                st.error("Passwords do not match.")
                valid_input = False

            if valid_input:
                # Attempt to initiate the registration process (non-blocking)
                # client_core.register() should start background work and update app_state.
                request_initiated = client_core.register(username, password)

                if request_initiated:
                    # Set session state to trigger polling on the next rerun
                    st.session_state.operation_pending = "register"
                    st.session_state.operation_start_time = time.time()
                    st.session_state.operation_message = "Submitting registration..."
                    st.rerun()  # Rerun the script to start the polling process
                else:
                    # Failed to even start the registration request (client-side issue)
                    st.error(
                        "Failed to initiate registration request. Please try again or check connection."
                    )
