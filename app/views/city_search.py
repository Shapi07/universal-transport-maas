"""Location selection. Only request browser position on an explicit click."""
from pathlib import Path

import streamlit as st

from app.services.mobility import addresses
from app.views.i18n import tr

locate = st.components.v2.component(
    "aktobe_location",
    html='<button type="button"></button> <span role="status"></span>',
    css="button {min-height:44px;padding:0 16px;border:1px solid currentColor;border-radius:12px;"
        "background:transparent;color:inherit;cursor:pointer;font:inherit}",
    js=Path(__file__).with_name("location.js").read_text(encoding="utf8"),
)


def endpoint(names, start):
    key = "city_from" if start else "city_to"
    modes = ["Stop", "Address"] + (["My location"] if start else [])
    labels = {x: tr(x) for x in modes}
    mode = st.radio(tr("Departure type" if start else "Arrival type"), modes,
                    format_func=labels.get, horizontal=True, key=key+"_mode")
    label = tr("From" if start else "To")
    if mode == "Stop":
        default = "ЖК Сункар" if start else "Аэропорт"
        stop = st.selectbox(label, names, index=names.index(default) if default in names else int(not start),
                            key=key)
        return stop, None
    if mode == "Address":
        query = st.text_input(label, placeholder=tr("Street and house number"), key=key+"_query")
        matches = addresses(query) if query.strip() else []
        if not matches:
            if query.strip():
                st.info(tr("Address not found. Try another spelling or a stop."))
            return None, None
        selected = st.selectbox(tr("Choose address"), [m["label"] for m in matches],
                                index=None, key=key+"_address")
        return None, next((m["pos"] for m in matches if m["label"] == selected), None)
    st.caption(tr("One-time location for this search. Switch to Stop to clear it."))
    result = locate(key="city_gps", data=dict(label=tr("Use my location"), wait=tr("Locating…")),
                    on_location_change=lambda: None)
    location = result.location
    if not location:
        return None, None
    if location.get("error"):
        st.warning(tr("Location unavailable. Allow access on HTTPS or localhost, or use an address."))
        return None, None
    lon, lat = location["pos"]
    if not (57.05 <= lon <= 57.35 and 50.18 <= lat <= 50.40):
        st.warning(tr("Outside Aktobe. Choose an address or stop."))
        return None, None
    st.caption(tr("Location accuracy ±{m} m", m=location["accuracy"]))
    return None, [lon, lat]


def selection(db, names):
    start, origin = endpoint(names, True)
    end, destination = endpoint(names, False)
    limit = st.selectbox(tr("Maximum transfers"), [0, 1, 2], index=2, key="city_limit")
    labels = {k: tr(v) for k, v in zip(["fastest", "cheapest", "comfortable"],
                                        ["Fastest", "Cheapest", "Fewest transfers, then least walking"])}
    priority = st.radio(tr("Route priority"), list(labels), format_func=labels.get,
                        horizontal=True, index=1, key="city_priority")
    if not (start or origin) or not (end or destination):
        return None, False
    if start == end and origin == destination:
        st.warning(tr("Select different stops for departure and arrival."))
        return None, False
    result = db.request("POST", "/api/city/journey", json=dict(
        start=start, end=end, origin=origin, destination=destination,
        max_transfers=limit, priority=priority))
    for point, side, title in [(origin, "starts", "Nearby departure stops"),
                               (destination, "ends", "Nearby arrival stops")]:
        if point:
            st.write(tr(title))
            if not result[side]:
                st.warning(tr("No mapped stops within 2 km."))
            for item in result[side]:
                suffix = " · " + tr("Approximate location") if item["estimate"] else ""
                st.caption(tr("{name} · {m} m straight-line", name=item["name"], m=item["meters"]) + suffix)
    return result["journey"], True


def timing(trip):
    st.write(tr("≈ {total} min · Ride {ride} · Walk {walk} · Wait {wait}",
                total=trip["minutes"], ride=trip["ride_minutes"], walk=trip["walk_minutes"],
                wait=trip["wait_minutes"]))
    if trip["approach_m"] or trip["exit_m"]:
        st.caption(tr("Walk to {first} ≈ {a} m · From {last} ≈ {b} m",
                      first=trip["legs"][0]["stops"][0], last=trip["legs"][-1]["stops"][-1],
                      a=trip["approach_m"], b=trip["exit_m"]))
    st.caption(tr("Estimates only. Wait 5 min per bus, unknown transfers 5 min. No live timetable."))
