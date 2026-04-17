import streamlit as st
import pandas as pd
import sqlite3
import os
import time

st.set_page_config(page_title="Factory Predictive Maintenance", layout="wide")

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agent", "agent.db")

def get_connection():
    # Helper to get the DB, creating it if it doesn't exist yet but shouldn't fail if empty
    return sqlite3.connect(DB_PATH, check_same_thread=False)

st.title("🏭 Predictive Maintenance Dashboard")

# Auto-refresh mechanism
auto_refresh = st.sidebar.checkbox("Auto-refresh (2s)", value=True)

try:
    conn = get_connection()
    
    # 1. Top Level Machine Status Cards
    st.subheader("Machine Status Overview")
    
    try:
        machine_state_df = pd.read_sql("SELECT * FROM machine_state", conn)
    except Exception:
        machine_state_df = pd.DataFrame()
        
    if not machine_state_df.empty:
        cols = st.columns(len(machine_state_df))
        for idx, row in machine_state_df.iterrows():
            with cols[idx]:
                m_id = row['machine_id']
                score = row['risk_score']
                status = row['status']
                ttf = row['predicted_ttf_hours']
                
                # Color code
                if score < 30:
                    color = "green"
                    emoji = "✅"
                elif score < 75:
                    color = "orange"
                    emoji = "⚠️"
                else:
                    color = "red"
                    emoji = "🚨"

                st.markdown(f"### {emoji} {m_id}")
                st.markdown(f"**Status:** {status.upper()}")
                st.markdown(f"**Risk Score:** <span style='color:{color}; font-size: 24px; font-weight: bold;'>{score:.1f}/100</span>", unsafe_allow_html=True)
                if pd.notna(ttf):
                    st.markdown(f"**Est. TTF:** {ttf:.1f} hrs")
                else:
                    st.markdown("**Est. TTF:** N/A")
    else:
        st.info("No machine states found yet. Agent might be initializing.")

    st.divider()
    
    # 2. Live Sensor Charts
    st.subheader("Live Sensor Streams (Last 5 Minutes)")
    try:
        readings_df = pd.read_sql("SELECT * FROM sensor_readings ORDER BY timestamp DESC LIMIT 600", conn)
    except Exception:
        readings_df = pd.DataFrame()
        
    if not readings_df.empty:
        readings_df['timestamp'] = pd.to_datetime(readings_df['timestamp'])
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Temperature (°C)**")
            temp_pivot = readings_df.pivot(index='timestamp', columns='machine_id', values='temperature_C')
            st.line_chart(temp_pivot)
            
            st.markdown("**Vibration (mm/s)**")
            vib_pivot = readings_df.pivot(index='timestamp', columns='machine_id', values='vibration_mm_s')
            st.line_chart(vib_pivot)
            
        with c2:
            st.markdown("**RPM**")
            rpm_pivot = readings_df.pivot(index='timestamp', columns='machine_id', values='rpm')
            st.line_chart(rpm_pivot)
            
            st.markdown("**Current (A)**")
            curr_pivot = readings_df.pivot(index='timestamp', columns='machine_id', values='current_A')
            st.line_chart(curr_pivot)

    st.divider()
    
    # 3. Alert History
    st.subheader("Alert History")
    try:
        alerts_df = pd.read_sql("SELECT * FROM alerts ORDER BY timestamp DESC LIMIT 10", conn)
    except Exception:
        alerts_df = pd.DataFrame()
        
    if not alerts_df.empty:
        for idx, alert in alerts_df.iterrows():
            st.error(f"**{alert['timestamp']} - {alert['machine_id']}** (Risk: {alert['risk_score']:.1f}) | {alert['reason']}")
    else:
        st.success("No alerts generated recently.")

except Exception as e:
    st.error(f"Could not connect to database {DB_PATH}: {e}")

if auto_refresh:
    time.sleep(2)
    st.rerun()
