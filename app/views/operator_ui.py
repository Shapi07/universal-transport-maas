"""Assigned-departure operations; services repeat every authorization check."""
import streamlit as st

from app.services.booking import assigned_segments, verify_pass, _capacity
from app.services.operations import update_departure
from app.services.disruption_engine import handle_segment_delay
from app.timeutils import local_time, departure_at, arrival_at


def render_operator_ui(db, current_user, token):
    st.header("Operator Operations Hub")
    st.caption("Times: Asia/Aqtobe (UTC+5)")
    departures = assigned_segments(db, current_user.id)
    if not departures:
        st.info("An administrator must assign departures to your account.")
        return
    labels = {route.id: f"{route.segment_code}: {route.origin} → {route.destination}" for route in departures}
    tabs = st.tabs(["Fleet & Route Status", "Report disruption", "Schedule & Fare Management", "Verify pass"])
    with tabs[0]:
        st.dataframe([{"Route": labels[route.id], "Departure": local_time(departure_at(route)),
                       "Arrival": local_time(arrival_at(route)), "Status": route.status,
                       "Fare (KZT)": route.price, "Capacity": _capacity(db, route)} for route in departures])
    with tabs[1], st.form("operator_disruption"):
        selected = st.selectbox("Assigned departure", list(labels), format_func=labels.__getitem__, key="delay_route")
        cancel = st.checkbox("Cancel departure")
        minutes = st.number_input("Additional delay (minutes)", min_value=1, max_value=180, value=20)
        reason = st.text_input("Reason", max_chars=255)
        if st.form_submit_button("Submit disruption"):
            try:
                result = handle_segment_delay(db, selected, minutes, reason, token=token, cancelled=cancel)
            except (PermissionError, ValueError) as error:
                st.error(str(error))
            else:
                if result["success"]:
                    st.success(result["message"])
                else:
                    st.error(result["message"])
    with tabs[2]:
        selected = st.selectbox("Departure to edit", list(labels), format_func=labels.__getitem__, key="fare_route")
        route = next(route for route in departures if route.id == selected)
        with st.form(f"edit_departure_{selected}"):
            fare = st.number_input("Ticket fare (KZT)", min_value=0.0, value=float(route.price))
            capacity = st.number_input("Seat capacity", min_value=1, value=_capacity(db, route), step=1)
            if st.form_submit_button("Save fare and capacity"):
                try:
                    update_departure(db, token, selected, fare=fare, capacity=capacity)
                except (PermissionError, ValueError) as error:
                    st.error(str(error))
                else:
                    st.success("Departure updated.")
    with tabs[3], st.form("verify_pass"):
        selected = st.selectbox("Assigned departure", list(labels), format_func=labels.__getitem__, key="verify_route")
        payload = st.text_input("Scan or paste pass code", max_chars=128)
        if st.form_submit_button("Verify pass"):
            try:
                valid = verify_pass(db, token, selected, payload)
            except PermissionError as error:
                st.error(str(error))
            else:
                if valid:
                    st.success("Valid pass for this departure.")
                else:
                    st.error("Pass is invalid for this departure.")
