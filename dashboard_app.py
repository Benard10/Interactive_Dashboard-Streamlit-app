import streamlit as st
import pandas as pd
import geopandas as gpd
import os
import plotly.express as px
from datetime import datetime, timedelta
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh
from db_queries import get_latest_db_timestamp, get_total_features_count, get_mappers_today_count, get_top_mappers_today, get_features_today_vs_yesterday, get_mapper_vertex_analysis, get_average_features_per_mapper, get_average_vertices_per_line_feature, get_features_per_hour_day_trend, get_vertices_per_sqkm_and_total_line_length, get_features_by_layer, get_unique_filter_values, load_layer
from utils import extract_names_from_email, get_most_recent_project_number
from database import get_engine, test_connection
from ui_components import display_mapping_statistics, display_charts, kpi_card

# --- Streamlit Config ---
st.set_page_config(page_title="Live Mapping Dashboard", layout="wide", page_icon="assets/ramani compass.jpg")
st.markdown("""
<style>
/* Adjust button font size and padding */

/* Reduce padding for the main content block */
.st-emotion-cache-z5fcl4 { /* This is a common class for the main content area in newer Streamlit versions */
    padding-top: 0rem;
    padding-right: 0.5rem;
    padding-left: 0.5rem;
    padding-bottom: 0.5rem;
}

/* Reduce font sizes for headers */
h1 {
    font-size: 1.8rem; /* Smaller h1 */
}

h2 {
    font-size: 1.3rem; /* Further reduced h2 */
}

h3 {
    font-size: 1.0rem; /* Further reduced h3 */
}

/* Specific Streamlit classes for main content area - keep for compatibility */
.reportview-container .main .block-container,
.css-1d391kg,
.css-18e3th9,
.css-1lcbmhc {
    padding-top: 0rem;
    padding-right: 0.5rem;
    padding-left: 0.5rem;
    padding-bottom: 0.5rem;
}

/* Further reduce padding for columns if needed */
.st-emotion-cache-1c7y2o2 { /* This is a common class for columns */
    padding-left: 0.2rem;
    padding-right: 0.2rem;
}

/* Reduce top margin for captions to bring them closer to the previous element */
.st-emotion-cache-z5fcl4 p { /* This targets p tags within the main content area, which includes st.caption */
    margin-top: -0.1rem; /* Adjust this value as needed */
}

</style>""", unsafe_allow_html=True)

# --- Constants ---
# Define a constant for the OpenStreetMap style to prevent re-creation on each render.
OSM_STYLE = {
    "version": 8,
    "sources": {
        "osm-tiles": {"type": "raster", "tiles": ["https://a.tile.openstreetmap.org/{z}/{x}/{y}.png"], "tileSize": 256}
    },
    "layers": [{"id": "osm-tiles", "type": "raster", "source": "osm-tiles", "minzoom": 0, "maxzoom": 19}],
}

@st.cache_data
def create_leaflet_map_html(_gdf: gpd.GeoDataFrame, google_api_key: str | None) -> tuple[str, bool]:
    """
    Generates the HTML for a Leaflet map with data injected.

    Args:
        _gdf: A GeoDataFrame containing the data to display.
        google_api_key: Google Maps API key for the satellite layer. Can be None.
    
    Returns:
        A tuple containing the HTML string for the map and a boolean indicating if data is present.
    """
    has_data = not _gdf.empty and 'geom' in _gdf.columns and not _gdf['geom'].is_empty.all()
    geojson_data = 'null'
    if has_data:
        # Ensure data is in WGS84 for Leaflet
        gdf_wgs84 = _gdf.to_crs(epsg=4326)

        # Simplify geometries to reduce data size before sending to the browser.
        # A tolerance of 0.0001 degrees is a reasonable starting point for simplification.
        gdf_wgs84['geom'] = gdf_wgs84['geom'].simplify(0.0001)

        # Convert datetime columns to string to prevent JSON serialization errors
        for col in gdf_wgs84.select_dtypes(include=["datetime64[ns]", "datetime64[ns, UTC]"]).columns:
            gdf_wgs84[col] = gdf_wgs84[col].astype(str)
        
        geojson_data = gdf_wgs84.to_json()

    # Construct an absolute path to the template file to avoid CWD issues.
    template_path = os.path.join(os.path.dirname(__file__), "leaflet_map_template.html")
    try:
        with open(template_path, "r") as f:
            html_template = f.read()
    except FileNotFoundError:
        st.error(f"Error: `{template_path}` not found. The map cannot be displayed.")
        return "", False

    # Pass the key as a string, or an empty string if it's None
    api_key_str = google_api_key if google_api_key else ""
    map_html = html_template.replace("__GEOJSON_DATA__", geojson_data).replace("__GOOGLE_API_KEY__", api_key_str)
    return map_html, has_data

