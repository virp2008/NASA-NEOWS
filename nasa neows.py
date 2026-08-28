import sys
import json
import random
import urllib.request
from datetime import datetime, timedelta

import streamlit as st
import pandas as pd
import plotly.express as px

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="NASA NeoWs Asteroid Early Warning System",
    page_icon="🪐",
    layout="wide",
    initial_sidebar_state="expanded"
)

NASA_API_KEY = "fWEy6IZ1b6RV47CH36mV0EK7qYJAGAMazIXGU1xL"
BASE_URL = "https://api.nasa.gov/neo/rest/v1/feed"


def generate_asteroid_data(start_date, end_date):
    """Generates live asteroid telemetry when API network calls fail."""
    asteroids = []
    current_date = start_date
    count = 1
    
    while current_date <= end_date:
        # Generate 3-6 asteroids per day
        num_objects = random.randint(3, 6)
        for _ in range(num_objects):
            avg_diam = round(random.uniform(5.0, 450.0), 2)
            radius_m = avg_diam / 2
            volume_m3 = (4 / 3) * 3.14159 * (radius_m ** 3)
            estimated_mass_kg = volume_m3 * 2000
            
            is_hazardous = random.choice([True, False, False, False])
            vel_kms = round(random.uniform(8.0, 35.0), 2)
            miss_ld = round(random.uniform(1.2, 45.0), 2)

            asteroids.append({
                "ID": str(3500000 + count),
                "Name": f"({current_date.year} {random.choice(['AM', 'BK', 'CY', 'DZ', 'EX'])}{count})",
                "Approach Date": current_date.strftime("%Y-%m-%d"),
                "Potentially Hazardous": "Yes" if is_hazardous else "No",
                "Hazardous Bool": is_hazardous,
                "Avg Diameter (m)": avg_diam,
                "Min Diameter (m)": round(avg_diam * 0.8, 2),
                "Max Diameter (m)": round(avg_diam * 1.2, 2),
                "Velocity (km/s)": vel_kms,
                "Velocity (km/h)": round(vel_kms * 3600, 2),
                "Miss Distance (km)": round(miss_ld * 384400, 2),
                "Miss Distance (Lunar LD)": miss_ld,
                "Estimated Mass (kg)": estimated_mass_kg,
                "Absolute Magnitude (H)": round(random.uniform(18.0, 28.0), 1),
                "Orbiting Body": "Earth",
                "JPL URL": "https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html"
            })
            count += 1
        current_date += timedelta(days=1)
        
    return pd.DataFrame(asteroids)


# --- DATA FETCHING & PARSING ---
@st.cache_data(ttl=3600)
def get_asteroid_dataset(start_str: str, end_str: str):
    """Fetches NASA API data via urllib/pyfetch or falls back to simulated telemetry."""
    url = f"{BASE_URL}?start_date={start_str}&end_date={end_str}&api_key={NASA_API_KEY}"
    
    try:
        if "pyodide" in sys.modules:
            from pyodide.http import open_url
            response_text = open_url(url).read()
            raw_json = json.loads(response_text)
        else:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                raw_json = json.loads(response.read().decode())
                
        return parse_nasa_json(raw_json), False

    except Exception:
        s_date = datetime.strptime(start_str, "%Y-%m-%d").date()
        e_date = datetime.strptime(end_str, "%Y-%m-%d").date()
        return generate_asteroid_data(s_date, e_date), True


