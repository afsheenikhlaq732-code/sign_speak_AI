import streamlit as st
import base64
import sqlite3
import hashlib
import secrets
import os
import io
import datetime
import html
import random
import re

# =========================================================
# SIGN SPEAK AI | Single-file Streamlit application
# =========================================================

st.set_page_config(
    page_title="Sign Speak AI",
    page_icon="🗣️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "sign_speak_ai.db"

# -------------------- DATABASE --------------------

def get_db():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    con = get_db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            action TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            rating INTEGER,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    con.commit()
    con.close()

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        bytes.fromhex(salt), 200_000
    ).hex()
    return salt, digest

def verify_password(password, salt, saved_hash):
    _, digest = hash_password(password, salt)
    return secrets.compare_digest(digest, saved_hash)

def record_activity(action):
    user = st.session_state.get("user")
    if not user:
        return
    con = get_db()
    con.execute(
        "INSERT INTO activity(email, action, created_at) VALUES (?, ?, ?)",
        (user["email"], action, datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    con.commit()
    con.close()

init_db()

# -------------------- SESSION STATE --------------------

defaults = {
    "user": None,
    "sentence_words": [],
    "ocr_text": "",
    "tutor_messages": [],
    "last_tts": None,
    "voice_result": "",
    "saved_messages": [],
    "quiz": None
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# -------------------- SIGN LANGUAGE SAMPLE DATA --------------------

SIGNS = {
    "hello": "Open hand near the forehead, then move it outward.",
    "thank you": "Move a flat hand forward from the chin.",
    "please": "Move a flat hand in a circle over the chest.",
    "sorry": "Make a fist and move it in a small circle over the chest.",
    "yes": "Move a closed fist up and down, like a nod.",
    "no": "Bring the index and middle fingers down toward the thumb.",
    "water": "Form a W handshape and tap near the chin.",
    "food": "Bring pinched fingers toward the mouth.",
    "help": "Place one fist on the other open palm and lift both hands.",
    "good": "Move a flat hand forward from the chin.",
    "friend": "Hook the index fingers together, then switch.",
    "family": "Make F handshapes and move them in a circle.",
    "school": "Bring the hands together in a clapping motion.",
    "love": "Cross both arms over the chest.",
    "home": "Touch the cheek area with pinched fingers."
}

PHRASES = {
    "Greetings": ["Hello", "Good morning", "How are you?", "Thank you", "Goodbye"],
    "Daily needs": ["I need", "water", "food", "help", "the washroom", "medicine"],
    "Feelings": ["I am", "happy", "sad", "tired", "in pain", "fine"],
    "Places": ["Please take me to", "home", "school", "hospital", "the market"]
}

# -------------------- PICTURES AND URDU WORDS --------------------

PICTURES = {
    "Hello": "👋 ہیلو", "Good morning": "🌅 صبح بخیر", "How are you?": "🙂 آپ کیسے ہیں؟",
    "Thank you": "🙏 شکریہ", "Goodbye": "👋 خدا حافظ", "I need": "👉 مجھے چاہیے",
    "water": "💧 پانی", "food": "🍎 کھانا", "help": "🤝 مدد", "the washroom": "🚻 واش روم",
    "medicine": "💊 دوا", "I am": "🧒 میں ہوں", "happy": "😄 خوش", "sad": "😢 اداس",
    "tired": "😴 تھکا ہوا", "in pain": "🤕 درد", "fine": "👍 ٹھیک",
    "Please take me to": "🚶 مجھے لے چلیں", "home": "🏠 گھر", "school": "🏫 اسکول",
    "hospital": "🏥 ہسپتال", "the market": "🛒 بازار", "please": "🥺 براہِ کرم",
    "sorry": "😔 معاف کیجیے", "yes": "✅ ہاں", "no": "❌ نہیں", "good": "👍 اچھا",
    "friend": "🧑‍🤝‍🧑 دوست", "family": "👨‍👩‍👧 خاندان", "love": "❤️ پیار"
}

def with_picture(word):
    picture = PICTURES.get(word) or PICTURES.get(word.capitalize())
    if not picture:
        return word
    icon, urdu = picture.split(" ", 1)
    return f"{icon} {word} · {urdu}"

# -------------------- DESIGN / CSS --------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@400;500;600;700&family=Nunito:wght@400;600;700;800&display=swap');
.stApp {background:radial-gradient(circle at 90% 8%,#ffd93daa,transparent 26%),radial-gradient(circle at 6% 55%,#ff8fab66,transparent 28%),radial-gradient(circle at 80% 90%,#8ce99a77,transparent 30%),linear-gradient(180deg,#bfe9ff 0%,#eefaff 55%,#fff6cc 100%);color:#14245c;font-family:'Nunito',sans-serif;}
html, body, [class*="css"] {font-family:'Nunito',sans-serif;}
[data-testid="stHeader"] {background:transparent;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#ffe45c 0%,#ffd1dc 55%,#bfe9ff 100%);border-right:5px solid #ff6b8b;}
[data-testid="stSidebar"] * {color:#14245c;}
[data-testid="stSidebar"] [data-testid="stRadio"] label,[data-testid="stSidebar"] [data-testid="stRadio"] label * {color:#14245c !important;}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:7px 9px;border-radius:14px;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {background:#ffffffaa;}
h1,h2,h3 {color:#14245c;font-family:'Fredoka',sans-serif;}
p,label,.stMarkdown {color:#14245c;}
[data-testid="stSidebar"] .section-kicker {color:#a61e4d;}
.hero {padding:36px;border-radius:30px;border:4px solid #ffd43b;background:linear-gradient(135deg,#fff 0%,#fff3b0 55%,#ffd1dc 100%);box-shadow:0 8px 0 #74c0fc;}
.hero-kicker,.section-kicker,.feature-label {color:#c2255c;font-weight:800;letter-spacing:2px;font-size:12px;}
.hero h1 {font-size:clamp(36px,5vw,58px);line-height:1.1;margin:16px 0 12px;}
.hero p {max-width:590px;line-height:1.8;font-size:17px;}
.gradient {color:#6a35d9;}
.mascots {display:flex;flex-wrap:wrap;justify-content:center;gap:24px;margin:8px 0 18px;}
.mascot {text-align:center;font-family:'Fredoka',sans-serif;font-weight:600;color:#14245c;}
.mascot img {width:140px;animation:bounce 2.4s ease-in-out infinite;}
.mascot img:hover {animation:wiggle .6s ease-in-out infinite;cursor:pointer;}
@keyframes wiggle {0%,100% {transform:rotate(-9deg) scale(1.12);} 50% {transform:rotate(9deg) scale(1.12);}}
.mascot:nth-child(2) img {animation-delay:.4s;}
.mascot:nth-child(3) img {animation-delay:.8s;}
@keyframes bounce {0%,100% {transform:translateY(0);} 50% {transform:translateY(-14px) rotate(4deg);}}
@media (prefers-reduced-motion:reduce) {.mascot img,.mascot img:hover,.buddy img,.balloons span {animation:none;}}
.balloons {display:flex;justify-content:center;gap:34px;font-size:44px;margin:10px 0;}
.balloons span {display:inline-block;animation:floaty 3s ease-in-out infinite;}
.balloons span:nth-child(even) {animation-delay:1.2s;}
@keyframes floaty {0%,100% {transform:translateY(8px) rotate(-6deg);} 50% {transform:translateY(-14px) rotate(6deg);}}
.buddy {display:flex;align-items:center;gap:14px;margin-bottom:12px;}
.buddy img {width:80px;animation:bounce 2.4s ease-in-out infinite;}
.buddy div {background:#fff;border:3px solid #ffd43b;border-radius:20px;padding:12px 18px;font-weight:700;color:#14245c;}
.section-title {font-family:'Fredoka',sans-serif;font-size:30px;font-weight:700;margin:8px 0 5px;color:#14245c;}
.section-desc {color:#47507d;margin-bottom:20px;}
.feature-card {background:#fff;border:4px solid #22b8f0;border-radius:24px;padding:22px;min-height:205px;margin-bottom:15px;transition:transform .25s ease;}
.feature-card:hover {border-color:#ff6b8b;transform:translateY(-4px) rotate(-.5deg);}
.feature-icon {font-size:44px;margin-bottom:10px;}
.feature-card p {font-size:15px;line-height:1.6;}
.panel {background:#fff;border:4px dashed #ff922b;border-radius:24px;padding:27px;}
.small-panel {background:#fff;border:3px solid #69db7c;border-radius:18px;padding:18px;}
.stat-number {color:#6a35d9;font-family:'Fredoka',sans-serif;font-size:30px;font-weight:700;}
.muted {color:#47507d;font-size:14px;}
.pill {display:inline-block;padding:7px 14px;border-radius:30px;background:#6a35d9;color:#fff;font-size:11px;font-weight:800;margin:4px 5px 4px 0;}
.stButton > button,.stDownloadButton > button {background:#ffd43b;color:#14245c;border:3px solid #14245c;border-radius:30px;min-height:48px;font-weight:800;box-shadow:0 4px 0 #14245c;}
.stButton > button p,.stDownloadButton > button p {color:#14245c;font-size:17px;}
.stButton > button:hover,.stDownloadButton > button:hover {background:#8ce99a;color:#14245c;border-color:#14245c;}
input,textarea {background:#fff !important;color:#14245c !important;-webkit-text-fill-color:#14245c !important;}
[data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="base-input"],[data-baseweb="select"] > div,[data-testid="stFileUploaderDropzone"],[data-testid="stChatInput"] > div {background:#fff !important;color:#14245c !important;}
[data-testid="stFileUploaderDropzone"] * {color:#14245c;}
[data-baseweb="popover"] ul,[data-baseweb="popover"] li {background:#fff;color:#14245c;}
[data-testid="stMetric"] {background:#fff;border:3px solid #69db7c;padding:16px;border-radius:18px;}
[data-testid="stMetricLabel"],[data-testid="stMetricValue"] {color:#14245c;}
.footer {text-align:center;border-top:4px dotted #ffd43b;padding:28px 10px;margin-top:40px;color:#47507d;}
div[data-testid="stExpander"] {background:#fff;border:3px solid #22b8f0;border-radius:18px;}
[data-testid="stRadio"] label,[data-testid="stRadio"] label * {color:#14245c !important;opacity:1 !important;}
.stButton > button:disabled {background:#e8ecf7;opacity:1;}
</style>
""", unsafe_allow_html=True)

# -------------------- CARTOON FRIENDS (original characters) --------------------

def svg_uri(body):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">{body}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()

EYES = ('<circle cx="44" cy="52" r="13" fill="#fff"><animate attributeName="r" values="13;13;1;13" keyTimes="0;0.9;0.95;1" dur="3.5s" repeatCount="indefinite"/></circle>'
        '<circle cx="76" cy="52" r="13" fill="#fff"><animate attributeName="r" values="13;13;1;13" keyTimes="0;0.9;0.95;1" dur="3.5s" repeatCount="indefinite"/></circle>'
        '<circle cx="46" cy="54" r="6" fill="#14245c"><animate attributeName="r" values="6;6;1;6" keyTimes="0;0.9;0.95;1" dur="3.5s" repeatCount="indefinite"/></circle>'
        '<circle cx="74" cy="54" r="6" fill="#14245c"><animate attributeName="r" values="6;6;1;6" keyTimes="0;0.9;0.95;1" dur="3.5s" repeatCount="indefinite"/></circle>')

MASCOTS = {
    "Ollie the Owl": svg_uri(
        '<path d="M22 40 L24 8 L50 24 Z M98 40 L96 8 L70 24 Z" fill="#3b2a8c"/>'
        '<ellipse cx="60" cy="66" rx="44" ry="48" fill="#5a48b8"/>'
        '<ellipse cx="60" cy="88" rx="26" ry="22" fill="#e0c3fc"/>'
        '<ellipse cx="19" cy="76" rx="10" ry="24" fill="#3b2a8c"><animateTransform attributeName="transform" type="rotate" values="0 22 58;28 22 58;0 22 58" dur="1s" repeatCount="indefinite"/></ellipse>'
        '<ellipse cx="101" cy="76" rx="10" ry="24" fill="#3b2a8c"><animateTransform attributeName="transform" type="rotate" values="0 98 58;-28 98 58;0 98 58" dur="1s" repeatCount="indefinite"/></ellipse>' + EYES +
        '<path d="M52 66 L68 66 L60 78 Z" fill="#ff9f1c"/>'),
    "Fifi the Frog": svg_uri(
        '<circle cx="42" cy="40" r="20" fill="#70c945"/><circle cx="78" cy="40" r="20" fill="#70c945"/>'
        '<ellipse cx="60" cy="74" rx="50" ry="38" fill="#70c945"/>' + EYES.replace('cy="52"', 'cy="40"').replace('cy="54"', 'cy="42"') +
        '<path d="M36 78 Q60 100 84 78" stroke="#27305a" stroke-width="5" fill="none" stroke-linecap="round"><animate attributeName="d" values="M36 78 Q60 100 84 78;M36 78 Q60 114 84 78;M36 78 Q60 100 84 78" dur="1.4s" repeatCount="indefinite"/></path>'),
    "Sunny": svg_uri(
        '<circle cx="60" cy="60" r="50" fill="none" stroke="#ff9f1c" stroke-width="12" stroke-dasharray="9 17"><animateTransform attributeName="transform" type="rotate" from="0 60 60" to="360 60 60" dur="8s" repeatCount="indefinite"/></circle>'
        '<circle cx="60" cy="60" r="38" fill="#ffd60a"/>' + EYES +
        '<path d="M44 74 Q60 90 76 74" stroke="#27305a" stroke-width="5" fill="none" stroke-linecap="round"/>'),
}

def ears(shape, pivot):
    return (f'<g>{shape}<animateTransform attributeName="transform" type="rotate" '
            f'values="-5 {pivot};5 {pivot};-5 {pivot}" dur="1.6s" repeatCount="indefinite"/></g>')

SMILE = '<path d="M46 80 Q60 94 74 80" stroke="#14245c" stroke-width="5" fill="none" stroke-linecap="round"/>'

MASCOTS["Bobo the Bear"] = svg_uri(
    ears('<circle cx="26" cy="28" r="18" fill="#c68642"/><circle cx="94" cy="28" r="18" fill="#c68642"/>', "60 60") +
    '<circle cx="60" cy="66" r="46" fill="#d99a5b"/><ellipse cx="60" cy="78" rx="24" ry="19" fill="#ffe8cc"/>' +
    EYES + '<circle cx="60" cy="70" r="6" fill="#14245c"/>' + SMILE)
MASCOTS["Mimi the Bunny"] = svg_uri(
    ears('<ellipse cx="42" cy="30" rx="12" ry="29" fill="#ffa8c5"/><ellipse cx="78" cy="30" rx="12" ry="29" fill="#ffa8c5"/>', "60 56") +
    '<circle cx="60" cy="72" r="42" fill="#ffc9de"/>' + EYES.replace('cy="52"', 'cy="62"').replace('cy="54"', 'cy="64"') +
    SMILE.replace("80", "86").replace("94", "100"))

def show_mascots():
    cards = "".join(
        f'<div class="mascot"><img src="{uri}" alt="Cartoon friend {name}"><br>{name}</div>'
        for name, uri in MASCOTS.items()
    )
    st.markdown(f'<div class="mascots">{cards}</div>', unsafe_allow_html=True)

def buddy_says(name, message):
    st.markdown(
        f'<div class="buddy"><img src="{MASCOTS[name]}" alt="{name}"><div>{name}: {message}</div></div>',
        unsafe_allow_html=True
    )

# -------------------- HELPERS --------------------

def speak_text(text, language="en", slow=False):
    from gtts import gTTS
    buffer = io.BytesIO()
    gTTS(text=text, lang=language, slow=slow or st.session_state.get("slow_speech", False)).write_to_fp(buffer)
    buffer.seek(0)
    return buffer.getvalue()

def tts_lang(text):
    return "ur" if re.search(r"[\u0600-\u06FF]", text) else "en"

def transcribe_audio(uploaded_audio):
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    with sr.AudioFile(uploaded_audio) as source:
        audio_data = recognizer.record(source)
    return recognizer.recognize_google(audio_data)

TUTOR_QA = {
    "What is Sign Speak AI?":
        "Sign Speak AI is an accessibility app that helps people learn signs and communicate.",
    "What does communication mean?":
        "Communication means sharing ideas, needs and feelings by speaking, writing, signs or pictures.",
    "What is Communication Mode?":
        "It lets you tap ready-made words to build a sentence and hear it spoken.",
    "What is Text-to-Speech?":
        "Text-to-Speech turns written text into spoken audio. In this app it speaks English.",
    "What is a sign language dictionary?":
        "It is a list of words with a description of how to sign each one.",
    "What is Sign Quiz?":
        "It is a game where you read a sign description and choose the matching word.",
    "What is Voice Search?":
        "You record a word, and the app searches for it in the sign dictionary.",
    "Who can use Sign Speak AI?":
        "Students, teachers, families and anyone who wants to learn or communicate with signs.",
    "Can Sign Speak AI help people communicate?":
        "Yes. Communication Mode, Text-to-Speech and Emergency Help can speak messages aloud.",
    "Does the tutor answer questions about anything?":
        "No. This tutor only answers these ten questions about the app.",
}

BUDDY_LINES = {
    "01": ("Fifi the Frog", "Type something and let's hear it!"),
    "02": ("Sunny", "Tap the words to make your message!"),
    "03": ("Ollie the Owl", "Pick a question and I will answer!"),
    "04": ("Sunny", "Come in, friend!"),
    "05": ("Fifi the Frog", "Let's learn some signs together!"),
    "06": ("Ollie the Owl", "I am listening!"),
    "07": ("Sunny", "Tell us what you think!"),
}

def page_header(number, title, subtitle):
    st.markdown(f"""
    <div class="section-kicker">SIGN SPEAK AI / MODULE {number}</div>
    <div class="section-title">{title}</div>
    <div class="section-desc">{subtitle}</div>
    """, unsafe_allow_html=True)
    buddy_says(*BUDDY_LINES[number])

# -------------------- SIDEBAR NAVIGATION --------------------

st.sidebar.markdown("""
<div style="padding:12px 4px 22px;">
    <div style="font-size:30px;">🗣️</div>
    <div style="font-family:Fredoka;font-size:23px;font-weight:700;">
        SIGN <span style="color:#c2255c;">SPEAK AI</span>
    </div>
    <div style="font-size:10px;letter-spacing:2px;color:#14245c;">
        TECHNOLOGY WITHOUT BARRIERS
    </div>
</div>
""", unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-kicker">NAVIGATION</div>', unsafe_allow_html=True)

pages = [
    "Home",
    "Text-to-Speech",
    "Communication Mode",
    "Sign speak AI Tutor",
    "User Accounts",
    "Sign Language Dictionary",
    "Voice Search",
    "Feedback & Accessibility",
    "Sign Quiz",
    "Emergency Help"
]

page = st.sidebar.radio("Go to", pages, label_visibility="collapsed")

st.sidebar.markdown("---")
st.sidebar.markdown('<div class="section-kicker">ACCESSIBILITY</div>', unsafe_allow_html=True)
large_text = st.sidebar.toggle("Large text")
high_contrast = st.sidebar.toggle("High contrast")
st.sidebar.toggle("Slow speech", key="slow_speech")

if large_text:
    st.markdown("<style>.stApp p,.stApp label {font-size:18px !important;}</style>", unsafe_allow_html=True)

if high_contrast:
    st.markdown("""
    <style>
    .stApp,[data-testid="stSidebar"],.hero,.panel,.small-panel,.feature-card,.buddy div,.mascot,
    [data-testid="stMetric"],div[data-testid="stExpander"],div[data-testid="stExpander"] summary,
    [data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="base-input"],[data-baseweb="select"] > div,
    [data-baseweb="popover"] ul,[data-baseweb="popover"] li,[data-testid="stFileUploaderDropzone"],
    [data-testid="stChatInput"] > div,input,textarea
        {background:#000 !important;color:#fff !important;-webkit-text-fill-color:#fff !important;}
    .stApp *:not(button):not(button *) {color:#fff !important;-webkit-text-fill-color:#fff !important;}
    .stButton > button,.stDownloadButton > button {background:#ffe600 !important;border-color:#fff !important;box-shadow:none !important;}
    .stButton > button *,.stDownloadButton > button * {color:#000 !important;-webkit-text-fill-color:#000 !important;}
    .pill {background:#000 !important;border:2px solid #fff;}
    </style>
    """, unsafe_allow_html=True)

if st.session_state.user:
    current_user = st.session_state.user
    st.sidebar.markdown("---")
    st.sidebar.success(f"Signed in: {current_user['name']}")
    st.sidebar.caption(current_user["role"])

# =========================================================
# PAGE 1: HOME
# =========================================================

if page == "Home":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">🌈 LEARN, PLAY AND TALK TOGETHER</div>
        <h1>Hello, little friend!<br><span class="gradient">Let's learn together.</span></h1>
        <p>
            Welcome to Sign Speak AI — an accessibility-focused platform
            bringing together smart learning, visual assistance, voice
            technology and inclusive communication.
        </p>
        <div style="position:relative;z-index:2;margin-top:20px;">
            <span class="pill">FUN LEARNING</span>
            <span class="pill">FOR EVERY CHILD</span>
            <span class="pill">TALK YOUR WAY</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="balloons" aria-hidden="true">' + "".join(f"<span>{b}</span>" for b in "🎈⭐🌈🦋🎈") + '</div>', unsafe_allow_html=True)
    show_mascots()
    st.markdown('<div class="section-kicker">DISCOVER THE PLATFORM</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Nine tools. One connected experience.</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-desc">Explore the features built to make everyday digital experiences more accessible.</div>', unsafe_allow_html=True)

    features = [
        ("🔊", "01 / AUDIO ACCESS", "Text-to-Speech",
         "Convert extracted or typed text into spoken audio."),
        ("💬", "02 / COMMUNICATION", "Communication Mode",
         "Select predefined phrases, build sentences and speak them aloud."),
        ("🤖", "03 / SMART LEARNING", "Sign speak AI Tutor",
         "Choose a question and get a simple answer."),
        ("🧑‍🎓", "04 / USER SPACE", "User Accounts",
         "Student and Teacher registration, login and separate dashboards."),
        ("🤟", "05 / SIGN SUPPORT", "Sign Language Dictionary",
         "Search useful sign-language words and read sample descriptions."),
        ("🎙️", "06 / VOICE INTERFACE", "Voice Search",
         "Use a recorded voice clip to search for words in the dictionary."),
        ("✦", "07 / COMMUNITY", "Feedback & Accessibility",
         "Share feedback and learn about the platform's accessibility features."),
        ("🧩", "08 / PRACTICE", "Sign Quiz",
         "Match sign descriptions to the right words."),
        ("🆘", "09 / SAFETY", "Emergency Help",
         "Show and speak urgent messages aloud.")
    ]

    for start in range(0, len(features), 2):
        left, right = st.columns(2)
        for col, feature in zip([left, right], features[start:start+2]):
            icon, label, title, description = feature
            with col:
                st.markdown(f"""
                <div class="feature-card">
                    <div class="feature-label">{label}</div>
                    <div class="feature-icon">{icon}</div>
                    <h3>{title}</h3>
                    <p>{description}</p>
                </div>
                """, unsafe_allow_html=True)

    st.markdown("""
    <div class="panel">
        <div class="section-kicker">OUR PURPOSE</div>
        <h2 style="font-size:30px;">A more inclusive digital world.</h2>
        <p style="line-height:1.9;">
            Sign Speak AI brings multiple accessibility tools into one place.
            It aims to support people who face visual, speech, hearing or
            learning barriers through practical technology.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-title">The technology behind the experience</div>', unsafe_allow_html=True)
    tech_cols = st.columns(3)
    tech = [("TTS", "Audio generation"),
            ("AI", "Learning assistance"), ("ASR", "Speech recognition")]
    for col, (name, detail) in zip(tech_cols, tech):
        with col:
            st.markdown(f"""
            <div class="small-panel">
                <div class="stat-number">{name}</div>
                <div class="muted">{detail}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("""
    <div class="footer">
        <div style="font-size:25px;color:#6a35d9;font-weight:700;">🗣️ SIGN SPEAK AI</div>
        <div>Technology Without Barriers.</div>
        <div style="font-size:11px;margin-top:10px;">AI · ACCESSIBILITY · COMMUNICATION · INCLUSION</div>
    </div>
    """, unsafe_allow_html=True)

# =========================================================
# PAGE 3: TEXT TO SPEECH
# =========================================================

elif page == "Text-to-Speech":
    page_header("01", "Text-to-Speech", "Convert typed text into English audio.")

    text_to_read = st.text_area("Enter your text", height=220)
    if st.button("✦ Generate audio", use_container_width=True):
        if not text_to_read.strip():
            st.warning("Please enter some text first.")
        else:
            try:
                with st.spinner("Generating audio..."):
                    audio_bytes = speak_text(text_to_read, "en")
                st.success("Your audio is ready.")
                st.audio(audio_bytes, format="audio/mp3")
                st.download_button(
                    "Download MP3",
                    audio_bytes,
                    file_name="sign_speak_ai_speech.mp3",
                    mime="audio/mp3"
                )
                record_activity("Text-to-Speech")
            except Exception as error:
                st.error(f"Audio generation failed: {error}")
                st.info("gTTS needs an internet connection.")

# =========================================================
# PAGE 4: COMMUNICATION MODE
# =========================================================

elif page == "Communication Mode":
    page_header("02", "Communication Mode", "Build a sentence by selecting useful everyday phrases.")

    st.markdown("""
    <div class="panel">
        <div class="section-kicker">QUICK COMMUNICATION</div>
        <h2>Choose words. Create your message.</h2>
        <p>Select the phrase buttons below. Your sentence will be assembled in the message area.</p>
    </div>
    """, unsafe_allow_html=True)

    for category, words in PHRASES.items():
        st.markdown(f"#### {category}")
        columns = st.columns(min(len(words), 3))
        for index, word in enumerate(words):
            with columns[index % len(columns)]:
                if st.button(with_picture(word), key=f"phrase_{category}_{word}", use_container_width=True):
                    st.session_state.sentence_words.append(word)
                    st.rerun()

    sentence = " ".join(st.session_state.sentence_words)
    st.markdown("### Your message")
    st.text_area("Selected sentence", value=sentence, height=110, disabled=True)

    custom_word = st.text_input("Add your own word or phrase")
    c1, c3 = st.columns(2)

    with c1:
        if st.button("＋ Add custom", use_container_width=True):
            if custom_word.strip():
                st.session_state.sentence_words.append(custom_word.strip())
                st.rerun()

    with c3:
        if st.button("Clear message", use_container_width=True):
            st.session_state.sentence_words = []
            st.rerun()

    if sentence and st.button("⭐ Save message", use_container_width=True):
        if sentence not in st.session_state.saved_messages:
            st.session_state.saved_messages.append(sentence)

    for i, saved in enumerate(st.session_state.saved_messages):
        if st.button(f"🔊 {saved}", key=f"saved_{i}", use_container_width=True):
            try:
                st.audio(speak_text(saved, tts_lang(saved)), format="audio/mp3", autoplay=True)
            except Exception as error:
                st.error(f"Could not generate speech: {error}")

    if sentence:
        if st.button("🔊 Speak my message", use_container_width=True):
            try:
                audio = speak_text(sentence, tts_lang(sentence))
                st.audio(audio, format="audio/mp3")
                record_activity("Communication Mode speech")
            except Exception as error:
                st.error(f"Could not generate speech: {error}")

# =========================================================
# PAGE 5: AI TUTOR
# =========================================================

elif page == "Sign speak AI Tutor":
    page_header("03", "Sign speak AI Tutor", "Choose a question to learn about Sign Speak AI.")

    question = st.selectbox("Choose a question", list(TUTOR_QA), index=None, placeholder="Select a question...")
    if question:
        st.success(TUTOR_QA[question])
        if st.button("🔊 Read answer"):
            try:
                st.audio(speak_text(TUTOR_QA[question]), format="audio/mp3", autoplay=True)
            except Exception as error:
                st.error(f"Audio error: {error}")

# =========================================================
# PAGE 6: USER ACCOUNTS
# =========================================================

elif page == "User Accounts":
    page_header("04", "User Accounts", "Secure registration, login and role-based dashboards.")

    user = st.session_state.user

    if user:
        st.markdown(f"""
        <div class="panel">
            <div class="section-kicker">ACCOUNT DASHBOARD</div>
            <h2>Welcome, {html.escape(user['name'])}</h2>
            <p>You are signed in as <b>{user['role']}</b>.</p>
        </div>
        """, unsafe_allow_html=True)

        con = get_db()

        if user["role"] == "Student":
            activities = con.execute(
                "SELECT action, created_at FROM activity WHERE email=? ORDER BY id DESC LIMIT 20",
                (user["email"],)
            ).fetchall()
            st.metric("Recent recorded activities", len(activities))
            st.markdown("#### Your recent activity")
            if activities:
                st.dataframe(
                    [{"Activity": row[0], "Date": row[1]} for row in activities],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.caption("No activities recorded yet.")
        else:
            students = con.execute(
                "SELECT name, email FROM users WHERE role='Student' ORDER BY name"
            ).fetchall()
            st.metric("Registered students", len(students))
            st.markdown("#### Student list")
            if students:
                st.dataframe(
                    [{"Student": row[0], "Email": row[1]} for row in students],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.caption("No students registered yet.")

            activity_summary = con.execute("""
                SELECT u.name, COUNT(a.id) AS total
                FROM users u
                LEFT JOIN activity a ON a.email = u.email
                WHERE u.role = 'Student'
                GROUP BY u.id, u.name
                ORDER BY total DESC
            """).fetchall()

            st.markdown("#### Student activity overview")
            if activity_summary:
                st.dataframe(
                    [{"Student": row[0], "Activities": row[1]} for row in activity_summary],
                    use_container_width=True,
                    hide_index=True
                )

        con.close()

        if st.button("Log out"):
            st.session_state.user = None
            st.rerun()

    else:
        login_tab, register_tab = st.tabs(["Login", "Create account"])

        with login_tab:
            st.markdown("#### Welcome back")
            login_email = st.text_input("Email address", key="login_email")
            login_password = st.text_input("Password", type="password", key="login_password")

            if st.button("Login", use_container_width=True):
                con = get_db()
                row = con.execute(
                    "SELECT name, email, salt, password_hash, role FROM users WHERE email=?",
                    (login_email.strip().lower(),)
                ).fetchone()
                con.close()

                if row and verify_password(login_password, row[2], row[3]):
                    st.session_state.user = {
                        "name": row[0], "email": row[1], "role": row[4]
                    }
                    st.rerun()
                else:
                    st.error("Incorrect email or password.")

        with register_tab:
            st.markdown("#### Create your Sign Speak AI account")
            name = st.text_input("Full name", key="register_name")
            email = st.text_input("Email address", key="register_email")
            role = st.radio("Register as", ["Student", "Teacher"], horizontal=True)
            password = st.text_input("Create password", type="password", key="register_password")
            confirm_password = st.text_input("Confirm password", type="password")

            teacher_code = ""
            if role == "Teacher":
                teacher_code = st.text_input("Teacher access code", type="password")

            if st.button("Create account", use_container_width=True):
                if not name.strip() or not email.strip() or not password:
                    st.error("Please complete all fields.")
                elif "@" not in email or "." not in email:
                    st.error("Please enter a valid email address.")
                elif len(password) < 8:
                    st.error("Password must contain at least 8 characters.")
                elif role == "Teacher" and (
                    not os.getenv("TEACHER_CODE")
                    or not secrets.compare_digest(teacher_code.encode(), os.getenv("TEACHER_CODE").encode())
                ):
                    st.error("Invalid teacher access code. Ask the administrator.")
                elif password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    salt, password_hash = hash_password(password)
                    try:
                        con = get_db()
                        con.execute(
                            "INSERT INTO users(name, email, salt, password_hash, role) VALUES (?, ?, ?, ?, ?)",
                            (name.strip(), email.strip().lower(), salt, password_hash, role)
                        )
                        con.commit()
                        con.close()
                        st.success("Account created. You can now log in.")
                    except sqlite3.IntegrityError:
                        st.error("An account with this email already exists.")

# =========================================================
# PAGE 7: SIGN LANGUAGE DICTIONARY
# =========================================================

elif page == "Sign Language Dictionary":
    page_header("05", "Sign Language Dictionary", "Search sample sign-language words and their descriptions.")

    search_word = st.text_input("Search for a word", placeholder="Try hello, thank you, water...")
    query = search_word.strip().lower()

    matches = {
        word: description for word, description in SIGNS.items()
        if query in word
    } if query else SIGNS

    st.markdown(f"**{len(matches)} result(s)**")

    if not matches:
        st.warning("No matching word found. Try another search.")
    else:
        for word, description in matches.items():
            with st.expander(f"🤟  {with_picture(word).replace(word, word.title(), 1)}"):
                st.write(description)

    st.info(
        "Educational note: these are sample descriptions, not a complete official sign-language dictionary. "
        "Sign languages differ by country and community. Add verified local sign-language videos for accuracy."
    )

# =========================================================
# PAGE 8: VOICE SEARCH
# =========================================================

elif page == "Voice Search":
    page_header("06", "Voice Search", "Use an audio recording to search the sign-language dictionary.")

    st.markdown("""
    <div class="panel">
        <div class="section-kicker">VOICE RECOGNITION</div>
        <h2>Speak a word. Find its meaning.</h2>
        <p>Upload a WAV recording containing a word such as “hello”, “water” or “thank you”.</p>
    </div>
    """, unsafe_allow_html=True)

    mic_audio = st.audio_input("Record with your microphone")
    uploaded = st.file_uploader("Or upload a WAV audio file", type=["wav"])
    audio_file = mic_audio or uploaded

    if audio_file:
        st.audio(audio_file)
        if st.button("🎙️ Transcribe and search", use_container_width=True):
            try:
                with st.spinner("Recognizing speech..."):
                    recognized = transcribe_audio(audio_file)
                st.session_state.voice_result = recognized
                record_activity("Voice Search")
                st.success(f"Recognized: {recognized}")
            except Exception as error:
                st.session_state.voice_result = ""
                st.error(f"Voice recognition failed: {error}")
                st.info("Use a clear WAV recording and ensure you have an internet connection.")

    if st.session_state.voice_result:
        recognized = st.session_state.voice_result
        st.markdown("### Search results")
        st.write(f"Recognized phrase: **{recognized}**")

        words_found = [
            (word, description)
            for word, description in SIGNS.items()
            if re.search(rf"\b{re.escape(word)}\b", recognized.lower())
        ]

        if words_found:
            for word, description in words_found:
                st.markdown(f"**{word.title()}**")
                st.write(description)
        else:
            st.warning("No matching dictionary entry was found.")

# =========================================================
# PAGE 9: FEEDBACK & ACCESSIBILITY
# =========================================================

elif page == "Feedback & Accessibility":
    page_header("07", "Feedback & Accessibility", "Help us improve the Sign Speak AI experience.")

    feedback_tab, accessibility_tab = st.tabs(["Share feedback", "Accessibility statement"])

    with feedback_tab:
        st.markdown("#### Your voice matters")
        feedback_name = st.text_input("Name (optional)")
        rating = st.slider("Rate your experience", 1, 5, 4)
        feedback_message = st.text_area("Write your feedback", height=150)

        if st.button("Submit feedback", use_container_width=True):
            if not feedback_message.strip():
                st.warning("Please write a message before submitting.")
            else:
                con = get_db()
                con.execute(
                    "INSERT INTO feedback(name, rating, message, created_at) VALUES (?, ?, ?, ?)",
                    (
                        feedback_name.strip(),
                        rating,
                        feedback_message.strip(),
                        datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
                    )
                )
                con.commit()
                con.close()
                st.success("Thank you! Your feedback has been submitted.")

    with accessibility_tab:
        st.markdown("""
        <div class="panel">
            <div class="section-kicker">ACCESS FOR EVERYONE</div>
            <h2>Accessibility Statement</h2>
            <p style="line-height:1.9;">
                Sign Speak AI aims to make digital learning and communication
                more accessible for people with different needs.
            </p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("#### Accessibility features")
        accessibility_items = [
            ("🔊", "Audio support", "Text-to-Speech reads text aloud."),
            ("💬", "Alternative communication", "Predefined phrases help users create messages."),
            ("🤟", "Sign-language reference", "A searchable dictionary provides sample sign descriptions."),
            ("🎙️", "Voice interaction", "Voice Search can recognize words from audio recordings."),
            ("🔎", "Display options", "Large text and high contrast options are available in the sidebar.")
        ]

        for icon, title, description in accessibility_items:
            st.markdown(f"""
            <div class="small-panel" style="margin-bottom:10px;">
                <b>{icon} {title}</b>
                <div class="muted">{description}</div>
            </div>
            """, unsafe_allow_html=True)

        st.caption(
            "Accessibility is an ongoing process. Some features may depend on installed software, "
            "internet access, language support and assistive technology."
        )

# =========================================================
# SIGN QUIZ
# =========================================================

elif page == "Sign Quiz":
    st.header("🧩 Sign Quiz")
    st.write("Read the description and choose the matching word.")

    def new_question():
        answer = random.choice(list(SIGNS))
        # skip words that share a description, so only one option is correct
        others = [w for w in SIGNS if w != answer and SIGNS[w] != SIGNS[answer]]
        options = random.sample(others, 3) + [answer]
        random.shuffle(options)
        previous = st.session_state.quiz or {"score": 0, "total": 0, "number": 0}
        st.session_state.quiz = {
            "answer": answer, "options": options, "done": False,
            "score": previous["score"], "total": previous["total"],
            "number": previous["number"] + 1
        }

    if st.session_state.quiz is None:
        new_question()
    quiz = st.session_state.quiz
    st.markdown(f'<div class="small-panel"><b>{SIGNS[quiz["answer"]]}</b></div>', unsafe_allow_html=True)
    choice = st.radio("Your answer", quiz["options"], index=None,
                      key=f"quiz_{quiz['number']}", disabled=quiz["done"])

    if st.button("Check answer", disabled=quiz["done"] or choice is None):
        quiz["done"] = True
        quiz["total"] += 1
        quiz["score"] += int(choice == quiz["answer"])
        record_activity("Sign Quiz")
        st.rerun()

    if quiz["done"]:
        if choice == quiz["answer"]:
            st.success("Correct! 🎉")
        else:
            st.error(f"The answer is: {quiz['answer']}")
        st.button("Next question", on_click=new_question)

    st.metric("Score", f"{quiz['score']} / {quiz['total']}")

# =========================================================
# EMERGENCY HELP
# =========================================================

elif page == "Emergency Help":
    st.header("🆘 Emergency Help")
    st.write("Tap a message to show it in large text and speak it aloud.")
    st.caption("This does not call or notify anyone.")

    for message in ["I need help", "Please call my family", "I need a doctor",
                    "I am lost", "I cannot speak. Please read my screen.",
                    "I cannot see. Please guide me."]:
        if st.button(message, use_container_width=True):
            st.markdown(f"# {message}")
            try:
                st.audio(speak_text(message), format="audio/mp3", autoplay=True)
            except Exception as error:
                st.error(f"Audio error: {error}")

# -------------------- GLOBAL FOOTER --------------------

if page != "Home":
    st.markdown("""
    <div class="footer">
        <b style="color:#6a35d9;">🗣️ SIGN SPEAK AI</b><br>
        <span>Technology Without Barriers.</span>
    </div>
    """, unsafe_allow_html=True)
