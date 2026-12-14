"""Passenger View Component.

Features:
- Multimodal journey search across Bus, Train, and Taxi.
- Unified single ticket purchase with mock payment gateway.
- Digital Single Journey Pass with dynamic QR code.
- Real-time Dynamic Disruption Recovery alerts and rescheduled taxi indicators.
- WCAG 2.1 AA semantic HTML, ARIA live regions, and screen-reader support.
"""

import streamlit as st
from datetime import datetime, time, timedelta, timezone
from html import escape
from uuid import uuid4

from app.timeutils import local_time, AKTOBE_TZ, utc_from_local, departure_at
from app.client import ACTIVE, cancel_booking, create_passenger_booking, get_all_locations
from app.services.qr_generator import generate_qr_code_image
from app.views.i18n import booking_error, money, tr
from app.views.speech import route_step


def _journey_card(journey: dict) -> str:
    segments = journey["segments"]
    modes = ' <span aria-hidden="true">&rarr;</span> '.join(
        f'<span class="maas-mode {mode}">{escape(tr(mode.title()))}</span>'
        for mode in (escape(value, quote=True) for value in journey["modes"])
    )
    timeline = []
    for segment in segments:
        if segment["minimum_transfer_minutes"] is not None:
            transfer = tr(
                "Transfer at {stop}: {available} min available, {needed} min needed",
                stop=tr(segment["origin"]),
                available=segment["transfer_buffer_minutes"], needed=segment["minimum_transfer_minutes"],
            )
            timeline.append(
                f'<li class="maas-walk">{escape(transfer)}'
                f' <span class="maas-muted">({escape(tr(segment["transfer_source"]))})</span></li>'
            )
        mode = escape(segment["transport_type"].lower(), quote=True)
        origin = escape(tr(segment["origin"]))
        destination = escape(tr(segment["destination"]))
        route = escape(tr(segment["platform_or_vehicle"]))
        operator = escape(tr(segment["operator_name"]))
        timeline.append(
            f'<li class="maas-leg {mode}"><strong>{escape(tr(segment["transport_type"].title()))}: {segment["departure_str"]} {origin}'
            f' &rarr; {segment["arrival_str"]} {destination}</strong>'
            f'<p class="maas-muted">{route} &middot; {operator} &middot; {money(segment["price"])}</p></li>'
        )

    transfers = journey["transfers_count"]
    transfer_label = tr("{count} transfer" if transfers == 1 else "{count} transfers", count=transfers)
    duration = tr("{minutes} min", minutes=journey["total_duration_minutes"])
    return (
        f'<article class="maas-card" aria-label="{escape(tr("Journey details"), quote=True)}"><header><div>'
        f'<h3 class="maas-time">{journey["departure_str"]}&ndash;{journey["arrival_str"]}</h3>'
        f'<div class="maas-muted">{duration} &middot; {transfer_label}</div>'
        f'<div class="maas-modes">{modes}</div></div>'
        f'<div class="maas-price">{money(journey["total_price"])}</div></header>'
        f'<ol class="maas-timeline" aria-label="{escape(tr("Itinerary"), quote=True)}">{"".join(timeline)}</ol></article>'
    )


