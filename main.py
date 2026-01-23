import streamlit as st
import cv2
import time
import base64
import csv
import av
import numpy as np
import threading
from datetime import datetime
import streamlit.components.v1 as components
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from streamlit_webrtc import webrtc_streamer, VideoTransformerBase, WebRtcMode, AudioProcessorBase

st.set_page_config(
    page_title="Driver Drowsiness Prevention",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ================== GLOBAL VARIABLES & THREAD LOCK ==================
# WebRTC runs in a separate thread, so we need a lock for CSV writing
lock = threading.Lock()

if "camera_on" not in st.session_state:
    st.session_state.camera_on = False
if "fatigue_reset_index" not in st.session_state:
    st.session_state.fatigue_reset_index = 0
if "fatigue_reset_times" not in st.session_state:
    st.session_state.fatigue_reset_times = []
if "show_reset_confirm" not in st.session_state:
    st.session_state.show_reset_confirm = False

# Global shared state (Thread-safe)
shared_state = {"alarm": False, "eyes_closed_start": None}

# ================== AUDIO (PRESERVED YOUR FUNCTION) ==================
def get_audio_base64():
    # Ensure beep.wav exists or handle error
    try:
        with open("beep.wav", "rb") as f:
            return base64.b64encode(f.read()).decode()
    except FileNotFoundError:
        return "" 

def play_beep():
    # Note: Cloud deployment pe direct HTML audio autoplay aksar block hota hai inside loop.
    # Isliye hum WebRTC AudioProcessor use karenge niche, par ye function aapke reference ke liye rakha hai.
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
    
    # Thread Lock lagaya hai taaki Cloud par CSV corrupt na ho
    with lock:
        with open(LOG_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.fromtimestamp(start_time).strftime("%Y-%m-%d %H:%M:%S"),
                datetime.fromtimestamp(end_time).strftime("%Y-%m-%d %H:%M:%S"),
                duration,
                level
            ])

init_log()

