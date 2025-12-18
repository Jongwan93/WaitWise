# app.py

"""
WaitWise Dashboard - Interactive TTC Delay Prediction Dashboard
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from datetime import date, datetime

import pandas as pd
import streamlit as st

from src.eda import load_data_for_eda
from src.features import clean_climate_data, load_climate_data
from src.predict import predict_delay

# Page configuration
st.set_page_config(
    page_title="WaitWise - TTC Delay Predictor",
    page_icon="🚇",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for better styling
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 1rem;
    }
    .prediction-box {
        padding: 1.5rem;
        border-radius: 10px;
        background-color: #f0f2f6;
        margin: 1rem 0;
    }
    .metric-container {
        background-color: white;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Header
st.markdown(
    '<p class="main-header">🚇 WaitWise - TTC Delay Predictor</p>',
    unsafe_allow_html=True,
)
st.markdown(
    "### Predict subway delays and optimize your commute in Toronto",
    unsafe_allow_html=True,
)

# Sidebar for navigation
st.sidebar.title("Navigation")
page = st.sidebar.selectbox(
    "Choose a page",
    ["Delay Prediction", "Delay Insights", "Station Analysis", "About"],
)


# Load models once (cached)
@st.cache_resource
def load_models():
    """Load trained models (cached for performance)."""
    from src.evaluate import load_saved_models

    try:
        return load_saved_models("models")
    except FileNotFoundError:
        st.error(
            "⚠️ Models not found! Please train models first using: python scripts/train_models.py"
        )
        return None


# Load climate data helper
@st.cache_data
def get_climate_data_for_date(target_date, climate_data_path="./data"):
    """Get climate data for a specific date (cached)."""
    try:
        year = pd.to_datetime(target_date).year
        raw_climate_df = load_climate_data(climate_data_path, years=[str(year)])
        if not raw_climate_df.empty:
            return clean_climate_data(raw_climate_df)
    except Exception as e:
        st.warning(f"Could not load climate data: {e}")
    return None


# Main content based on selected page
if page == "Delay Prediction":
    st.header("🔮 Delay Prediction")

    models = load_models()
    if models is None:
        st.stop()

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Trip Details")

        # Date input
        selected_date = st.date_input(
            "Select Date",
            value=date.today(),
            min_value=date(2018, 1, 1),
            max_value=date(2025, 12, 31),
        )

        # Time input - Use hour and minute selectboxes for easier selection
        col_hour, col_min = st.columns(2)
        with col_hour:
            selected_hour = st.selectbox("Hour", range(24), index=8, key="hour_select")
        with col_min:
            selected_min = st.selectbox(
                "Minute", [0, 15, 30, 45], index=0, key="min_select"
            )
        selected_time = datetime.strptime(
            f"{selected_hour:02d}:{selected_min:02d}", "%H:%M"
        ).time()

        # Line selection
        lines = ["YU", "BD", "SRT"]
        selected_line = st.selectbox("Subway Line", lines)

        # Station input
        station_input = st.text_input(
            "Station Name", value="BLOOR STATION", placeholder="e.g., BLOOR STATION"
        )

        # Optional fields
        st.subheader("Optional Details")
        bound = st.selectbox(
            "Direction/Bound", ["Unknown", "N", "S", "E", "W"], index=0
        )
        code = st.text_input(
            "Delay Code (if known)", value="Unknown", placeholder="e.g., MUNCA"
        )

    with col2:
        st.subheader("Weather Information")
        use_weather = st.checkbox(
            "Include weather data for better accuracy", value=True
        )

        if use_weather:
            st.info("Weather data will be loaded automatically for the selected date.")

        st.subheader("Prediction")

        if st.button("🔍 Predict Delay", type="primary", use_container_width=True):
            with st.spinner("Making prediction..."):
                try:
                    # Get climate data if requested
                    climate_data = None
                    if use_weather:
                        climate_data = get_climate_data_for_date(selected_date)

                    # Make prediction
                    prediction = predict_delay(
                        date=selected_date,
                        time=selected_time.strftime("%H:%M"),
                        line=selected_line,
                        station=station_input,
                        bound=bound,
                        code=code,
                        climate_data=climate_data,
                    )

                    # Display results
                    st.markdown('<div class="prediction-box">', unsafe_allow_html=True)

                    # Delay probability indicator
                    delay_prob = prediction["delay_probability"]
                    will_delay = prediction["will_delay"]
                    delay_duration = prediction["delay_duration"]

                    col_metric1, col_metric2, col_metric3 = st.columns(3)

                    with col_metric1:
                        st.metric(
                            "Delay Probability",
                            f"{delay_prob:.1%}",
                            delta=f"{(delay_prob - 0.5) * 100:.1f}%"
                            if delay_prob > 0.5
                            else None,
                        )

                    with col_metric2:
                        status = "⚠️ DELAY EXPECTED" if will_delay else "✅ NO DELAY"
                        st.metric("Prediction", status)

                    with col_metric3:
                        if will_delay:
                            st.metric("Expected Delay", f"{delay_duration:.1f} min")
                        else:
                            st.metric("Expected Delay", "0 min")

                    # Visual indicator
                    st.markdown("---")
                    if will_delay:
                        st.warning(
                            f"🚨 **Delay Expected!** The model predicts a delay of approximately **{delay_duration:.1f} minutes** "
                            f"for your trip on {selected_line} line at {station_input}."
                        )
                        st.info(
                            f"💡 **Tip:** Consider leaving {int(delay_duration) + 5} minutes earlier, or check alternative routes."
                        )
                    else:
                        st.success(
                            f"✅ **No delay expected!** You should be able to travel normally on the {selected_line} line at {station_input}."
                        )

                    # Confidence level
                    if delay_prob > 0.7:
                        confidence = "High"
                        conf_color = "🟢"
                    elif delay_prob > 0.4:
                        confidence = "Medium"
                        conf_color = "🟡"
                    else:
                        confidence = "Low"
                        conf_color = "🟠"

                    st.caption(
                        f"{conf_color} Prediction Confidence: {confidence} ({delay_prob:.1%} probability)"
                    )

                    # Show contextual information about delay patterns
                    if will_delay:
                        # Get the hour from selected time
                        pred_hour = selected_time.hour
                        # Explain the delay duration pattern
                        if pred_hour >= 22:
                            st.info(
                                "🌙 **Late Night Pattern**: Late night delays (22:00-23:59) tend to have "
                                "lower probability but longer duration when they occur, as there are fewer "
                                "trains and incidents may take longer to resolve."
                            )
                        elif pred_hour in [15, 16, 17, 18, 19]:
                            st.info(
                                "🚇 **Rush Hour Pattern**: Rush hour delays (15:00-19:00) have higher "
                                "probability due to increased traffic, but delays are often shorter as "
                                "the system is operating at peak capacity with more resources available."
                            )

                    # Show note about model limitations
                    st.info(
                        "💡 **Note**: Predictions consider rush hour patterns (6:30-9:00 AM and 3:00-7:00 PM "
                        "on weekdays). Location features (Bound, Code, Station) have higher importance than "
                        "time features, so specifying direction improves accuracy."
                    )

                    st.markdown("</div>", unsafe_allow_html=True)

                except Exception as e:
                    st.error(f"❌ Error making prediction: {e}")
                    st.exception(e)

elif page == "Delay Insights":
    st.header("📊 Delay Insights & Patterns")

    st.markdown("### Historical Delay Analysis (2018-2022)")

    # Load data
    with st.spinner("Loading historical data..."):
        try:
            df = load_data_for_eda("data/clean_data/final_ttc_data.csv")

            # Overall statistics
            total_records = len(df)
            delay_count = (df["Min Delay"] > 0).sum()
            delay_rate = delay_count / total_records * 100
            avg_delay = df[df["Min Delay"] > 0]["Min Delay"].mean()

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total Records", f"{total_records:,}")
            col2.metric("Delays", f"{delay_count:,}")
            col3.metric("Delay Rate", f"{delay_rate:.1f}%")
            col4.metric("Avg Delay Duration", f"{avg_delay:.1f} min")

            # Temporal patterns
            st.subheader("⏰ Temporal Patterns")

            tab1, tab2, tab3 = st.tabs(["By Hour", "By Day of Week", "By Month"])

            with tab1:
                df["hour"] = pd.to_datetime(
                    df["Time"], format="%H:%M", errors="coerce"
                ).dt.hour
                hourly = (
                    df.groupby("hour")
                    .agg(
                        {
                            "Min Delay": lambda x: (x > 0).sum(),
                        }
                    )
                    .reset_index()
                )
                hourly.columns = ["Hour", "Delays"]
                st.bar_chart(hourly.set_index("Hour"))
                st.caption("Number of delays by hour of day")

            with tab2:
                day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                df["day_of_week"] = df["Date"].dt.dayofweek
                daily = (
                    df.groupby("day_of_week")["Min Delay"]
                    .apply(lambda x: (x > 0).sum())
                    .reset_index()
                )
                daily["Day"] = daily["day_of_week"].map(lambda x: day_names[x])
                st.bar_chart(daily.set_index("Day"))
                st.caption("Number of delays by day of week")

            with tab3:
                month_names = [
                    "Jan",
                    "Feb",
                    "Mar",
                    "Apr",
                    "May",
                    "Jun",
                    "Jul",
                    "Aug",
                    "Sep",
                    "Oct",
                    "Nov",
                    "Dec",
                ]
                df["month"] = df["Date"].dt.month
                monthly = (
                    df.groupby("month")["Min Delay"]
                    .apply(lambda x: (x > 0).sum())
                    .reset_index()
                )
                monthly["Month"] = monthly["month"].map(lambda x: month_names[x - 1])
                st.bar_chart(monthly.set_index("Month"))
                st.caption("Number of delays by month")

            # Show some visualizations from EDA if available
            st.subheader("📈 Detailed Analysis")
            st.info(
                "For detailed visualizations, check the evaluation/eda/ folder after running EDA analysis."
            )

        except Exception as e:
            st.error(f"Error loading data: {e}")
            st.exception(e)

elif page == "Station Analysis":
    st.header("🚉 Station Analysis")

    try:
        df = load_data_for_eda("data/clean_data/final_ttc_data.csv")
        df["has_delay"] = (df["Min Delay"] > 0).astype(int)

        # Station selection
        stations = sorted(df["Station"].unique())
        selected_station = st.selectbox("Select Station", stations, index=0)

        if selected_station:
            station_data = df[df["Station"] == selected_station]

            col1, col2, col3 = st.columns(3)
            total_trips = len(station_data)
            delays = station_data["has_delay"].sum()
            delay_rate = delays / total_trips * 100 if total_trips > 0 else 0
            avg_delay = (
                station_data[station_data["Min Delay"] > 0]["Min Delay"].mean()
                if delays > 0
                else 0
            )

            col1.metric("Total Trips", f"{total_trips:,}")
            col2.metric("Delays", f"{delays:,} ({delay_rate:.1f}%)")
            col3.metric("Avg Delay", f"{avg_delay:.1f} min" if avg_delay > 0 else "N/A")

            # Line breakdown for this station
            st.subheader("By Line")
            line_stats = (
                station_data.groupby("Line")
                .agg(
                    {
                        "has_delay": ["sum", "count", "mean"],
                    }
                )
                .round(3)
            )
            line_stats.columns = ["Delays", "Total", "Delay Rate"]
            st.dataframe(line_stats, use_container_width=True)

    except Exception as e:
        st.error(f"Error loading station data: {e}")

elif page == "About":
    st.header("ℹ️ About WaitWise")

    st.markdown(
        """
        ### Welcome to WaitWise! 🚇
        
        **WaitWise** is a predictive analytics tool designed to help Toronto commuters 
        estimate potential subway delays and optimize their travel routes.
        
        #### Features
        - 🔮 **Delay Prediction**: Predict if your subway line will be delayed
        - ⏱️ **Duration Estimation**: Estimate delay duration when delays occur
        - 🌤️ **Weather Integration**: Uses historical weather data for better predictions
        - 📊 **Data Insights**: Analyze delay patterns and station-specific bottlenecks
        
        #### How It Works
        1. The system uses machine learning models trained on historical TTC delay data (2018-2022)
        2. It considers multiple factors including:
           - Time of day, day of week, and season
           - Subway line and station
           - Historical weather patterns
           - Delay codes and causes
        
        3. Two models work together:
           - **Classification Model**: Predicts if a delay will occur (79% accuracy)
           - **Regression Model**: Estimates delay duration when delays are predicted
        
        #### Data Sources
        - TTC Subway Delay Data (2018-2022)
        - Environment Canada Climate Data
        
        #### Technical Details
        - Built with Python, scikit-learn, and Streamlit
        - Models: Random Forest Classifier & Regressor
        - Features: Temporal patterns, weather data, station/line characteristics
        
        #### Getting Started
        Use the **Delay Prediction** page to get predictions for your trip!
        """
    )

    st.markdown("---")
    st.caption("WaitWise v1.0 | Built for Toronto Commuters")

# Footer
st.markdown("---")
st.caption(
    "💡 **Tip**: Predictions are based on historical patterns and may not account for unexpected events."
)
