import streamlit as st

from src.client.ui.web.utils.session import clear_auth_session_state


def logout_page() -> None:
    """
    Logout page that shows a thank you message and clears the session state.
    """
    st.title("Logout")
    st.write(
        "感谢体验demo，完整代码可以在https://github.com/yourusername/whisper上看到，欢迎star。"
    )

    # Clear session state on logout page load
    if st.button("Confirm Logout"):
        clear_auth_session_state()
        st.rerun()