# ================== MODERN CSS (YOUR EXACT CSS) ==================
st.markdown("""
<style>
html, body, [class*="css"] {
    font-family: 'Segoe UI', sans-serif;
    background: linear-gradient(135deg, #0b1220, #111827, #020617);
}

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

/* WebRTC Button Styling to match your theme */
div[class*="webrtc"] button {
    background: linear-gradient(90deg, #2563eb, #1d4ed8) !important;
    color: white !important;
    border-radius: 14px !important;
    font-weight: 600 !important;
    border: none !important;
    padding: 10px 20px !important;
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

    # TOGGLES
    view_history = st.toggle("Show History", value=True)
    view_graph = st.toggle("Show Sleep Graph", value=False)
    view_score = st.toggle("Show Fatigue Score", value=False)

    st.markdown("---")
    st.info("ℹ️ **Deploy Mode:** Start Camera button is now on the main screen.")


# ================== WEBRTC LOGIC (REPLACES CV2.VIDEOCAPTURE) ==================

# Video Processor (Detects Eyes)
class DrowsinessVideoProcessor(VideoTransformerBase):
    def __init__(self):
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")

    def recv(self, frame):
        img = frame.to_ndarray(format="bgr24")
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
        eyes_detected = False

        for (x, y, w, h) in faces:
            roi_gray = gray[y:y+h, x:x+w]
            eyes = self.eye_cascade.detectMultiScale(roi_gray)
            if len(eyes) > 0:
                eyes_detected = True
                break

        if not eyes_detected:
            if shared_state["eyes_closed_start"] is None:
                shared_state["eyes_closed_start"] = time.time()

            elapsed = time.time() - shared_state["eyes_closed_start"]

            cv2.putText(img, f"Eyes Closed: {int(elapsed)}s", (30,50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,255), 2)

            if elapsed > 3:
                shared_state["alarm"] = True   # 🔔 BEEP ON

        else:
            shared_state["alarm"] = False      # 🔕 BEEP OFF

            if shared_state["eyes_closed_start"] is not None:
                log_event(shared_state["eyes_closed_start"], time.time())

            shared_state["eyes_closed_start"] = None
            cv2.putText(img, "Safe", (30,50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)

        return av.VideoFrame.from_ndarray(img, format="bgr24")

# Audio Processor (Plays Beep on Cloud)
class DrowsinessAudioProcessor(AudioProcessorBase):
    def __init__(self):
        self.sample_rate = 44100
        self.phase = 0

    def recv(self, frame: av.AudioFrame) -> av.AudioFrame:
        frame = frame.to_ndarray()
        samples = frame.shape[1]

        if shared_state["alarm"]:
            t = np.arange(samples)
            freq = 1000  # beep frequency
            beep = (np.sin(2*np.pi*freq*(t+self.phase)/self.sample_rate)*10000).astype(np.int16)

            stereo = np.vstack([beep, beep])
            self.phase += samples

            return av.AudioFrame.from_ndarray(stereo, layout="stereo", format="s16")
        else:
            silence = np.zeros((2, samples), dtype=np.int16)
            return av.AudioFrame.from_ndarray(silence, layout="stereo", format="s16")


# ================== MAIN LAYOUT ==================
col_cam, col_data = st.columns([1.5, 1])

with col_cam:
    st.markdown("### 🎥 Live Camera Feed")
    # Using WebRTC Streamer to replace Local CV2 Loop
    webrtc_streamer(
        key="drowsiness-cam",
        mode=WebRtcMode.SENDRECV,
        rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
        video_processor_factory=DrowsinessVideoProcessor,
        audio_processor_factory=DrowsinessAudioProcessor,
        media_stream_constraints={"video": True, "audio": True}, # Audio True zaruri hai beep ke liye
        async_processing=True,
    )

# ================== LOAD DATA (YOUR ORIGINAL LOGIC) ==================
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
with col_data:
    st.markdown("### 📊 Live Stats")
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
                    <div style="font-size:28px;font-weight:600;">{total_events}</div>
                </div>
                <div style="text-align:center;">
                    <div style="font-size:13px;color:#94a3b8;">Danger Events</div>
                    <div style="font-size:28px;font-weight:600;color:#ef4444;">{danger_events}</div>
                </div>
                <div style="text-align:center;">
                    <div style="font-size:13px;color:#94a3b8;">Avg Duration</div>
                    <div style="font-size:28px;font-weight:600;">{avg_duration}s</div>
                </div>
            </div>
        </div>
        """
        components.html(html, height=120)
    else:
        st.info("Start camera to generate stats.")

# ================== HISTORY ==================
if view_history and not df.empty:
    st.subheader("Drowsiness History")
    styled_df = df.style.map(
        lambda x: "background-color:#ef4444;color:white;" if x == "Danger" else "background-color:#facc15;color:black;",
        subset=["Level"]
    )
    st.dataframe(styled_df, use_container_width=True, height=400)

# ================== GRAPH ==================
if view_graph and not df.empty:
    st.subheader("Sleep Duration vs Time")
    fig, ax = plt.subplots(figsize=(10, 4))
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

# ================== FATIGUE SCORE ==================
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

    col1, col2 = st.columns([3,1])
    with col2:
        if st.button("♻ Reset Fatigue", use_container_width=True):
            st.session_state.show_reset_confirm = True

    if st.session_state.show_reset_confirm:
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

    gauge_html = f"""
    <div style="background:#0f172a; padding:25px; border-radius:18px; box-shadow:0 0 25px rgba(56,189,248,0.4); color:white; margin-top:20px;">
        <h3>🧠 Driver Fatigue Score</h3>
        <svg width="100%" height="160" viewBox="0 0 200 100">
            <path d="M10 100 A90 90 0 0 1 190 100" fill="none" stroke="#1e293b" stroke-width="12"/>
            <path d="M10 100 A90 90 0 0 1 190 100" fill="none" stroke="{bar_color}" stroke-width="12" stroke-dasharray="{score*2.83},999"/>
        </svg>
        <div style="text-align:center;font-size:32px;font-weight:700;">{score} / 100</div>
        <div style="margin-top:15px; padding:12px; border-radius:12px; background:{alert_color}; text-align:center; font-weight:600;">{alert_text}</div>
    </div>
    """
    components.html(gauge_html, height=400)

    if st.session_state.fatigue_reset_times:
        st.markdown("### 🕒 Reset History")
        for i,t in enumerate(st.session_state.fatigue_reset_times,1):
            st.write(f"{i}. {t}")