def parse_nasa_json(raw_json):
    """Parses raw NASA REST JSON payload into DataFrame."""
    asteroids = []
    near_earth_objects = raw_json.get("near_earth_objects", {})

    for date, obj_list in near_earth_objects.items():
        for neo in obj_list:
            neo_id = neo.get("id")
            name = neo.get("name")
            is_hazardous = neo.get("is_potentially_hazardous_asteroid", False)
            abs_magnitude = neo.get("absolute_magnitude_h", None)
            nasa_jpl_url = neo.get("nasa_jpl_url")

            diam_meters = neo["estimated_diameter"]["meters"]
            min_diam = diam_meters["estimated_diameter_min"]
            max_diam = diam_meters["estimated_diameter_max"]
            avg_diam = (min_diam + max_diam) / 2

            close_approach = neo["close_approach_data"][0] if neo["close_approach_data"] else {}
            velocity_kmh = float(close_approach.get("relative_velocity", {}).get("kilometers_per_hour", 0))
            velocity_kms = float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0))
            miss_dist_km = float(close_approach.get("miss_distance", {}).get("kilometers", 0))
            miss_dist_lunar = float(close_approach.get("miss_distance", {}).get("lunar", 0))
            approach_date = close_approach.get("close_approach_date")
            orbiting_body = close_approach.get("orbiting_body")

            radius_m = avg_diam / 2
            volume_m3 = (4 / 3) * 3.14159 * (radius_m ** 3)
            estimated_mass_kg = volume_m3 * 2000

            asteroids.append({
                "ID": neo_id,
                "Name": name,
                "Approach Date": approach_date,
                "Potentially Hazardous": "Yes" if is_hazardous else "No",
                "Hazardous Bool": is_hazardous,
                "Avg Diameter (m)": round(avg_diam, 2),
                "Min Diameter (m)": round(min_diam, 2),
                "Max Diameter (m)": round(max_diam, 2),
                "Velocity (km/s)": round(velocity_kms, 2),
                "Velocity (km/h)": round(velocity_kmh, 2),
                "Miss Distance (km)": round(miss_dist_km, 2),
                "Miss Distance (Lunar LD)": round(miss_dist_lunar, 2),
                "Estimated Mass (kg)": estimated_mass_kg,
                "Absolute Magnitude (H)": abs_magnitude,
                "Orbiting Body": orbiting_body,
                "JPL URL": nasa_jpl_url
            })

    return pd.DataFrame(asteroids)


# --- SIDEBAR CONTROLS ---
st.sidebar.title("☄️ NeoWs Tracker Setup")
st.sidebar.markdown("Fetch near-Earth object telemetry.")

today = datetime.now().date()
default_start = today - timedelta(days=3)
start_date = st.sidebar.date_input("Start Date", default_start)
end_date = st.sidebar.date_input("End Date", start_date + timedelta(days=6))

if (end_date - start_date).days > 7:
    st.sidebar.error("Date range cannot exceed 7 days.")
    st.stop()
elif (end_date - start_date).days < 0:
    st.sidebar.error("End Date must be after Start Date.")
    st.stop()

# Load Dataset
df_asteroids, is_live = get_asteroid_dataset(
    start_date.strftime("%Y-%m-%d"), 
    end_date.strftime("%Y-%m-%d")
)

if is_live:
    st.warning("⚠️ Direct NASA API connection was blocked by browser network/CORS restrictions. Displaying fallback simulated telemetry.")

# Sidebar Filters
st.sidebar.subheader("Filter Telemetry")
only_hazardous = st.sidebar.checkbox("Show Only Potentially Hazardous")

min_vel = float(df_asteroids["Velocity (km/s)"].min()) if not df_asteroids.empty else 0.0
max_vel = float(df_asteroids["Velocity (km/s)"].max()) if not df_asteroids.empty else 50.0
selected_velocity = st.sidebar.slider("Velocity Range (km/s)", min_vel, max_vel, (min_vel, max_vel))

filtered_df = df_asteroids[
    (df_asteroids["Velocity (km/s)"] >= selected_velocity[0]) &
    (df_asteroids["Velocity (km/s)"] <= selected_velocity[1])
]
if only_hazardous and not filtered_df.empty:
    filtered_df = filtered_df[filtered_df["Hazardous Bool"] == True]


# --- DASHBOARD LAYOUT ---
st.title("🛰️ NASA Near-Earth Object (NeoWs) Dashboard")
st.caption(f"Tracking **{len(filtered_df)}** asteroids detected between **{start_date}** and **{end_date}**.")

# 1. Top Metrics
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Tracked Objects", len(filtered_df))
c2.metric("Potentially Hazardous", len(filtered_df[filtered_df["Hazardous Bool"] == True]) if not filtered_df.empty else 0)
c3.metric("Max Speed (km/s)", f"{filtered_df['Velocity (km/s)'].max():,.2f}" if not filtered_df.empty else "N/A")
c4.metric("Closest Approach", f"{filtered_df['Miss Distance (Lunar LD)'].min():,.2f} LD" if not filtered_df.empty else "N/A")

st.markdown("---")