def _search(db) -> list[dict] | None:
    locations = get_all_locations(db)
    if len(locations) < 2:
        st.info(tr("Add at least two stops to the timetable to search for trips."))
        return None

    with st.container(border=True):
        st.subheader(tr("Find a route"))
        from_col, to_col = st.columns(2)
        demo_origin = "Central Market"
        demo_destination = "11th Microdistrict"
        origin_index = locations.index(demo_origin) if demo_origin in locations else 0
        destination_index = locations.index(demo_destination) if demo_destination in locations else 1
        stop_labels = {location: tr(location) for location in locations}
        origin = from_col.selectbox(
            tr("From"), locations, index=origin_index, key="p_origin", format_func=stop_labels.__getitem__,
        )
        with to_col:
            destination = st.selectbox(
                tr("To"), locations, index=destination_index, key="p_destination", format_func=stop_labels.__getitem__,
            )
            # F01: Place luggage and mobility pace chips directly beneath the destination input.
            pace_col1, pace_col2 = st.columns(2)
            heavy_luggage = pace_col1.checkbox(tr("Heavy luggage"), key="p_luggage")
            reduced_mobility = pace_col2.checkbox(tr("Allow more walking time"), key="p_mobility")
            st.caption(tr("These options increase the minimum time needed for transfers."))
        now = datetime.now(AKTOBE_TZ)
        future = [departure_at(route) for route in db.segments()
                  if route.origin == origin and departure_at(route) > datetime.utcnow() and route.status.lower() != "cancelled"]
        default_day = (min(future).replace(tzinfo=timezone.utc).astimezone(AKTOBE_TZ).date()
                       if future else now.date())
        date_col, time_col = st.columns(2)
        day = date_col.date_input(tr("Departure date"), value=default_day, min_value=now.date(), key="p_date")
        clock = time_col.time_input(tr("Depart after"), value=time(0), key="p_time")
        st.caption(tr("Times are shown in Aktobe time (UTC+5)."))
        taxi_col, transfer_col = st.columns(2, vertical_alignment="center")
        include_taxi = taxi_col.checkbox(tr("Include taxi"), value=True, key="p_taxi")
        max_transfers = transfer_col.selectbox(tr("Maximum transfers"), [0, 1, 2], index=2, key="p_transfers")
        sort_labels = {key: tr(label) for key, label in {"duration": "Shortest journey", "price": "Lowest fare", "departure": "Earliest departure"}.items()}
        sort_by = st.selectbox(tr("Sort routes"), ["duration", "price", "departure"],
                              format_func=sort_labels.__getitem__,
                              key="p_sort")

    if origin == destination:
        st.warning(tr("Select different stops for departure and arrival."))
        return None
    return db.request("GET", "/api/routes", params={
        "origin": origin, "destination": destination, "departure_date": day.isoformat(),
        "departure_time": clock.isoformat(), "sort_by": sort_by, "include_taxi": include_taxi,
        "max_transfers": max_transfers, "heavy_luggage": heavy_luggage, "reduced_mobility": reduced_mobility,
    })["journeys"]



def _select_journey(journeys: list[dict]) -> dict | None:
    if not journeys:
        st.info(tr("No routes match these stops and transfer options."))
        return None
    st.subheader(tr("Available routes"))
    st.html(f'<p role="status" aria-live="polite">{tr("Routes found: {count}", count=len(journeys))}</p>')
    labels = {}
    options = {}
    for journey in journeys:
        key = tuple(journey["segment_ids"])
        options[key] = journey
        mode_label = " / ".join(tr(mode.title()) for mode in journey["modes"])
        duration = tr("{minutes} min", minutes=journey["total_duration_minutes"])
        labels[key] = (
            f"{journey['departure_str']}–{journey['arrival_str']}  ·  "
            f"{duration}  ·  {money(journey['total_price'])}  ·  "
            f"{mode_label}"
        )
    selected = st.radio(tr("Select a route"), list(options), format_func=labels.__getitem__)
    return options[selected]


def _checkout(db, user_id: int, journey: dict) -> None:
    segment_key = "_".join(map(str, journey["segment_ids"]))
    book_label = tr("Book trip")
    if st.button(f"{book_label} · {money(journey['total_price'])}", key=f"book_{segment_key}", type="primary"):
        st.session_state["checkout"] = (journey["segment_ids"], str(uuid4()), journey["total_price"])

    pending = st.session_state.get("checkout")
    if not pending or pending[0] != journey["segment_ids"]:
        return
    with st.container(border=True):
        st.subheader(tr("Confirm booking"))
        st.write(tr("Total: {amount} for one passenger.", amount=money(pending[2])))
        st.caption(tr("Simulated payment. No card details required."))
        confirm, back = st.columns(2)
        if confirm.button(tr("Confirm simulated payment"), type="primary", key=f"pay_{segment_key}"):
            try:
                booking = create_passenger_booking(
                    db=db, user_id=user_id, segment_ids=pending[0],
                    checkout_id=pending[1], expected_total=pending[2],
                    heavy_luggage=journey.get("heavy_luggage", False),
                    reduced_mobility=journey.get("reduced_mobility", False),
                )
            except ValueError as error:
                st.error(booking_error(error))
            else:
                del st.session_state["checkout"]
                st.session_state["just_booked_ref"] = booking.booking_reference
                st.rerun()
        if back.button(tr("Back to route"), key=f"back_{segment_key}"):
            del st.session_state["checkout"]
            st.rerun()


