import streamlit as st

from src.client.state import ApplicationState, ConversationId
from src.client.ui.web.components.conversation_card import (
    conversation_header_component,
    conversation_list_component,
    message_input_component,
    message_list_component,
)
from src.client.ui.web.components.user_card import user_list_component
from src.common.env import DEFAULT_USERNAME
from src.common.models import UserId


def private_chat_page() -> None:
    st.title("私聊")

    app_state: ApplicationState = st.session_state.app_state

    # 检查认证状态
    if not app_state.is_authenticated():
        st.error("请先登录")
        return

    # 获取当前用户信息
    auth_info = app_state.get_auth_info()
    current_user_id = UserId(auth_info["user_id"])  # type: ignore

    # 初始化会话状态
    if "selected_conversation_id" not in st.session_state:
        st.session_state.selected_conversation_id = None
    if "selected_user_id" not in st.session_state:
        st.session_state.selected_user_id = None

    # 侧边栏
    with st.sidebar:
        # 对话列表
        st.subheader("💬 对话")
        conversations = app_state.get_conversations_list()
        user_statuses = app_state.get_user_statuses()

        def on_conversation_select(conversation_id: ConversationId):
            st.session_state.selected_conversation_id = conversation_id
            st.session_state.selected_user_id = None  # 清除用户选择
            st.rerun()

        selected_conv = conversation_list_component(
            conversations=conversations,
            user_statuses=user_statuses,
            on_conversation_select=on_conversation_select,
            selected_conversation_id=st.session_state.selected_conversation_id,
        )

        if selected_conv:
            st.session_state.selected_conversation_id = selected_conv

        st.divider()

        # 用户列表
        st.subheader("👥 用户")

        def on_user_select(user_id: UserId):
            # 创建或选择与该用户的对话
            conversation_id = app_state.get_conversation_id(user_id)
            st.session_state.selected_conversation_id = conversation_id
            st.session_state.selected_user_id = user_id
            st.rerun()

        selected_user = user_list_component(
            user_statuses=user_statuses,
            on_user_select=on_user_select,
            selected_user_id=st.session_state.selected_user_id,
        )

        if selected_user:
            st.session_state.selected_user_id = selected_user

    # 主要内容区域
    if st.session_state.selected_conversation_id:
        conversation_id = st.session_state.selected_conversation_id

        # 获取对话元数据
        conversations_list = app_state.get_conversations_list()
        conversation_metadata = None
        for conv in conversations_list:
            if conv.conversation_id == conversation_id:
                conversation_metadata = conv
                break

        if conversation_metadata:
            # 对话头部
            conversation_header_component(
                conversation_metadata=conversation_metadata, user_statuses=user_statuses
            )

            st.divider()

            # 消息列表
            messages = app_state.get_messages_for_conversation(conversation_id)

            # 创建消息显示区域
            message_container = st.container(height=400)
            with message_container:
                message_list_component(
                    messages=messages,
                    current_user_id=current_user_id,
                    user_statuses=user_statuses,
                )

            # 消息输入
            def send_message(content: str):
                # 这里应该调用发送消息的逻辑
                # 暂时只是显示提示
                st.success(f"发送消息: {content}")
                # TODO: 实现实际的消息发送逻辑
                # app_state.send_message(conversation_metadata.peer_user_id, content)

            message_input_component(
                on_send_message=send_message,
                placeholder=f"给 {user_statuses.get(conversation_metadata.peer_user_id, {}).username or DEFAULT_USERNAME} 发送消息...",  # type: ignore
            )

        else:
            st.error("找不到对话信息")

    else:
        # 没有选择对话时的默认显示
        st.info("请从侧边栏选择一个对话或用户开始聊天")

        # 显示一些统计信息
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("总对话数", len(conversations))

        with col2:
            online_users = sum(
                1 for user in user_statuses.values() if user.status.value == "ONLINE"
            )
            st.metric("在线用户", online_users)

        with col3:
            total_messages = sum(
                len(app_state.get_messages_for_conversation(conv.conversation_id))
                for conv in conversations
            )
            st.metric("总消息数", total_messages)