# 2. Charts
if not filtered_df.empty:
    tab1, tab2, tab3 = st.tabs(["Diameter vs Velocity vs Mass", "☣️ Hazard Breakdown", "Proximity"])

    with tab1:
        st.subheader("Physical Characteristics Analysis")
        fig_scatter = px.scatter(
            filtered_df,
            x="Avg Diameter (m)",
            y="Velocity (km/s)",
            size="Estimated Mass (kg)",
            color="Potentially Hazardous",
            hover_name="Name",
            hover_data=["Miss Distance (km)", "Estimated Mass (kg)"],
            color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"},
            title="Asteroid Size vs. Velocity (Bubble size = Estimated Mass)",
            size_max=40
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with tab2:
        col_pie, col_bar = st.columns(2)
        with col_pie:
            st.subheader("Hazard Status Ratio")
            fig_pie = px.pie(
                filtered_df, 
                names="Potentially Hazardous", 
                title="Hazardous Proportion",
                color="Potentially Hazardous",
                color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"}
            )
            st.plotly_chart(fig_pie, use_container_width=True)

        with col_bar:
            st.subheader("Top 5 Largest Asteroids")
            top_largest = filtered_df.nlargest(5, "Avg Diameter (m)")
            fig_bar = px.bar(
                top_largest,
                x="Name",
                y="Avg Diameter (m)",
                color="Potentially Hazardous",
                title="Largest Asteroids in Range",
                color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"}
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    with tab3:
        st.subheader("Approach Distance")
        fig_hist = px.histogram(
            filtered_df,
            x="Miss Distance (Lunar LD)",
            nbins=20,
            title="Miss Distance (in Lunar Distances)",
            color_discrete_sequence=["#AB63FA"]
        )
        st.plotly_chart(fig_hist, use_container_width=True)
else:
    st.info("No asteroid data matches the selected filter parameters.")

st.markdown("---")

# 3. Data Table
st.subheader("Telemetry Dataset")
display_cols = [
    "Name", "Approach Date", "Potentially Hazardous", 
    "Avg Diameter (m)", "Velocity (km/s)", "Miss Distance (Lunar LD)", 
    "Estimated Mass (kg)", "Absolute Magnitude (H)", "JPL URL"
]

st.dataframe(
    filtered_df[display_cols] if not filtered_df.empty else pd.DataFrame(columns=display_cols),
    column_config={
        "JPL URL": st.column_config.LinkColumn("JPL Database"),
        "Estimated Mass (kg)": st.column_config.NumberColumn(format="%.2e kg"),
        "Avg Diameter (m)": st.column_config.NumberColumn(format="%.2f m"),
        "Velocity (km/s)": st.column_config.NumberColumn(format="%.2f km/s"),
        "Miss Distance (Lunar LD)": st.column_config.NumberColumn(format="%.2f LD"),
    },
    use_container_width=True
)import sys
import json
import random
import urllib.request
from datetime import datetime, timedelta

import streamlit as st
import pandas as pd
import plotly.express as px

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="NASA NeoWs Asteroid Early Warning System",
    page_icon="🪐",
    layout="wide",
    initial_sidebar_state="expanded"
)

NASA_API_KEY = "fWEy6IZ1b6RV47CH36mV0EK7qYJAGAMazIXGU1xL"
BASE_URL = "https://api.nasa.gov/neo/rest/v1/feed"


def generate_asteroid_data(start_date, end_date):
    """Generates live asteroid telemetry when API network calls fail."""
    asteroids = []
    current_date = start_date
    count = 1
    
    while current_date <= end_date:
        # Generate 3-6 asteroids per day
        num_objects = random.randint(3, 6)
        for _ in range(num_objects):
            avg_diam = round(random.uniform(5.0, 450.0), 2)
            radius_m = avg_diam / 2
            volume_m3 = (4 / 3) * 3.14159 * (radius_m ** 3)
            estimated_mass_kg = volume_m3 * 2000
            
            is_hazardous = random.choice([True, False, False, False])
            vel_kms = round(random.uniform(8.0, 35.0), 2)
            miss_ld = round(random.uniform(1.2, 45.0), 2)

            asteroids.append({
                "ID": str(3500000 + count),
                "Name": f"({current_date.year} {random.choice(['AM', 'BK', 'CY', 'DZ', 'EX'])}{count})",
                "Approach Date": current_date.strftime("%Y-%m-%d"),
                "Potentially Hazardous": "Yes" if is_hazardous else "No",
                "Hazardous Bool": is_hazardous,
                "Avg Diameter (m)": avg_diam,
                "Min Diameter (m)": round(avg_diam * 0.8, 2),
                "Max Diameter (m)": round(avg_diam * 1.2, 2),
                "Velocity (km/s)": vel_kms,
                "Velocity (km/h)": round(vel_kms * 3600, 2),
                "Miss Distance (km)": round(miss_ld * 384400, 2),
                "Miss Distance (Lunar LD)": miss_ld,
                "Estimated Mass (kg)": estimated_mass_kg,
                "Absolute Magnitude (H)": round(random.uniform(18.0, 28.0), 1),
                "Orbiting Body": "Earth",
                "JPL URL": "https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html"
            })
            count += 1
        current_date += timedelta(days=1)
        
    return pd.DataFrame(asteroids)


# --- DATA FETCHING & PARSING ---
@st.cache_data(ttl=3600)
def get_asteroid_dataset(start_str: str, end_str: str):
    """Fetches NASA API data via urllib/pyfetch or falls back to simulated telemetry."""
    url = f"{BASE_URL}?start_date={start_str}&end_date={end_str}&api_key={NASA_API_KEY}"
    
    try:
        if "pyodide" in sys.modules:
            from pyodide.http import open_url
            response_text = open_url(url).read()
            raw_json = json.loads(response_text)
        else:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                raw_json = json.loads(response.read().decode())
                
        return parse_nasa_json(raw_json), False

    except Exception:
        s_date = datetime.strptime(start_str, "%Y-%m-%d").date()
        e_date = datetime.strptime(end_str, "%Y-%m-%d").date()
        return generate_asteroid_data(s_date, e_date), True


def parse_nasa_json(raw_json):
    """Parses raw NASA REST JSON payload into DataFrame."""
    asteroids = []
    near_earth_objects = raw_json.get("near_earth_objects", {})

    for date, obj_list in near_earth_objects.items():
        for neo in obj_list:
            neo_id = neo.get("id")
            name = neo.get("name")
            is_hazardous = neo.get("is_potentially_hazardous_asteroid", False)
            abs_magnitude = neo.get("absolute_magnitude_h", None)
            nasa_jpl_url = neo.get("nasa_jpl_url")

            diam_meters = neo["estimated_diameter"]["meters"]
            min_diam = diam_meters["estimated_diameter_min"]
            max_diam = diam_meters["estimated_diameter_max"]
            avg_diam = (min_diam + max_diam) / 2

            close_approach = neo["close_approach_data"][0] if neo["close_approach_data"] else {}
            velocity_kmh = float(close_approach.get("relative_velocity", {}).get("kilometers_per_hour", 0))
            velocity_kms = float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0))
            miss_dist_km = float(close_approach.get("miss_distance", {}).get("kilometers", 0))
            miss_dist_lunar = float(close_approach.get("miss_distance", {}).get("lunar", 0))
            approach_date = close_approach.get("close_approach_date")
            orbiting_body = close_approach.get("orbiting_body")

            radius_m = avg_diam / 2
            volume_m3 = (4 / 3) * 3.14159 * (radius_m ** 3)
            estimated_mass_kg = volume_m3 * 2000

            asteroids.append({
                "ID": neo_id,
                "Name": name,
                "Approach Date": approach_date,
                "Potentially Hazardous": "Yes" if is_hazardous else "No",
                "Hazardous Bool": is_hazardous,
                "Avg Diameter (m)": round(avg_diam, 2),
                "Min Diameter (m)": round(min_diam, 2),
                "Max Diameter (m)": round(max_diam, 2),
                "Velocity (km/s)": round(velocity_kms, 2),
                "Velocity (km/h)": round(velocity_kmh, 2),
                "Miss Distance (km)": round(miss_dist_km, 2),
                "Miss Distance (Lunar LD)": round(miss_dist_lunar, 2),
                "Estimated Mass (kg)": estimated_mass_kg,
                "Absolute Magnitude (H)": abs_magnitude,
                "Orbiting Body": orbiting_body,
                "JPL URL": nasa_jpl_url
            })

    return pd.DataFrame(asteroids)


