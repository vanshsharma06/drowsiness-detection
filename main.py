import streamlit as st
import cv2
import time
import base64
import csv
from datetime import datetime
import streamlit.components.v1 as components
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

st.set_page_config(
    page_title="Driver Drowsiness Prevention",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Debugging text removed from sidebar to keep it clean, but sidebar will work now.

if "camera_on" not in st.session_state:
    st.session_state.camera_on = False
    
if "fatigue_reset_index" not in st.session_state:
    st.session_state.fatigue_reset_index = 0

if "fatigue_reset_times" not in st.session_state:
    st.session_state.fatigue_reset_times = []

if "show_reset_confirm" not in st.session_state:
    st.session_state.show_reset_confirm = False


# ================== AUDIO ==================
def get_audio_base64():
    # Ensure beep.wav exists or handle error
    try:
        with open("beep.wav", "rb") as f:
            return base64.b64encode(f.read()).decode()
    except FileNotFoundError:
        return "" 

def play_beep():
    audio_base64 = get_audio_base64()
    if audio_base64:
        components.html(f"""
        <audio autoplay>
            <source src="data:audio/wav;base64,{audio_base64}" type="audio/wav">
        </audio>
        """, height=0)

# ================== LOGGING ==================
LOG_FILE = "drowsiness_log.csv"

def init_log():
    try:
        with open(LOG_FILE, "x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Start Time", "End Time", "Duration (sec)", "Level"])
    except FileExistsError:
        pass

def log_event(start_time, end_time):
    duration = round(end_time - start_time)
    if duration < 3:
        return
    level = "Warning" if duration < 10 else "Danger"
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            datetime.fromtimestamp(start_time).strftime("%Y-%m-%d %H:%M:%S"),
            datetime.fromtimestamp(end_time).strftime("%Y-%m-%d %H:%M:%S"),
            duration,
            level
        ])


df = pd.DataFrame()

# ================== MODERN CSS (FIXED) ==================
st.markdown("""
<style>
html, body, [class*="css"] {
    font-family: 'Segoe UI', sans-serif;
    background: linear-gradient(135deg, #0b1220, #111827, #020617);
}

/* FIX: Header ko visible rakha hai taaki Sidebar button dikhe */
/* Sirf decoration bar ko chupa sakte ho agar chaho */
header[data-testid="stHeader"] {
    background: transparent;
}

section[data-testid="stSidebar"] {
    background: rgba(255,255,255,0.05);
    backdrop-filter: blur(18px);
    border-right: 1px solid rgba(255,255,255,0.1);
}

.card {
    background: rgba(255,255,255,0.10);
    backdrop-filter: blur(20px);
    padding: 25px;
    border-radius: 22px;
    box-shadow: 0 25px 50px rgba(0,0,0,0.45);
    margin-bottom: 25px;
}

h1, h2, h3 { color: #ffffff; }
p, span, label { color: #cfd8dc; }

.stButton>button {
    background: linear-gradient(90deg, #2563eb, #1d4ed8);
    color: white;
    border-radius: 14px;
    padding: 0.6em 1.4em;
    font-weight: 600;
    border: none;
}
.stButton>button:hover { transform: scale(1.04); }

[data-testid="stMetric"] {
    background: rgba(255,255,255,0.12);
    padding: 18px;
    border-radius: 18px;
}

.stButton > button {
    background: linear-gradient(90deg,#3b82f6,#2563eb) !important;
    color: white !important;
    border-radius: 14px !important;
    padding: 14px !important;
    font-weight: 600 !important;
    box-shadow: 0 10px 25px rgba(37,99,235,0.6) !important;
    border: none !important;
}
.stButton > button:hover {
    transform: scale(1.04);
}

button[data-testid="baseButton-primary"][key="stop_btn"] {
    background: linear-gradient(90deg,#ef4444,#dc2626) !important;
    box-shadow: 0 10px 25px rgba(239,68,68,0.6) !important;
}
</style>
""", unsafe_allow_html=True)

# ================== HERO TITLE ==================
st.markdown("""
<div style="
    display:flex;
    justify-content:center;
    align-items:center;
    height:150px;
    margin-bottom:35px;
">
    <div style="
        background:rgba(255,255,255,0.08);
        backdrop-filter:blur(20px);
        padding:32px 70px;
        border-radius:26px;
        box-shadow:0 30px 60px rgba(0,0,0,0.5);
        text-align:center;
    ">
        <h1 style="margin:0;font-size:44px;">🚗 Driver Drowsiness Prevention</h1>
        <p style="margin-top:10px;font-size:16px;">
            Real-time monitoring • Alerts • Fatigue analytics
        </p>
    </div>
</div>
""", unsafe_allow_html=True)


