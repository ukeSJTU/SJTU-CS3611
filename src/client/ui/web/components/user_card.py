from datetime import datetime
from typing import Callable, Dict, Optional

import streamlit as st

from src.common.models import UserId, UserStatus, UserStatusInfo


def render_user_status_indicator(status: UserStatus) -> str:
    """渲染用户状态指示器"""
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
    """格式化最后在线时间"""
    if not last_seen:
        return "从未在线"

    now = datetime.now()
    diff = now - last_seen

    if diff.days > 0:
        return f"{diff.days}天前"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours}小时前"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes}分钟前"
    else:
        return "刚刚"


def user_list_component(
    user_statuses: Dict[UserId, UserStatusInfo],
    on_user_select: Optional[Callable[[UserId], None]] = None,
    selected_user_id: Optional[UserId] = None,
) -> Optional[UserId]:
    """
    用户列表组件

    Args:
        user_statuses: 用户状态字典
        on_user_select: 用户选择回调函数
        selected_user_id: 当前选中的用户ID

    Returns:
        选中的用户ID
    """
    if not user_statuses:
        st.info("暂无在线用户")
        return None

    # 按状态和用户名排序
    sorted_users = sorted(
        user_statuses.values(),
        key=lambda u: (
            0 if u.status == UserStatus.ONLINE else 1,  # 在线用户优先
            u.username.lower(),
        ),
    )

    selected_user = None

    for user_info in sorted_users:
        status_indicator = render_user_status_indicator(user_info.status)

        # 创建用户项的容器
        with st.container():
            col1, col2 = st.columns([1, 4])

            with col1:
                st.write(status_indicator)

            with col2:
                # 用户名和状态
                user_display = f"**{user_info.username}**"
                if user_info.status != UserStatus.ONLINE:
                    user_display += f" ({user_info.status.value})"

                # 创建可点击的按钮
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

                # 显示最后在线时间（仅对离线用户）
                if user_info.status == UserStatus.OFFLINE and user_info.last_seen:
                    st.caption(f"最后在线: {format_last_seen(user_info.last_seen)}")

    return selected_user


def user_detail_component(user_info: UserStatusInfo) -> None:
    """
    用户详情组件

    Args:
        user_info: 用户状态信息
    """
    st.subheader(f"👤 {user_info.username}")

    # 状态信息
    col1, col2 = st.columns(2)

    with col1:
        status_indicator = render_user_status_indicator(user_info.status)
        st.metric("状态", f"{status_indicator} {user_info.status.value}")

    with col2:
        if user_info.last_seen:
            st.metric("最后在线", format_last_seen(user_info.last_seen))
        else:
            st.metric("最后在线", "从未在线")

    # 用户ID（调试信息）
    with st.expander("详细信息"):
        st.text(f"用户ID: {user_info.user_id}")
        if user_info.last_seen:
            st.text(
                f"最后在线时间: {user_info.last_seen.strftime('%Y-%m-%d %H:%M:%S')}"
            )