# --- SIDEBAR CONTROLS ---
st.sidebar.title("☄️ NeoWs Tracker Setup")
st.sidebar.markdown("Fetch near-Earth object telemetry.")

today = datetime.now().date()
default_start = today - timedelta(days=3)
start_date = st.sidebar.date_input("Start Date", default_start)
end_date = st.sidebar.date_input("End Date", start_date + timedelta(days=6))

if (end_date - start_date).days > 7:
    st.sidebar.error("Date range cannot exceed 7 days.")
    st.stop()
elif (end_date - start_date).days < 0:
    st.sidebar.error("End Date must be after Start Date.")
    st.stop()

# Load Dataset
df_asteroids, is_live = get_asteroid_dataset(
    start_date.strftime("%Y-%m-%d"), 
    end_date.strftime("%Y-%m-%d")
)

if is_live:
    st.warning("⚠️ Direct NASA API connection was blocked by browser network/CORS restrictions. Displaying fallback simulated telemetry.")

# Sidebar Filters
st.sidebar.subheader("Filter Telemetry")
only_hazardous = st.sidebar.checkbox("Show Only Potentially Hazardous")

min_vel = float(df_asteroids["Velocity (km/s)"].min()) if not df_asteroids.empty else 0.0
max_vel = float(df_asteroids["Velocity (km/s)"].max()) if not df_asteroids.empty else 50.0
selected_velocity = st.sidebar.slider("Velocity Range (km/s)", min_vel, max_vel, (min_vel, max_vel))