# ================== SIDEBAR ==================
with st.sidebar:
    # LOGO + TITLE
    st.markdown("""
    <div style="display:flex;align-items:center;gap:12px;padding:20px 16px;">
        <img src="https://cdn-icons-png.flaticon.com/128/4900/4900915.png" width="40">
        <span style="color:white;font-size:18px;font-weight:600;">Driver Drowsiness Safety</span>
    </div>
    """, unsafe_allow_html=True)

    # DASHBOARD ACTIVE ITEM
    st.markdown("""
    <div style="
        margin:10px;
        padding:12px 14px;
        border-radius:12px;
        background:rgba(255,255,255,0.08);
        color:white;
        font-size:14px;
    ">
        📊 Dashboard
    </div>
    """, unsafe_allow_html=True)

    # TOGGLES (BLUE SWITCHES)
    view_history = st.toggle("Show History", value=True)
    view_graph = st.toggle("Show Sleep Graph", value=False)
    view_score = st.toggle("Show Fatigue Score", value=False)

    # START CAMERA BUTTON (UI)
    if not st.session_state.camera_on:
        if st.button("▶ Start Camera", use_container_width=True, key="start_btn"):
            st.session_state.camera_on = True
            st.rerun()
    else:
        if st.button("⏹ Stop Camera", use_container_width=True, key="stop_btn"):
            st.session_state.camera_on = False
            st.rerun()
        st.markdown(
        "<style>.stButton>button{background:linear-gradient(90deg,#ef4444,#dc2626)!important;}</style>",
        unsafe_allow_html=True
        )


init_log()

# ================== CASCADES ==================
# Note: Ensure these XML files are in the same folder
try:
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
except:
    st.error("Haarcascade files not found.")

# ================== VARIABLES ==================
eyes_closed_start = None
beep_3s_done = False
last_beep_time = 0
BEEP_INTERVAL = 1

# ================== CAMERA CARD ==================
frame_placeholder = st.empty()
status_text = st.empty()
# FIX: Removed stray </div> here

# ================== CAMERA LOGIC ==================
if st.session_state.camera_on:
    cap = cv2.VideoCapture(0)

    while st.session_state.camera_on:
        ret, frame = cap.read()
        if not ret:
            st.error("Camera not accessible")
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        eyes_detected = False
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 255, 255), 1) # Added Box to see face
            roi_gray = gray[y:y+h, x:x+w]
            eyes = eye_cascade.detectMultiScale(roi_gray)
            if len(eyes) > 0:
                eyes_detected = True
                break

        if not eyes_detected:
            if eyes_closed_start is None:
                eyes_closed_start = time.time()

            elapsed = time.time() - eyes_closed_start
            status_text.error(f"⚠ Eyes Closed for {int(elapsed)} sec")

            if elapsed > 3 and not beep_3s_done:
                play_beep()
                beep_3s_done = True

            if elapsed > 10:
                now = time.time()
                if now - last_beep_time >= BEEP_INTERVAL:
                    play_beep()
                    last_beep_time = now

        else:
            if eyes_closed_start is not None:
                log_event(eyes_closed_start, time.time())

            eyes_closed_start = None
            beep_3s_done = False
            last_beep_time = 0
            status_text.success("✅ Eyes Open - Normal")

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_placeholder.image(frame, channels="RGB")

    cap.release()
else:
    status_text.info("📊 Camera stopped. Showing analytics data.")


# ================== LOAD DATA ==================
if view_history or view_graph or view_score:
    try:
        df = pd.read_csv(
            LOG_FILE,
            names=["Start Time", "End Time", "Duration (sec)", "Level"],
            parse_dates=["Start Time", "End Time"]
        )
        df["Duration (sec)"] = pd.to_numeric(df["Duration (sec)"], errors='coerce').fillna(0).astype(int)
    except:
        df = pd.DataFrame()
        
# ================== TOP STATS ==================
if not df.empty:
    total_events = len(df)
    danger_events = len(df[df["Level"] == "Danger"])
    avg_duration = int(df["Duration (sec)"].mean()) if total_events > 0 else 0

    html = f"""
    <div style="width:100%;display:flex;justify-content:center;margin-bottom:20px;">
        <div style="
            background:rgba(255,255,255,0.08);
            backdrop-filter:blur(18px);
            border-radius:18px;
            padding:18px 28px;
            display:flex;
            gap:35px;
            box-shadow:0 20px 40px rgba(0,0,0,0.45);
            color:white;
        ">
            <div style="text-align:center;">
                <div style="font-size:13px;color:#94a3b8;">Total Events</div>
                <div style="font-size:28px;font-weight:600;">
                    {total_events}
                </div>
            </div>

            <div style="text-align:center;">
                <div style="font-size:13px;color:#94a3b8;">Danger Events</div>
                <div style="font-size:28px;font-weight:600;color:#ef4444;">
                    {danger_events}
                </div>
            </div>

            <div style="text-align:center;">
                <div style="font-size:13px;color:#94a3b8;">Avg Duration</div>
                <div style="font-size:28px;font-weight:600;">
                    {avg_duration}s
                </div>
            </div>
        </div>
    </div>
    """
    components.html(html, height=120)