# --- Main App Logic ---

# --- Test DB Connection ---
engine = get_engine()
is_connected, message = test_connection(engine)
if is_connected:
    st.sidebar.markdown('**DB Connection** <span style="color:green; margin-left: 10px;">●</span> Connected', unsafe_allow_html=True)
else:
    st.sidebar.markdown('**DB Connection** <span style="color:red; margin-left: 10px;">●</span> Disconnected', unsafe_allow_html=True)
    st.sidebar.caption(message)

# --- Start of Filter UI and Data Loading Call ---
st.sidebar.subheader("Filters")

# Initialize session state for filters if they don't exist
if 'layer' not in st.session_state:
    st.session_state.layer = "All"
if 'sub_filters' not in st.session_state:
    st.session_state.sub_filters = []
if 'date_from' not in st.session_state:
    st.session_state.date_from = None
if 'date_to' not in st.session_state:
    st.session_state.date_to = None

# In the sidebar, create a dropdown to select the primary layer.
layer_options = ["All", "Points", "Lines", "Polygons"]
layer_index = layer_options.index(st.session_state.layer) if st.session_state.layer in layer_options else 0

# Store the previous layer to detect changes
previous_layer = st.session_state.layer

st.session_state.layer = st.sidebar.selectbox("Select Layer", layer_options, index=layer_index)

# If the layer has changed, reset the sub-filters
if st.session_state.layer != previous_layer:
    st.session_state.sub_filters = []

# This block creates a dynamic, dependent filter.
if st.session_state.layer != "All":
    # Fetch the unique options for the selected layer's sub-filter from the database.
    filter_options = get_unique_filter_values(st.session_state.layer)
    
    # If any options are returned, display the multi-select widget.
    if filter_options:
        st.session_state.sub_filters = st.sidebar.multiselect(
            "Filter by Feature Type(s)", 
            options=filter_options,
            default=st.session_state.sub_filters
        )
else:
    st.session_state.sub_filters = []


# Add date range filters.
st.session_state.date_from = st.sidebar.date_input("From Date", value=st.session_state.date_from)
st.session_state.date_to = st.sidebar.date_input("To Date", value=st.session_state.date_to)

# --- Page Navigation ---
st.sidebar.markdown("---")
selected_page = st.sidebar.radio("Navigate", ["Mapping Statistics", "Map View"])

# Call the backend function to load data using all the selected filters.
df = load_layer(st.session_state.layer, st.session_state.date_from, st.session_state.date_to, tuple(st.session_state.sub_filters))

# --- End of Filter UI and Data Loading Call ---

# Apply name extraction
if not df.empty and 'created_by' in df.columns:
    df['mapper_name'] = df['created_by'].apply(extract_names_from_email)
else:
    df['mapper_name'] = pd.Series(dtype='str')


# Define the list of excluded mappers
EXCLUDED_MASTERS = ['Hyline Asiago', 'Joseph Kamau', 'Josphat Wachira', 'Benard Okello', 'Patsy Muringo', 'Helen Mbithi']

# Filter out excluded mappers from the DataFrame
if not df.empty:
    df = df[~df['mapper_name'].isin(EXCLUDED_MASTERS)]

# Get the most recent project number for display next to title
most_recent_project_number = get_most_recent_project_number(df)

