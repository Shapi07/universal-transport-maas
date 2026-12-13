"""Schematic links between OSM reference points, not vehicle tracks."""
import json
from pathlib import Path

import pydeck as pdk
import streamlit as st

from app.views.i18n import tr

POINTS = json.loads(Path(__file__).parents[1].joinpath("aktobe_osm.json").read_text(encoding="utf8"))
COLORS = {"8": [9, 91, 198], "15": [158, 45, 163], "22": [185, 43, 64],
          "24": [0, 122, 76], "46": [0, 112, 128]}


def map_data(legs):
    transfers = {leg["stops"][0] for leg in legs[1:]}
    markers, links, missing = {}, [], {}
    for leg in legs:
        number = leg["number"]
        previous = None
        for stop in leg["stops"]:
            point = POINTS.get(stop)
            if not point:
                missing[stop] = None
                previous = None
                continue
            position = [point["lon"], point["lat"]]
            transfer = stop in transfers
            marker = markers.setdefault(stop, dict(
                position=position, name=stop, numbers=[], transfer=transfer,
                color=[248, 161, 15] if transfer else COLORS[number],
                radius=11 if transfer else 6))
            if number not in marker["numbers"]:
                marker["numbers"].append(number)
            if previous:
                links.append(dict(path=[previous, position], color=COLORS[number]))
            previous = position
    return list(markers.values()), links, list(missing)


def render_map(routes, trip):
    choices = (["trip"] if trip else []) + [r["number"] for r in routes]
    journey_label = tr("Your journey")
    selected = st.selectbox(tr("Bus map"), choices, key="city_map",
                            format_func=lambda n: journey_label if n == "trip" else "№ " + n)
    legs = trip["legs"] if selected == "trip" else [r for r in routes if r["number"] == selected]
    markers, links, missing = map_data(legs)
    if markers:
        for m in markers:
            m["label"] = m["name"] + " · № " + ", ".join(m["numbers"])
            if m["transfer"]:
                m["label"] += " · " + tr("Transfer")
            if POINTS[m["name"]].get("landmark"):
                m["label"] += " · " + tr("Terminal landmark")
        view = pdk.data_utils.compute_view([m["position"] for m in markers], view_proportion=0.75)
        view.zoom = min(view.zoom, 15)
        layers = [
            pdk.Layer("PathLayer", links, get_path="path", get_color="color",
                      get_width=4, width_units="pixels"),
            pdk.Layer("ScatterplotLayer", markers, get_position="position", get_radius="radius",
                      radius_units="pixels", get_fill_color="color", stroked=True,
                      get_line_color=[255, 255, 255], line_width_min_pixels=2, pickable=True),
            pdk.Layer("TextLayer", [m for m in markers if m["transfer"]],
                      get_position="position", get_text="name", get_size=14,
                      get_pixel_offset=[0, -24], background=True, get_background_color=[255, 228, 157])
        ]
        st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_provider="carto",
                                 map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json", tooltip={"text": "{label}"}))
        st.caption(tr("Lines are schematic. Orange marks transfers. Airport marker is the terminal."))
        st.caption("© [OpenStreetMap](https://www.openstreetmap.org/copyright) · © [CARTO](https://carto.com/attributions)")
    if missing:
        st.caption(tr("Stops without coordinates") + " · " + ", ".join(missing))
    if markers:
        with st.expander(tr("Map points and sources")):
            for m in markers:
                point = POINTS[m["name"]]
                st.markdown(f"{m['label']} · [{point['label']}](https://www.openstreetmap.org/{point['osm']})")
