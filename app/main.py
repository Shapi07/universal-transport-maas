"""Streamlit entry point for the authenticated OmniPass web portal."""

import streamlit as st

from app.config import UserRole
from app.database import get_db_context, init_db
from app.services.auth import register_passenger, session_user, sign_in, sign_out
from app.views.admin_ui import render_admin_ui
from app.views.operator_ui import render_operator_ui
from app.views.passenger_ui import render_passenger_ui

st.set_page_config(page_title="OmniPass MaaS", layout="wide")
st.title("OmniPass MaaS")
init_db()


def account_access(db):
    sign_in_tab, register_tab = st.tabs(["Sign in", "Register"])
    with sign_in_tab, st.form("sign_in", clear_on_submit=True):
        email = st.text_input("Email", max_chars=120)
        password = st.text_input("Password", type="password", max_chars=128)
        if st.form_submit_button("Sign in"):
            token = sign_in(db, email, password)
            if token:
                st.session_state.clear()
                st.session_state["auth_token"] = token
                st.rerun()
            st.error("Invalid email or password, or account suspended.")

    with register_tab, st.form("register", clear_on_submit=True):
        name = st.text_input("Name", max_chars=100)
        email = st.text_input("Email", max_chars=120)
        password = st.text_input("Password", type="password", max_chars=128)
        st.caption("Use at least 12 characters.")
        if st.form_submit_button("Create passenger account"):
            try:
                register_passenger(db, name, email, password)
            except ValueError as error:
                st.error(str(error))
            else:
                st.success("Passenger account created. Sign in to continue.")


with get_db_context() as db:
    token = st.session_state.get("auth_token")
    user = session_user(db, token)
    if user is None:
        if token:
            st.session_state.clear()
            st.info("Your session ended. Sign in again to continue.")
        account_access(db)
    else:
        st.sidebar.write(user.name)
        st.sidebar.caption(user.role)
        if st.sidebar.button("Sign out"):
            sign_out(db, token)
            st.session_state.clear()
            st.rerun()

        if user.role == UserRole.ADMIN.value:
            render_admin_ui(db, user, token)
        elif user.role == UserRole.OPERATOR.value:
            render_operator_ui(db, user)
        elif user.role == UserRole.PASSENGER.value:
            render_passenger_ui(db, user)
        else:
            st.error("Your account role has no dashboard.")