def render_passenger_ui(db, current_user) -> None:
    modes = '<li class="maas-connector" aria-hidden="true"></li>'.join(
        f'<li><b aria-hidden="true">{marker}</b>{tr(mode)}</li>'
        for marker, mode in (("B", "Bus"), ("R", "Rail"), ("T", "Taxi"))
    )
    st.html(
        '<header class="maas-hero"><div>'
        f'<div class="maas-brand">LezdeZheT &middot; {tr("Aktobe")}</div>'
        f'<h1>{tr("Plan your journey")}</h1>'
        f'<p>{tr("Compare routes and book one pass for the whole trip.")}</p></div>'
        f'<ul class="maas-network" aria-label="{escape(tr("Supported transport modes"), quote=True)}">{modes}</ul></header>'
    )
    st.caption("Asia/Aqtobe · UTC+5")
    tabs = st.tabs([tr("Demo trips"), tr("My passes"), tr("Aktobe buses")])
    with tabs[2]:
        _city_search(db)
    with tabs[0]:
        if reference := st.session_state.pop("just_booked_ref", None):
            st.success(tr("Trip booked. Your QR is in My passes. Reference: {reference}.", reference=reference))
        search_col, detail_col = st.columns([1, 1.15], gap="large")
        with search_col:
            journeys = _search(db)
            journey = _select_journey(journeys) if journeys is not None else None
        with detail_col:
            if journey:
                st.subheader(tr("Journey details"))
                st.html(_journey_card(journey))
                _checkout(db, current_user.id, journey)

    with tabs[1]:
        st.subheader(tr("Single Journey Passes"))
        if refund := st.session_state.pop("refund_message", None):
            st.success(refund)
        bookings = db.bookings()
        if not bookings:
            st.info(tr("Your confirmed trips will appear here."))

        for booking in bookings:
            ordered = list(booking.legs)
            needs_help = any(leg.segment_status == "missed_connection" for leg in ordered)
            receipt = booking.receipt
            status = booking.status.lower()
            if status in ACTIVE and ordered and not needs_help and ordered[-1].arrival_time <= datetime.utcnow():
                status = "completed"

            with st.container(border=True):
                if status in ACTIVE and receipt:
                    details, qr_column = st.columns([2, 1], gap="medium")
                else:
                    details = st.container()
                    qr_column = None
                with details:
                    st.markdown(f"### {booking.booking_reference}\n{tr(status.title())}")
                    city_ticket = any(leg.route_segment.route_name.endswith("· DEMO") for leg in ordered)
                    if city_ticket:
                        st.warning(tr("Demo QR only. Not valid for travel or real payment."))
                    if receipt:
                        st.write(tr("Simulated payment: {amount}", amount=money(receipt.paid_cents / 100)))
                    if receipt and receipt.refund_cents is not None:
                        st.write(tr("Simulated refund: {amount}", amount=money(receipt.refund_cents / 100)))
                    if status == "rescheduled":
                        # F02 + WCAG 2.1 AA: aria-live="polite" disruption alert region with explicit 0 KZT badge
                        fee_badge = escape(tr("No Extra Fee (0 KZT)"))
                        st.html(
                            f'<div role="region" aria-live="polite" aria-label="{escape(tr("Disruption update"), quote=True)}">'
                            f'<span class="maas-fee-badge">{fee_badge}</span></div>'
                        )
                        st.success(tr("No Extra Fee (0 KZT)"))
                        if needs_help:
                            st.warning(tr("Missed connection: assistance required. No replacement is confirmed yet."))
                        else:
                            st.info(tr("Your connecting schedule was adjusted without a rebooking fee."))
                    if ordered:
                        items_html = []
                        for segment in ordered:
                            new_pickup = local_time(segment.scheduled_pickup_time)
                            old_pickup = local_time(segment.route_segment.departure_time)
                            step_text = route_step(
                                segment.route_segment.transport_type,
                                new_pickup,
                                segment.route_segment.origin,
                                local_time(segment.arrival_time),
                                segment.route_segment.destination,
                            )
                            if city_ticket:
                                step_text = segment.route_segment.route_name + " · " + step_text
                            seg_status_label = tr(segment.segment_status.replace("_", " ").title())
                            # F02: Show strikethrough old pickup time beside the new time when rescheduled/delayed
                            if segment.scheduled_pickup_time != segment.route_segment.departure_time:
                                time_diff = (
                                    f' <span class="maas-muted">(<del aria-label="{escape(tr("Previous pickup time"), quote=True)}">'
                                    f'{escape(old_pickup)}</del> &rarr; <strong>{escape(new_pickup)}</strong>)</span>'
                                )
                            else:
                                time_diff = ""
                            items_html.append(
                                f"<li>{escape(step_text)}{time_diff} &mdash; <span>{escape(seg_status_label)}</span></li>"
                            )
                        st.html(
                            f'<section aria-label="{escape(tr("Itinerary"), quote=True)}">'
                            f'<h4>{escape(tr("Itinerary"))}</h4><ol>{"".join(items_html)}</ol></section>'
                        )
                if qr_column is not None:
                    with qr_column:
                        qr = generate_qr_code_image(booking.qr_code_payload)
                        qr_alt = tr(
                            "Single Journey Pass QR code for {ref}, status {status}",
                            ref=booking.booking_reference,
                            status=tr(status.title()),
                        )
                        # F03: Compact SJP pass layout with segment boarding times visible directly below QR code
                        boarding_chips = "".join(
                            f'<span class="maas-pass-chip">{escape(tr(leg.route_segment.transport_type.title()))} '
                            f'{escape(local_time(leg.scheduled_pickup_time))}</span>'
                            for leg in ordered
                        )
                        st.html(
                            f'<div class="maas-pass" role="region" aria-label="{escape(qr_alt, quote=True)}">'
                            f'<img src="{qr}" width="136" alt="{escape(qr_alt, quote=True)}">'
                            f'<div class="maas-pass-times" aria-label="{escape(tr("Boarding times"), quote=True)}">{boarding_chips}</div>'
                            f'</div>'
                        )
                        with st.expander(tr("Pass code")):
                            st.code(booking.qr_code_payload)
                if status in ACTIVE and ordered and ordered[0].scheduled_pickup_time > datetime.utcnow():
                    with st.expander(tr("Cancel booking")):
                        # F05: Clear passenger copy instead of technical rollback wording
                        st.caption(tr("Simulated refund · 100% at 24h or more, 50% at 2–24h, 0% under 2h." if city_ticket else "Cancel trip and return full simulated fare"))
                        if st.button(tr("Confirm cancellation"), key=f"cancel_{booking.id}"):
                            try:
                                cents = cancel_booking(db, current_user.id, booking.id)
                            except ValueError as error:
                                st.error(booking_error(error))
                            else:
                                if st.session_state.get("city_receipt") == booking.booking_reference:
                                    st.session_state.pop("city_order", None)
                                st.session_state["refund_message"] = (
                                    tr("Booking cancelled. Simulated refund: {amount}.", amount=money(cents / 100))
                                )
                                st.rerun()


