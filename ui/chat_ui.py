"""基于 Streamlit 的诊所预约聊天界面。"""

import streamlit as st
from agents.booking_agent import create_initial_state, process_message
from data.db import init_db

def initialize_session():
    if "state" not in st.session_state:
        st.session_state.state = create_initial_state()
    if "initialized" not in st.session_state:
        st.session_state.initialized = False
    if "session_id" not in st.session_state:
        import uuid
        st.session_state.session_id = str(uuid.uuid4())

def display_chat_history():
    messages = st.session_state.state.get("messages", [])
    for i, message in enumerate(messages):
        if message["role"] == "assistant":
            with st.chat_message("assistant"):
                st.markdown(message["content"])

                options = message.get("options", [])
                if options:
                    if i == len(messages) - 1 and st.session_state.state["stage"] not in ["completed", "cancelled"]:
                        st.markdown("---")
                        cols = st.columns(min(len(options), 3))
                        for idx, option in enumerate(options):
                            col_idx = idx % 3
                            with cols[col_idx]:
                                if st.button(option, key=f"btn_{i}_{idx}", use_container_width=True):
                                    handle_user_input(option)
                    else:
                        options_str = "  ".join([f"`{opt}`" for opt in options])
                        st.markdown(f"**可选操作：** {options_str}")
        else:
            with st.chat_message("user"):
                st.markdown(message["content"])

def handle_user_input(user_input: str):
    st.session_state.state = process_message(
        st.session_state.state,
        user_input,
        thread_id=st.session_state.session_id
    )
    st.rerun()

def run_chat_ui():
    st.set_page_config(
        page_title="仁和诊所 - 智能预约挂号",
        page_icon="🏥",
        layout="centered"
    )

    st.markdown("""
        <style>
        [data-testid="stChatMessageUser"] {
            flex-direction: row-reverse;
            text-align: right;
            background-color: #e0f2f1;
            border-radius: 15px 15px 0px 15px;
        }
        [data-testid="stChatMessageAssistant"] {
            background-color: #f5f5f5;
            border-radius: 15px 15px 15px 0px;
        }
        </style>
    """, unsafe_allow_html=True)

    init_db()
    initialize_session()

    st.title("🏥 仁和诊所")
    st.markdown("*智能导诊，轻松预约*")
    st.markdown("---")

    if not st.session_state.initialized:
        st.session_state.state = process_message(
            st.session_state.state,
            "你好",
            thread_id=st.session_state.session_id
        )
        st.session_state.initialized = True
        st.rerun()

    display_chat_history()

    if st.session_state.state["stage"] not in ["completed", "cancelled"]:
        if prompt := st.chat_input("请输入您的问题..."):
            handle_user_input(prompt)
    else:
        st.markdown("---")
        if st.button("🔄 重新预约", use_container_width=True):
            st.session_state.state = create_initial_state()
            st.session_state.initialized = False
            st.rerun()