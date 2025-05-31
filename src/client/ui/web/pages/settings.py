import streamlit as st


def settings_page() -> None:
    st.title("Settings")
    st.write("This is the settings page")

    if "temp_list" not in st.session_state:
        st.session_state.temp_list = []

    with st.sidebar:
        st.subheader("Settings")
        for item in st.session_state.temp_list:
            st.write(item)
        st.button("Add Item", on_click=add_item)


def add_item() -> None:
    st.session_state.temp_list.append("Item")