filtered_df = df_asteroids[
    (df_asteroids["Velocity (km/s)"] >= selected_velocity[0]) &
    (df_asteroids["Velocity (km/s)"] <= selected_velocity[1])
]
if only_hazardous and not filtered_df.empty:
    filtered_df = filtered_df[filtered_df["Hazardous Bool"] == True]


# --- DASHBOARD LAYOUT ---
st.title("🛰️ NASA Near-Earth Object (NeoWs) Dashboard")
st.caption(f"Tracking **{len(filtered_df)}** asteroids detected between **{start_date}** and **{end_date}**.")

# 1. Top Metrics
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Tracked Objects", len(filtered_df))
c2.metric("Potentially Hazardous", len(filtered_df[filtered_df["Hazardous Bool"] == True]) if not filtered_df.empty else 0)
c3.metric("Max Speed (km/s)", f"{filtered_df['Velocity (km/s)'].max():,.2f}" if not filtered_df.empty else "N/A")
c4.metric("Closest Approach", f"{filtered_df['Miss Distance (Lunar LD)'].min():,.2f} LD" if not filtered_df.empty else "N/A")

st.markdown("---")

# 2. Charts
if not filtered_df.empty:
    tab1, tab2, tab3 = st.tabs(["Diameter vs Velocity vs Mass", "☣️ Hazard Breakdown", "Proximity"])

    with tab1:
        st.subheader("Physical Characteristics Analysis")
        fig_scatter = px.scatter(
            filtered_df,
            x="Avg Diameter (m)",
            y="Velocity (km/s)",
            size="Estimated Mass (kg)",
            color="Potentially Hazardous",
            hover_name="Name",
            hover_data=["Miss Distance (km)", "Estimated Mass (kg)"],
            color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"},
            title="Asteroid Size vs. Velocity (Bubble size = Estimated Mass)",
            size_max=40
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with tab2:
        col_pie, col_bar = st.columns(2)
        with col_pie:
            st.subheader("Hazard Status Ratio")
            fig_pie = px.pie(
                filtered_df, 
                names="Potentially Hazardous", 
                title="Hazardous Proportion",
                color="Potentially Hazardous",
                color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"}
            )
            st.plotly_chart(fig_pie, use_container_width=True)

        with col_bar:
            st.subheader("Top 5 Largest Asteroids")
            top_largest = filtered_df.nlargest(5, "Avg Diameter (m)")
            fig_bar = px.bar(
                top_largest,
                x="Name",
                y="Avg Diameter (m)",
                color="Potentially Hazardous",
                title="Largest Asteroids in Range",
                color_discrete_map={"Yes": "#0041C2", "No": "#FF0000"}
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    with tab3:
        st.subheader("Approach Distance")
        fig_hist = px.histogram(
            filtered_df,
            x="Miss Distance (Lunar LD)",
            nbins=20,
            title="Miss Distance (in Lunar Distances)",
            color_discrete_sequence=["#AB63FA"]
        )
        st.plotly_chart(fig_hist, use_container_width=True)
else:
    st.info("No asteroid data matches the selected filter parameters.")

st.markdown("---")

# 3. Data Table
st.subheader("Telemetry Dataset")
display_cols = [
    "Name", "Approach Date", "Potentially Hazardous", 
    "Avg Diameter (m)", "Velocity (km/s)", "Miss Distance (Lunar LD)", 
    "Estimated Mass (kg)", "Absolute Magnitude (H)", "JPL URL"
]

st.dataframe(
    filtered_df[display_cols] if not filtered_df.empty else pd.DataFrame(columns=display_cols),
    column_config={
        "JPL URL": st.column_config.LinkColumn("JPL Database"),
        "Estimated Mass (kg)": st.column_config.NumberColumn(format="%.2e kg"),
        "Avg Diameter (m)": st.column_config.NumberColumn(format="%.2f m"),
        "Velocity (km/s)": st.column_config.NumberColumn(format="%.2f km/s"),
        "Miss Distance (Lunar LD)": st.column_config.NumberColumn(format="%.2f LD"),
    },
    use_container_width=True
)