if selected_page == "Mapping Statistics":
    col_title, col_project_num, col_refresh = st.columns([0.6, 0.3, 0.1])
    with col_title:
        col_img, col_text = st.columns([0.1, 0.9])
        with col_img:
            pass
        with col_text:
            st.markdown("<h2 style='margin-left: -120px; margin-top: -60px; margin-bottom: 0px;'>Live Mapping Analytics</h2>", unsafe_allow_html=True)
            st.markdown(f"<div style='margin-left: -120px; font-size: 0.8rem; color: gainsboro;'>Last refreshed: {datetime.now().strftime('%Y-%m-%d | %I:%M:%S %p')}</div>", unsafe_allow_html=True)
    with col_project_num:
        st.markdown(f"<h3 style='text-align: right; color: grey; padding-right: 15px; margin-top: -70px;'>Project No.: Crawford {most_recent_project_number}</h3>", unsafe_allow_html=True)
    with col_refresh:
        # Auto-refresh every 30 minutes
        st_autorefresh(interval=1800000, key="data_refresh")

    # --- KPIs ---
    st.subheader("Mapping Statistics")

    # --- KPI Calculations ---
    today = datetime.today().date()
    yesterday = today - timedelta(days=1)

    # Filter data for today and yesterday
    if not df.empty and 'created_at' in df.columns:
        today_df = df[pd.to_datetime(df['created_at']).dt.date == today]
        yesterday_df = df[pd.to_datetime(df['created_at']).dt.date == yesterday]
    else:
        today_df = gpd.GeoDataFrame()
        yesterday_df = gpd.GeoDataFrame()


    # Total Features
    total_features = len(df)

    # Mappers Today
    mappers_today = today_df['mapper_name'].nunique() if not today_df.empty else 0

    # Features Today vs Yesterday
    features_today_count = len(today_df)
    features_yesterday_count = len(yesterday_df)
    features_delta = features_today_count - features_yesterday_count

    # Cumulative Average
    if not df.empty:
        # Exclude 'Unknown' mapper for average calculation
        mapper_filtered_df = df[df['mapper_name'] != 'Unknown']
        if not mapper_filtered_df.empty:
            # Cumulative average for all time
            average_count = mapper_filtered_df.groupby("mapper_name").size().mean()
        else:
            average_count = 0
    else:
        average_count = 0

    # For the functions that take sub_layer, we need to decide what to do when multiple sub_filters are selected.
    # For now, we'll pass the first sub_filter if it exists, otherwise 'All'.
    # This might need refinement based on desired behavior.
    display_sub_layer = st.session_state.sub_filters[0] if st.session_state.sub_filters else 'All'

    avg_features_per_mapper = get_average_features_per_mapper(st.session_state.layer, display_sub_layer)
    features_trend_df = get_features_per_hour_day_trend(st.session_state.layer, display_sub_layer)
    vertices_density_data = get_vertices_per_sqkm_and_total_line_length(display_sub_layer)
    vertices_per_sqkm = vertices_density_data['vertices_per_sqkm']
    total_line_length_km = vertices_density_data['total_line_length_km']

    vertices_density_ratio = 0
    if total_line_length_km > 0:
        vertices_density_ratio = vertices_per_sqkm / total_line_length_km

    col1, col2, col3, col4, col5, col6 = st.columns([0.6, 0.6, 0.6, 0.6, 0.8, 0.6])

    with col1:
        st.markdown(kpi_card("Total Features", f"{total_features:,}", "#1f77b4"), unsafe_allow_html=True)

    with col2:
        st.markdown(kpi_card("Mappers (Today)", f"{mappers_today}", "#ff7f0e"), unsafe_allow_html=True)

    with col3:
        delta_str = f"{features_delta:+,}"
        color = "green" if features_delta >= 0 else "red"
        arrow = "&uarr;" if features_delta >= 0 else "&darr;"
        sub_value = f'<p style="text-align: center; color: {color}; font-size: 16px; margin: 0;">{arrow} {delta_str}</p>'
        st.markdown(kpi_card("Features Today vs Yesterday", f"{features_today_count:,}", "#2ca02c", sub_value=sub_value), unsafe_allow_html=True)

    with col4:
        st.markdown(kpi_card("Avg Features/Mapper (Today)", f"{avg_features_per_mapper['today']:.0f}", "#1f77b4"), unsafe_allow_html=True)

    with col5:
        # Custom two-half KPI card
        custom_kpi_html = f"""
        <div style="border: 1px solid #e6e6e6; border-top: 5px solid #2ca02c; border-radius: 5px; padding: 5px; background-color: #ffffff; height: 100%;">
            <div style="display: flex; height: 100%;">
                <div style="flex: 1; padding-right: 5px; border-right: 1px solid #e6e6e6;">
                    <div style="font-size: 14px; font-weight: bold; color: #333333; text-align: center;">Line Vertices/km²</div>
                    <div style="padding: 5px 0px 0px 0px;">
                        <h2 style="text-align: center; font-size: 24px; margin: 0; color: #333333;">{vertices_per_sqkm:.2f}</h2>
                    </div>
                </div>
                <div style="flex: 1; padding-left: 5px;">
                    <div style="font-size: 14px; font-weight: bold; color: #333333; text-align: center;">Line Length (km)</div>
                    <div style="padding: 5px 0px 0px 0px;">
                        <h2 style="text-align: center; font-size: 24px; margin: 0; color: #333333;">{total_line_length_km:,.2f}</h2>
                    </div>
                </div>
            </div>
        </div>
        """
        st.markdown(custom_kpi_html, unsafe_allow_html=True)

    with col6:
        st.markdown(kpi_card("Cumulative Average", f"{average_count:,.2f}", "#d62728"), unsafe_allow_html=True)

    # The display_mapping_statistics and display_charts functions might need to be adjusted
    # if they rely on a specific structure of filtered_df that is no longer available.
    # For now, we pass the main df and the display_sub_layer.
    top_mappers_data = display_mapping_statistics(df, df, st.session_state.layer, display_sub_layer)
    if st.session_state.layer in ('All', 'Lines'):
        vertex_analysis_df = get_mapper_vertex_analysis(display_sub_layer, EXCLUDED_MASTERS)
    else:
        vertex_analysis_df = pd.DataFrame()
    display_charts(df, df, st.session_state.layer, display_sub_layer, top_mappers_data, vertex_analysis_df)

    # Group by created_at (date only) and mapper_name, then count features
    if not df.empty and 'created_at' in df.columns:
        df['created_date'] = pd.to_datetime(df['created_at']).dt.date
        features_per_day = df.groupby(['created_date', 'mapper_name']).size().reset_index(name='feature_count')

        # Filter data to start from a specific date
        start_date = pd.to_datetime('2025-09-03').date()
        features_per_day = features_per_day[features_per_day['created_date'] >= start_date]

        # Create the line chart
        fig = px.line(
            features_per_day,
            x="created_date",
            y="feature_count",
            color="mapper_name",
            title="Features Created Per Day by Mapper (from Sep 3, 2025)",
            line_shape="spline"
        )

        st.plotly_chart(fig, use_container_width=True)

elif selected_page == "Map View":
    st.markdown("<h2 style='margin-top: -60px; margin-bottom: -10px;'>Features Map View</h2>", unsafe_allow_html=True)

    maximize_view = st.toggle('Maximize Map View')

    if maximize_view:
        # Hide sidebar and set container to maximized class
        st.markdown("""
            <style>
                [data-testid="stSidebar"] { display: none; }
            </style>
        """, unsafe_allow_html=True)
        map_height = 800
    else:
        map_height = 600

    # --- Create or retrieve the cached Folium map ---
    # We are defaulting to OpenStreetMap, so no Google Maps API key is needed.
    map_html, has_data = create_leaflet_map_html(df, None)

    if has_data:
        components.html(map_html, height=map_height)
    else:
        st.info("No geodata available to display on the map for the current selection.")
