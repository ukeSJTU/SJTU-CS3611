from datetime import UTC, datetime
from typing import Callable, Dict, Optional

import streamlit as st

from src.common.models import UserId, UserStatus, UserStatusInfo


def render_user_status_indicator(status: UserStatus) -> str:
    """Render user status indicator."""
    status_colors = {
        UserStatus.ONLINE: "🟢",
        UserStatus.OFFLINE: "⚫",
        UserStatus.AWAY: "🟡",
        UserStatus.BUSY: "🔴",
        UserStatus.INVISIBLE: "⚪",
        UserStatus.UNKNOWN: "❓",
        UserStatus.PENDING: "🟠",
        UserStatus.BANNED: "❌",
    }
    return status_colors.get(status, "❓")


def format_last_seen(last_seen: Optional[datetime]) -> str:
    """Format last seen time."""
    if not last_seen:
        return "Never online"

    now = datetime.now(UTC)
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)

    diff = now - last_seen

    if diff.days > 0:
        return f"{diff.days} days ago"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours} hours ago"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes} minutes ago"
    else:
        return "Just now"


def user_list_component(
    user_statuses: Dict[UserId, UserStatusInfo],
    on_user_select: Optional[Callable[[UserId], None]] = None,
    selected_user_id: Optional[UserId] = None,
) -> Optional[UserId]:
    """
    User list component.

    Args:
        user_statuses: Dictionary of user statuses
        on_user_select: User selection callback function
        selected_user_id: Currently selected user ID

    Returns:
        Selected user ID
    """
    if not user_statuses:
        st.info("No users online")
        return None

    # Sort by status and username
    sorted_users = sorted(
        user_statuses.values(),
        key=lambda u: (
            0 if u.status == UserStatus.ONLINE else 1,  # Online users first
            u.username.lower(),
        ),
    )

    selected_user = None

    for user_info in sorted_users:
        status_indicator = render_user_status_indicator(user_info.status)

        # Create user item container
        with st.container(border=True):
            col1, col2 = st.columns([1, 4], vertical_alignment="center")

            with col1:
                # TODO: need better status indicator
                st.write(status_indicator)
                st.badge(
                    "ON" if user_info.status == UserStatus.ONLINE else "OFF",
                    color="green" if user_info.status == UserStatus.ONLINE else "red",
                )

            with col2:
                # Username and status
                user_display = f"**{user_info.username}**"
                if user_info.status != UserStatus.ONLINE:
                    user_display += f" ({user_info.status.value})"

                # Create clickable button
                is_selected = selected_user_id == user_info.user_id
                button_type = "primary" if is_selected else "secondary"

                if st.button(
                    user_display,
                    key=f"user_{user_info.user_id}",
                    type=button_type,
                    use_container_width=True,
                ):
                    selected_user = user_info.user_id
                    if on_user_select:
                        on_user_select(user_info.user_id)

                # Display last seen time (only for offline users)
                if user_info.status == UserStatus.OFFLINE and user_info.last_seen:
                    st.caption(f"Last seen: {format_last_seen(user_info.last_seen)}")

    return selected_user


def user_detail_component(user_info: UserStatusInfo) -> None:
    """
    User detail component.

    Args:
        user_info: User status information
    """
    st.subheader(f"👤 {user_info.username}")

    # Status information
    col1, col2 = st.columns(2)

    with col1:
        status_indicator = render_user_status_indicator(user_info.status)
        st.metric("Status", f"{status_indicator} {user_info.status.value}")

    with col2:
        if user_info.last_seen:
            st.metric("Last seen", format_last_seen(user_info.last_seen))
        else:
            st.metric("Last seen", "Never online")

    # User ID (debug information)
    with st.expander("Detailed information"):
        st.text(f"User ID: {user_info.user_id}")
        if user_info.last_seen:
            st.text(
                f"Last seen time: {user_info.last_seen.strftime('%Y-%m-%d %H:%M:%S')}"
            )
