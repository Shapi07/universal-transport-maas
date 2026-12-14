"""Streamlit entry point for the authenticated OmniPass web portal."""

from pathlib import Path

import streamlit as st

from app.config import UserRole
from app.client import APIClient, APIUnavailable, register_passenger, session_user, sign_in, sign_out
from app.views.admin_ui import render_admin_ui
from app.views.operator_ui import render_operator_ui
from app.views.passenger_ui import render_passenger_ui
from app.views.i18n import LANGUAGES, tr

st.set_page_config(page_title="LezdeZheT", layout="wide", initial_sidebar_state="collapsed")
st.html((Path(__file__).parent / "views" / "passenger_theme.html").read_text(encoding="utf-8"))
contrast_column, language_column = st.columns([1, 1])
language_column.selectbox("Тіл / Язык / Language", ["en", "kk", "ru"],
                          format_func=LANGUAGES.__getitem__, key="language")
contrast_column.toggle(tr("High contrast"), key="high_contrast")
if st.session_state["high_contrast"]:
    st.html((Path(__file__).parent / "views" / "high_contrast.html").read_text(encoding="utf-8"))


def clear_account_state():
    for key in list(st.session_state):
        if key not in ("language", "high_contrast"):
            del st.session_state[key]


def account_forms(db):
    sign_in_tab, register_tab = st.tabs([tr("Sign in"), tr("Register")])
    with sign_in_tab, st.form("sign_in", clear_on_submit=True):
        email = st.text_input(tr("Email"), max_chars=120)
        password = st.text_input(tr("Password"), type="password", max_chars=128)
        if st.form_submit_button(tr("Sign in")):
            token = sign_in(db, email, password)
            if token:
                clear_account_state()
                st.session_state["auth_token"] = token
                st.rerun()
            st.error(tr("Invalid email or password, or account suspended."))

    with register_tab, st.form("register", clear_on_submit=True):
        name = st.text_input(tr("Name"), max_chars=100)
        email = st.text_input(tr("Email"), max_chars=120)
        password = st.text_input(tr("Password"), type="password", max_chars=128)
        st.caption(tr("Use at least 12 characters."))
        if st.form_submit_button(tr("Create passenger account")):
            try:
                register_passenger(db, name, email, password)
            except ValueError as error:
                st.error(tr(str(error)))
            else:
                st.success(tr("Passenger account created. Sign in to continue."))


def account_access(db):
    intro, access = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with intro:
        st.html(
            '<header class="maas-hero maas-hero-auth"><div>'
            f'<div class="maas-brand">LezdeZheT &middot; {tr("Aktobe")}</div>'
            f'<h1>{tr("One pass for your journey")}</h1>'
            f'<p>{tr("Plan trips across bus, rail and taxi.")}</p></div></header>'
        )
    with access:
        with st.container(border=True):
            st.subheader(tr("Your account"))
            account_forms(db)


try:
    db = APIClient()
    token = st.session_state.get("auth_token")
    user = session_user(db, token)
    if user is None:
        if token:
            clear_account_state()
            st.info(tr("Your session ended. Sign in again to continue."))
        account_access(db)
    else:
        st.sidebar.write(user.name)
        st.sidebar.caption(tr(user.role))
        if st.sidebar.button(tr("Sign out")):
            sign_out(db, token)
            clear_account_state()
            st.rerun()

        if user.role == UserRole.ADMIN.value:
            render_admin_ui(db, user, token)
        elif user.role == UserRole.DRIVER.value:
            from app.views.driver_ui import render_driver_ui
            render_driver_ui(db)
        elif user.role == UserRole.OPERATOR.value:
            render_operator_ui(db, user, token)
        elif user.role == UserRole.PASSENGER.value:
            render_passenger_ui(db, user)
        else:
            st.error("Your account role has no dashboard.")

except (APIUnavailable, PermissionError) as error:
    st.error(tr(str(error)))
    st.stop()
