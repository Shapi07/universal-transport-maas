"""Estimated road and pedestrian paths between directional reference points."""
from app.services.city import PATHS, PLATFORMS

import pydeck as pdk
import streamlit as st

from app.views.i18n import tr

POINTS = {p["name"] for p in PLATFORMS.values()}
COLORS = {"8": [9, 91, 198], "15": [158, 45, 163], "22": [185, 43, 64],
          "24": [0, 122, 76], "46": [0, 112, 128],
          "7": [43, 95, 180], "14": [154, 66, 30], "16": [90, 84, 176],
          "20": [35, 119, 81], "27": [150, 75, 99], "28": [22, 122, 157],
          "40": [74, 92, 141], "45": [113, 61, 161], "48": [92, 100, 26],
          "51": [181, 76, 9], "51А": [80, 56, 210]}


def map_data(legs):
    transfers = {leg["stops"][0] for leg in legs[1:]}
    markers, links, missing = {}, [], {}
    for leg in legs:
        number = leg["number"]
        first = leg.get("start_index", 0)
        previous = None
        for offset, stop in enumerate(leg["stops"]):
            key = f"{number}/{first + offset}"
            point = PLATFORMS.get(key)
            if not point or point["name"] != stop:
                missing[stop] = None
                continue
            position = point["pos"]
            transfer = stop in transfers
            marker = markers.setdefault((stop, *position), dict(
                position=position, name=stop, numbers=[], transfer=transfer, source=point,
                color=[248, 161, 15] if transfer else COLORS[number],
                radius=10 if transfer else 5))
            if number not in marker["numbers"]:
                marker["numbers"].append(number)
            if previous:
                index, origin = previous
                gap = first + offset > index + 1
                edge = f"{number}/{index}" + (f">{first + offset}" if gap else "")
                road = PATHS["roads"].get(edge)
                if position != origin:
                    links.append(dict(path=[origin, *(road or []), position],
                                      estimate=gap or not road,
                                      color=[125, 133, 151] if gap or not road else COLORS[number]))
            previous = first + offset, position
    return list(markers.values()), links, list(missing)


def render_map(routes, trip):
    choices = (["trip"] if trip else []) + [r["number"] for r in routes]
    journey_label = tr("Your journey")
    selected = st.selectbox(tr("Bus map"), choices, key="city_map",
                            format_func=lambda n: journey_label if n == "trip" else "№ " + n)
    legs = trip["legs"] if selected == "trip" else [r for r in routes if r["number"] == selected]
    markers, links, missing = map_data(legs)
    walks = trip["walks"] if selected == "trip" else []
    if markers:
        if any(link["estimate"] for link in links):
            st.caption("⚪ " + tr("Approximate location"))
        for m in markers:
            m["label"] = m["name"] + " · № " + ", ".join(m["numbers"])
            if m["transfer"]:
                m["label"] += " · " + tr("Transfer")
            if m["source"].get("estimate"):
                m["label"] += " · " + tr("Approximate location")
        estimates = sorted({m["name"] for m in markers if m["source"].get("estimate")})
        if estimates:
            st.caption(tr("Approximate location") + " · " + ", ".join(estimates))
        positions = [m["position"] for m in markers]
        focus = {walk["stop"]: walk["path"] for walk in walks if walk["path"]}
        if focus:
            overview = tr("Full journey")
            selected_view = st.radio(tr("Map view"), [overview, *focus], horizontal=True,
                                     key="walk_zoom")
            positions = focus.get(selected_view, positions)
        view = pdk.data_utils.compute_view(positions, view_proportion=0.75)
        view.zoom = min(view.zoom, 17)
        layers = [
            pdk.Layer("PathLayer", links, get_path="path", get_color="color",
                      get_width=4, width_units="pixels"),
            pdk.Layer("PathLayer", [w for w in walks if w["path"]], get_path="path",
                      get_color=[215, 88, 0], get_width=7, width_units="pixels"),
            pdk.Layer("ScatterplotLayer", markers, get_position="position", get_radius="radius",
                      radius_units="pixels", get_fill_color="color", stroked=True,
                      get_line_color=[255, 255, 255], line_width_min_pixels=2, pickable=True),
            pdk.Layer("TextLayer", [m for m in markers if m["transfer"]],
                      get_position="position", get_text="name", get_size=14,
                      get_pixel_offset=[0, -24], background=True, get_background_color=[255, 228, 157])
        ]
        st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_provider="carto",
                                 map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json", tooltip={"text": "{label}"}))
        st.caption(tr("Estimated road paths. Orange shows transfers and walking."))
        st.caption("© [OpenStreetMap](https://www.openstreetmap.org/copyright) · © [CARTO](https://carto.com/attributions)")
    if missing:
        st.caption(tr("Stops without coordinates") + " · " + ", ".join(missing))
    if markers:
        with st.expander(tr("Map points and sources")):
            for m in markers:
                point = m["source"]
                st.markdown(f"{m['label']} · [{point['label']}]({point['source']})")
