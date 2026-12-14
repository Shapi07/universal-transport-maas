"""City schedule preview and explicit demo payment."""
from hashlib import sha256
from math import ceil
from uuid import uuid4

import streamlit as st

from app.views.i18n import tr, money


def schedule(db, trip):
    request = dict(rides=[dict(number=leg["number"], start_index=leg["start_index"],
                               end_index=leg["start_index"]+len(leg["stops"])-1)
                          for leg in trip["legs"]],
                   approach_minutes=ceil(trip["approach_m"]/75),
                   exit_minutes=ceil(trip["exit_m"]/75))
    data = db.request("POST", "/api/city/timetable", json=request)
    st.subheader(tr("Estimated departures · Aktobe time"))
    st.caption(tr("Demo timetable, not live tracking. Allow at least 10 minutes between buses."))
    if not data["options"]:
        st.info(tr("No connecting departures found."))
        return
    options = {item["legs"][0]["times"][0]: item for item in data["options"]}
    selected = st.selectbox(tr("Board first bus"), list(options), key="city_departure")
    item = options[selected]
    st.write(tr("Estimated arrival at destination: {time}", time=item["arrival"]))
    for leg, ride in zip(trip["legs"], item["legs"]):
        times = ride["times"]
        with st.expander(f"№ {ride['number']} · {times[0]} → {times[-1]}"):
            for name, stamp in zip(leg["stops"], times):
                st.text(f"{stamp}  {name}")
    st.warning(tr("Demo QR only. Not valid for travel or real payment."))
    request.update(departures=[r["run"] for r in item["legs"]], expected_total=item["total"])
    fingerprint = sha256(str(request).encode()).hexdigest()
    if st.session_state.get("city_order") != fingerprint:
        st.session_state.update(city_order=fingerprint, city_payment=str(uuid4()), city_receipt=None)
    if st.session_state.city_receipt is None:
        if st.button(tr("Simulate payment and get QR · {fare}", fare=money(item["total"])),
                     key="city_pay_" + fingerprint, type="primary"):
            try:
                result = db.request("POST", "/api/city/bookings",
                                    json=dict(request, checkout_id=st.session_state.city_payment))
                st.session_state.city_receipt = result["booking_reference"]
                st.rerun()
            except ValueError:
                st.error(tr("Booking unavailable. Refresh the schedule and check the fare."))
    if st.session_state.city_receipt:
        st.success(tr("Trip booked. Your QR is in My passes. Reference: {reference}.",
                      reference=st.session_state.city_receipt))
    st.button(tr("Refresh departures"), key="city_refresh")


def board(db, routes):
    with st.expander(tr("All bus schedules and upcoming arrivals")):
        st.caption(tr("Daily service estimates. Terminals may differ from the directory."))
        number = st.selectbox(tr("Bus number"), [r["number"] for r in routes], key="board_number")
        data = db.request("GET", "/api/city/arrivals", params={"number": number})
        rule = data["service"]
        st.write(tr("First {first} · Last {last} · Every {low}–{high} min · Model {interval} min", **rule))
        st.markdown(f"[{'2GIS ↗' if number in ('51', '51А') else 'Bustime' if rule.get('synthetic') else '24kz'} · № {number}]({rule['source']})")
        st.caption(tr("Next three estimated arrivals · Aktobe time"))
        st.dataframe([{tr("Stop"): f"{i+1}. {row['name']}", "1": row["times"][0],
                       "2": row["times"][1], "3": row["times"][2]}
                      for i, row in enumerate(data["stops"])], hide_index=True)
