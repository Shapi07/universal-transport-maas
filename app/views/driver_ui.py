"""Compact driver dashboard for the Streamlit client."""
import streamlit as st


def render_driver_ui(db):
    st.header("Driver · Aktobe")
    st.button("Refresh orders")
    board = db.objects("/api/driver")
    st.metric("Demo gross fares today", f"{board.earnings:,.0f} ₸")
    actions = {"waiting": ("accepted", "Accept ride"), "accepted": ("arrived", "I've arrived"),
               "arrived": ("riding", "Start ride"), "riding": ("completed", "Finish ride")}
    if not board.active and not board.offers:
        st.info("Waiting for taxi requests.")
    for ride in [board.active] if board.active else board.offers:
        st.write(f"#{ride.id} · {ride.tariff} · {ride.km} km · {ride.fare:,.0f} ₸")
        if board.active:
            st.text(f"{ride.origin} → {ride.destination} · Entrance {ride.entrance}")
            st.text(f"Pickup {ride.pos[1]:.5f}, {ride.pos[0]:.5f}")
        state, label = actions[ride.state]
        if st.button(label, key=f"{state}_{ride.id}"):
            try:
                db.request("POST", f"/api/driver/{ride.id}/{state}")
                st.rerun()
            except ValueError as error:
                st.warning(str(error))
    for ride in board.history:
        st.write(f"{ride.finished} · #{ride.id} · {ride.fare:,.0f} ₸")
