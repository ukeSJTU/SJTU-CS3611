from datetime import datetime
from typing import Callable, Dict, List, Optional

import streamlit as st

from src.client.state import ConversationId, ConversationMetadata
from src.client.ui.web.components.user_card import render_user_status_indicator
from src.common.models import PrivateChatMessage, UserId, UserStatusInfo


def format_message_time(timestamp: datetime) -> str:
    """格式化消息时间"""
    now = datetime.now()
    diff = now - timestamp

    if diff.days > 0:
        return timestamp.strftime("%m/%d")
    elif diff.seconds > 3600:
        return timestamp.strftime("%H:%M")
    else:
        minutes = diff.seconds // 60
        return f"{minutes}分钟前" if minutes > 0 else "刚刚"


def truncate_message(content: str, max_length: int = 30) -> str:
    """截断消息内容"""
    if len(content) <= max_length:
        return content
    return content[:max_length] + "..."


def conversation_list_component(
    conversations: List[ConversationMetadata],
    user_statuses: Dict[UserId, UserStatusInfo],
    on_conversation_select: Optional[Callable[[ConversationId], None]] = None,
    selected_conversation_id: Optional[ConversationId] = None,
) -> Optional[ConversationId]:
    """
    对话列表组件

    Args:
        conversations: 对话元数据列表
        user_statuses: 用户状态字典
        on_conversation_select: 对话选择回调函数
        selected_conversation_id: 当前选中的对话ID

    Returns:
        选中的对话ID
    """
    if not conversations:
        st.info("暂无对话")
        return None

    # 按最后消息时间排序
    sorted_conversations = sorted(
        conversations,
        key=lambda c: c.last_message_timestamp or datetime.min,
        reverse=True,
    )

    selected_conversation = None

    for conv in sorted_conversations:
        # 获取对话伙伴信息
        peer_info = user_statuses.get(conv.peer_user_id)
        peer_name = peer_info.username if peer_info else f"用户 {conv.peer_user_id}"

        # 创建对话项容器
        with st.container():
            # 判断是否被选中
            is_selected = selected_conversation_id == conv.conversation_id

            # 创建对话按钮
            button_label = f"💬 {peer_name}"
            if conv.unread_message_count > 0:
                button_label += f" ({conv.unread_message_count})"

            button_type = "primary" if is_selected else "secondary"

            if st.button(
                button_label,
                key=f"conv_{conv.conversation_id}",
                type=button_type,
                use_container_width=True,
            ):
                selected_conversation = conv.conversation_id
                if on_conversation_select:
                    on_conversation_select(conv.conversation_id)

            # 显示最后消息预览
            if conv.last_message:
                col1, col2 = st.columns([3, 1])

                with col1:
                    preview = truncate_message(conv.last_message.content.body)
                    st.caption(preview)

                with col2:
                    if conv.last_message_timestamp:
                        time_str = format_message_time(conv.last_message_timestamp)
                        st.caption(time_str)

            # 分隔线
            st.divider()

    return selected_conversation


def conversation_header_component(
    conversation_metadata: ConversationMetadata,
    user_statuses: Dict[UserId, UserStatusInfo],
) -> None:
    """
    对话头部组件

    Args:
        conversation_metadata: 对话元数据
        user_statuses: 用户状态字典
    """
    peer_info = user_statuses.get(conversation_metadata.peer_user_id)
    peer_name = (
        peer_info.username
        if peer_info
        else f"用户 {conversation_metadata.peer_user_id}"
    )

    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        st.subheader(f"💬 {peer_name}")

    with col2:
        if peer_info:
            status_indicator = render_user_status_indicator(peer_info.status)
            st.write(f"{status_indicator} {peer_info.status.value}")

    with col3:
        # 对话类型指示器
        type_indicator = (
            "🔒" if conversation_metadata.conversation_type == "e2ee" else "📝"
        )
        type_text = (
            "端到端加密"
            if conversation_metadata.conversation_type == "e2ee"
            else "明文"
        )
        st.write(f"{type_indicator} {type_text}")


def message_list_component(
    messages: List[PrivateChatMessage],
    current_user_id: UserId,
    user_statuses: Dict[UserId, UserStatusInfo],
) -> None:
    """
    消息列表组件

    Args:
        messages: 消息列表
        current_user_id: 当前用户ID
        user_statuses: 用户状态字典
    """
    if not messages:
        st.info("暂无消息")
        return

    # 创建消息容器
    message_container = st.container()

    with message_container:
        for message in messages:
            is_sent = message.sender_user_id == current_user_id

            # 获取发送者信息
            sender_info = user_statuses.get(message.sender_user_id)
            sender_name = (
                sender_info.username
                if sender_info
                else f"用户 {message.sender_user_id}"
            )

            # 创建消息气泡
            if is_sent:
                # 发送的消息 - 右对齐
                col1, col2 = st.columns([1, 2])
                with col2:
                    with st.container():
                        st.markdown(
                            f"""
                            <div style="
                                background-color: #007bff;
                                color: white;
                                padding: 10px;
                                border-radius: 10px;
                                margin: 5px 0;
                                text-align: right;
                            ">
                                {message.content}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.caption(f"你 • {format_message_time(message.created_at)}")
            else:
                # 接收的消息 - 左对齐
                col1, col2 = st.columns([2, 1])
                with col1:
                    with st.container():
                        st.markdown(
                            f"""
                            <div style="
                                background-color: #f1f3f4;
                                color: black;
                                padding: 10px;
                                border-radius: 10px;
                                margin: 5px 0;
                            ">
                                {message.content}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.caption(
                            f"{sender_name} • {format_message_time(message.created_at)}"
                        )


def message_input_component(
    on_send_message: Callable[[str], None], placeholder: str = "输入消息..."
) -> None:
    """
    消息输入组件

    Args:
        on_send_message: 发送消息回调函数
        placeholder: 输入框占位符
    """
    with st.form("message_form", clear_on_submit=True):
        col1, col2 = st.columns([4, 1])

        with col1:
            message_text = st.text_input(
                "消息", placeholder=placeholder, label_visibility="collapsed"
            )

        with col2:
            send_button = st.form_submit_button("发送", use_container_width=True)

        if send_button and message_text.strip():
            on_send_message(message_text.strip())
