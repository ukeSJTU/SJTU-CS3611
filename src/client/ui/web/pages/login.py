"""Login page for Streamlit UI."""

import time

import streamlit as st

from src.client.ui.web.services.state_manager import (
    check_authentication_state,
    setup_client_core,
)
from src.client.ui.web.utils.polling import handle_operation_polling


def login_page() -> None:
    """Display login page."""
    st.title("Chat Client Login")

    client_core = setup_client_core()

    app_state = st.session_state.app_state

    # ---- Define callbacks for login polling ----
    def is_login_successful() -> bool:
        # This is where check_authentication_state() plays its role indirectly.
        # check_authentication_state updates st.session_state.authenticated based on app_state.
        # So, we check st.session_state.authenticated here.
        # Ensure check_authentication_state() is called BEFORE this polling logic
        # if it's the one primarily responsible for updating st.session_state.authenticated.
        return st.session_state.get("authenticated", False)

    def on_login_success():
        # check_authentication_state() already handles displaying success and st.rerun()
        # to navigate to the dashboard. So, this callback might not need to do much extra
        # for login, IF check_authentication_state is robust.
        # If check_authentication_state doesn't show a success message, add it here:
        # st.success(f"Successfully logged in as {st.session_state.username}")
        # And if check_authentication_state doesn't rerun, do it here:
        # st.rerun()
        pass  # Assuming check_authentication_state handles the UI transition

    def on_login_failure():
        # Called on error or timeout to perform any cleanup if needed.
        # The error message is already displayed by handle_operation_polling.
        pass

    # Call check_authentication_state() early.
    # This function should read app_state, update st.session_state.authenticated,
    # and if authentication status *changes* to True, it should call st.rerun itself
    # to take the user to the dashboard.
    check_authentication_state()

    # If already authenticated by the call above, Streamlit would have re-run to the dashboard.
    # So, if we're still here, the user is not yet st.session_state.authenticated.

    # Handle ongoing login polling if "login" operation is pending
    if st.session_state.get("operation_pending") == "login":
        if handle_operation_polling(
            check_success_func=is_login_successful,
            get_error_func=app_state.get_last_error,
            clear_error_func=app_state.clear_error,
            on_success_callback=on_login_success,
            on_failure_callback=on_login_failure,
        ):
            return  # Polling logic is active or has just resolved and reran; stop rendering rest of page.

    # Display configuration info
    st.text_area(
        "Server Configuration",
        value=f"Host: {st.session_state.config.server_host}\n"
        f"Port: {st.session_state.config.server_port}\n"
        f"TLS: {st.session_state.config.tls.enabled}",
        height=100,
        disabled=True,
    )

    # Connect to server if not connected
    if not client_core.is_connected:
        # This connect call itself might benefit from polling if it's slow/unreliable
        # For now, keeping it simple as in your original code.
        with st.spinner("Connecting to server..."):
            success = client_core.connect(
                st.session_state.config.server_host, st.session_state.config.server_port
            )
            if not success:
                st.error("Failed to connect to server")
                return

    # Login form
    with st.form("login_form"):
        # Check for auto-fill username from successful registration
        registered_username = app_state.get_registered_username_for_autofill()
        if registered_username:
            # Use the registered username for auto-fill and clear it
            default_username = registered_username
        else:
            # Use the default username from config
            default_username = st.session_state.config.default_username

        username = st.text_input("Username", value=default_username)
        password = st.text_input("Password", type="password")

        col1, col2 = st.columns(2)
        with col1:
            login_button = st.form_submit_button("Login", type="primary")
        with col2:
            register_button = st.form_submit_button("Register New Account")

        if register_button:
            st.session_state.registration_mode = True
            st.rerun()

        if login_button:
            if not username or not password:
                st.error("Username and password are required.")
            else:
                # This call to client_core.login() should:
                # 1. Be NON-BLOCKING for the Streamlit main thread.
                # 2. Initiate the login process in a BACKGROUND THREAD.
                # 3. The background thread will update ApplicationState.
                # 4. Return True if initiation was successful, False otherwise.
                request_initiated = client_core.login(username, password)

                if request_initiated:
                    st.session_state.operation_pending = "login"
                    st.session_state.operation_start_time = time.time()
                    st.session_state.operation_message = "Attempting to log in..."
                    st.rerun()  # Start the polling by rerunning the script
                else:
                    # This means client_core.login() itself failed to even start the background task
                    st.error(
                        "Failed to initiate login request. Client-side issue or not connected."
                    )
