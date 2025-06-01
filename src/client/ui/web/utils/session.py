"""Session state management utilities for Streamlit UI."""

import time

import streamlit as st

from src.client.state import ApplicationState
from src.client.ui.web.utils.theme import init_theme_data
from src.common.config import load_client_config


def initialize_session_state() -> None:
    """Initialize session state variables."""

    if "has_initialized" not in st.session_state:
        st.session_state.has_initialized = False

    # TODO: 我感觉这里有问题，设计的src/client/state.py就是用来管理客户端各种状态数据，让UI层面访问。
    # 但是下面这里利用了streamlit的session_state机制又添加了很多字段
    # 我认为存在冗余的可能性。更正确的应该是只利用session_state存储streamlit专属的一些字段
    # 比如说polling操作相关的部分，比如operation_pending, operation_start_time, operation_message
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "username" not in st.session_state:
        st.session_state.username = ""
    if "user_id" not in st.session_state:
        st.session_state.user_id = ""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "config" not in st.session_state:
        st.session_state.config = load_client_config()
    if "client_core" not in st.session_state:
        st.session_state.client_core = None
    if "app_state" not in st.session_state:
        st.session_state.app_state = ApplicationState()
    if "current_conversation" not in st.session_state:
        st.session_state.current_conversation = None
    if "selected_user_id" not in st.session_state:
        st.session_state.selected_user_id = None
    if "selected_username" not in st.session_state:
        st.session_state.selected_username = None
    if "available_users" not in st.session_state:
        st.session_state.available_users = {}
    if "registration_mode" not in st.session_state:
        st.session_state.registration_mode = False
    if "last_notification_processed" not in st.session_state:
        st.session_state.last_notification_processed = time.time()
    if "operation_pending" not in st.session_state:
        # Stores the name of the pending operation, e.g., "login", "register"
        st.session_state.operation_pending = None
    if "operation_start_time" not in st.session_state:
        st.session_state.operation_start_time = None
    if "operation_message" not in st.session_state:
        st.session_state.operation_message = ""  # For the spinner message
    if "user_status_queried" not in st.session_state:
        st.session_state.user_status_queried = False
    if "cached_user_statuses" not in st.session_state:
        st.session_state.cached_user_statuses = {}
    if "auto_refresh_status" not in st.session_state:
        st.session_state.auto_refresh_status = False
    if "last_auto_refresh" not in st.session_state:
        st.session_state.last_auto_refresh = 0
    if "view_mode" not in st.session_state:
        st.session_state.view_mode = "conversations"  # "conversations" or "chat"
    if "theme_data" not in st.session_state:
        st.session_state.theme_data = init_theme_data

    # After all the initialization, set has_initialized to True
    st.session_state.has_initialized = True


def clear_auth_session_state() -> None:
    """Clear authentication-related session state."""
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.user_id = ""
    st.session_state.current_conversation = None
    st.session_state.selected_user_id = None
    st.session_state.selected_username = None
    st.session_state.view_mode = "conversations"
    # Reset user status related session state
    st.session_state.user_status_queried = False
    st.session_state.cached_user_statuses = {}
    st.session_state.auto_refresh_status = False


def clear_operation_state() -> None:
    """Clear operation-related session state."""
    st.session_state.operation_pending = None
    st.session_state.operation_start_time = None
    st.session_state.operation_message = ""