# ================== HISTORY ==================
if view_history and not df.empty:
    st.subheader("Drowsiness History")

    styled_df = df.style.map(
        lambda x: "background-color:#ef4444;color:white;" if x == "Danger" else "background-color:#facc15;color:black;",
        subset=["Level"]
    )

    st.dataframe(styled_df, use_container_width=True, height=400)
    # FIX: Removed stray </div> here

# ================== GRAPH ==================
if view_graph and not df.empty:
    st.subheader("Sleep Duration vs Time")

    fig, ax = plt.subplots(figsize=(10, 4))
    # Make plot transparent to fit dark theme
    fig.patch.set_facecolor('#0b1220')
    ax.set_facecolor('#0b1220')
    ax.tick_params(colors='white')
    ax.yaxis.label.set_color('white')
    ax.xaxis.label.set_color('white')
    
    ax.plot(df["Start Time"], df["Duration (sec)"], marker="o", color='#3b82f6')
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    plt.xticks(rotation=45)
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    st.pyplot(fig)
    # FIX: Removed stray </div> here

# ================== FATIGUE SCORE (ADVANCED DASHBOARD) ==================
if view_score and not df.empty:

    df_reset = df.iloc[st.session_state.fatigue_reset_index:]

    total_sleep = df_reset["Duration (sec)"].sum()
    danger_events = len(df_reset[df_reset["Level"] == "Danger"])
    total_events = len(df_reset)

    score = min(100, int(total_sleep * 0.5 + danger_events * 10 + total_events * 2))

    if score < 30:
        bar_color = "#22c55e"
        alert_color = "#064e3b"
        alert_text = "🟢 Driver is Safe"
    elif score < 60:
        bar_color = "#facc15"
        alert_color = "#78350f"
        alert_text = "🟡 Driver Needs Rest"
    else:
        bar_color = "#ef4444"
        alert_color = "#7f1d1d"
        alert_text = "🔴 High Risk – Immediate Rest Required"

    # ---------------- RESET BUTTON ----------------
    col1, col2 = st.columns([3,1])
    with col2:
        if st.button("♻ Reset Fatigue", use_container_width=True):
            st.session_state.show_reset_confirm = True

    # ---------------- CONFIRM MODAL ----------------
    if st.session_state.show_reset_confirm:
        st.warning("Confirm Reset?")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("✅ Yes", use_container_width=True):
                st.session_state.fatigue_reset_index = len(df)
                st.session_state.fatigue_reset_times.append(
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                st.session_state.show_reset_confirm = False
                st.rerun()
        with c2:
            if st.button("❌ No", use_container_width=True):
                st.session_state.show_reset_confirm = False
                st.rerun()

    # ---------------- GAUGE UI ----------------
    gauge_html = f"""
    <div style="
        background:#0f172a;
        padding:25px;
        border-radius:18px;
        box-shadow:0 0 25px rgba(56,189,248,0.4);
        color:white;
        margin-top:20px;
    ">
        <h3>🧠 Driver Fatigue Score</h3>

        <svg width="100%" height="160" viewBox="0 0 200 100">
            <path d="M10 100 A90 90 0 0 1 190 100" 
                fill="none" stroke="#1e293b" stroke-width="12"/>
            <path d="M10 100 A90 90 0 0 1 190 100"
                fill="none"
                stroke="{bar_color}"
                stroke-width="12"
                stroke-dasharray="{score*2.83},999"/>
        </svg>

        <div style="text-align:center;font-size:32px;font-weight:700;">
            {score} / 100
        </div>

        <div style="
            margin-top:15px;
            padding:12px;
            border-radius:12px;
            background:{alert_color};
            text-align:center;
            font-weight:600;">
            {alert_text}
        </div>
    </div>
    """

    components.html(gauge_html, height=400)

    # ---------------- RESET HISTORY ----------------
    if st.session_state.fatigue_reset_times:
        st.markdown("### 🕒 Reset History")
        for i,t in enumerate(st.session_state.fatigue_reset_times,1):
            st.write(f"{i}. {t}")