def _city_search(db):
    st.subheader(tr("Aktobe buses"))
    st.caption(tr("Route diagrams only. Times, platforms and fares are not verified."))
    routes = db.request("GET", "/api/city/routes")
    names = sorted({name for route in routes for name in route["stops"]})
    if len(names) < 2:
        st.info(tr("Add at least two stops to the timetable to search for trips."))
        return
    from app.views.city_search import selection, timing
    from app.views.timetable import board, schedule
    board(db, routes)
    trip, searched = selection(db, names)
    if searched:
        if trip:
            schedule(db, trip)
            st.caption(tr("Route comparison before choosing a departure"))
            timing(trip)
            st.subheader(tr("Estimated fare per journey") + " ≈ " + money(trip["estimate_kzt"]))
            for i, leg in enumerate(trip["legs"]):
                stops = leg["stops"]
                if i:
                    st.info(tr("Change buses at {stop}", stop=stops[0]))
                    walk = trip["walks"][i-1]
                    if walk["meters"] is None:
                        st.caption(tr("Walking path unknown. Check the boarding side."))
                    elif walk["meters"] == 0:
                        st.caption(tr("Same mapped stop. Check the boarding side."))
                    else:
                        st.caption(tr("Estimated walk: {meters} m · {minutes} min",
                                      meters=walk["meters"], minutes=walk["minutes"]))
                st.write(f"**№ {leg['number']} · {stops[0]} → {stops[-1]}** · ≈ {money(leg['estimate_kzt'])}")
                st.write(" → ".join(stops))
            st.markdown(f"[{tr('Fare estimate source')}]({routes[0]['fare_source']})")
        else:
            st.info(tr("No routes match these stops and transfer options."))
    from app.views.city_map import render_map
    render_map(routes, trip)
    for route in routes:
        with st.expander(f"№ {route['number']} · {route['stops'][0]}"):
            st.write(" → ".join(route["stops"]))
            st.markdown(f"[{'Bustime' if 'busti.me' in route['source'] else '2GIS'} · {route['checked']}]({route['source']})")
