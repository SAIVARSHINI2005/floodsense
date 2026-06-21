"""
FloodSense - Mass Alert System
Sends Email + SMS to all registered users in the affected area
Includes nearest shelter + Google Maps link in email
"""
import sqlite3
import smtplib
import os
import math
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

DB_PATH = 'floodsense_users.db'

# ── Safe Zones ─────────────────────────────────────────────────────────────────
SAFE_ZONES = [
    {"name": "Nehru Indoor Stadium",          "type": "shelter",    "lat": 13.0732, "lon": 80.2609, "capacity": 6000},
    {"name": "Koyambedu Relief Camp",         "type": "shelter",    "lat": 13.0694, "lon": 80.1948, "capacity": 8000},
    {"name": "Jawaharlal Nehru Stadium",      "type": "shelter",    "lat": 13.0044, "lon": 80.2427, "capacity": 5000},
    {"name": "Anna Centenary Library",        "type": "shelter",    "lat": 13.0102, "lon": 80.2344, "capacity": 2000},
    {"name": "IIT Madras Campus",             "type": "shelter",    "lat": 12.9916, "lon": 80.2336, "capacity": 5000},
    {"name": "Government General Hospital",   "type": "hospital",   "lat": 13.0780, "lon": 80.2785, "capacity": 2300},
    {"name": "Rajiv Gandhi Govt Hospital",    "type": "hospital",   "lat": 13.1082, "lon": 80.2103, "capacity": 1800},
    {"name": "Stanley Medical College",       "type": "hospital",   "lat": 13.1085, "lon": 80.2921, "capacity": 1500},
    {"name": "Guindy National Park Hill",     "type": "highground", "lat": 13.0067, "lon": 80.2206, "capacity": 10000},
    {"name": "Nungambakkam Hill",             "type": "highground", "lat": 13.0596, "lon": 80.2418, "capacity": 5000},
    {"name": "Anna Nagar Tower Park",         "type": "highground", "lat": 13.0891, "lon": 80.2095, "capacity": 3000},
    {"name": "Sholinganallur Hillock",        "type": "highground", "lat": 12.9010, "lon": 80.2279, "capacity": 4000},
]

# ── Chennai area coordinates ───────────────────────────────────────────────────
AREA_COORDS = {
    "Velachery":      (12.9815, 80.2180),
    "T. Nagar":       (13.0418, 80.2341),
    "Adyar":          (13.0067, 80.2572),
    "Tambaram":       (12.9249, 80.1000),
    "Anna Nagar":     (13.0891, 80.2095),
    "Mylapore":       (13.0368, 80.2676),
    "Guindy":         (13.0067, 80.2206),
    "Perungudi":      (12.9653, 80.2461),
    "Sholinganallur": (12.9010, 80.2279),
    "Porur":          (13.0382, 80.1568),
    "Chromepet":      (12.9516, 80.1462),
    "Kodambakkam":    (13.0524, 80.2254),
    "Nungambakkam":   (13.0569, 80.2425),
    "Thiruvanmiyur":  (12.9830, 80.2594),
    "Saidapet":       (13.0215, 80.2233),
    "Madhavaram":     (13.1485, 80.2310),
    "Tondiarpet":     (13.1242, 80.2885),
    "Royapuram":      (13.1138, 80.2942),
    "Egmore":         (13.0732, 80.2609),
    "Alandur":        (13.0024, 80.2036),
}

# ── Haversine distance ─────────────────────────────────────────────────────────
def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))

# ── Find nearest safe zones ────────────────────────────────────────────────────
def find_nearest_zones(area, top_n=3):
    coords = AREA_COORDS.get(area)
    if not coords:
        return []
    lat, lon = coords
    scored = []
    for z in SAFE_ZONES:
        dist = haversine(lat, lon, z['lat'], z['lon'])
        scored.append({**z, 'distance_km': round(dist, 2)})
    scored.sort(key=lambda x: x['distance_km'])
    return scored[:top_n]

def get_google_maps_link(origin_area, dest_lat, dest_lon):
    coords = AREA_COORDS.get(origin_area)
    if coords:
        return f"https://www.google.com/maps/dir/{coords[0]},{coords[1]}/{dest_lat},{dest_lon}"
    return f"https://www.google.com/maps/search/{dest_lat},{dest_lon}"

# ── Database Setup ─────────────────────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS registered_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            area TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def add_user(name, area, email=None, phone=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('INSERT INTO registered_users (name, email, phone, area) VALUES (?, ?, ?, ?)',
              (name, email, phone, area))
    conn.commit()
    conn.close()
    print(f"✅ Added: {name} in {area}")

def get_users_by_area(area):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT name, email, phone FROM registered_users WHERE area = ?', (area,))
    users = c.fetchall()
    conn.close()
    return users

def get_all_users(area):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT id, name, email, phone, area FROM registered_users WHERE area = ?', (area,))
    users = c.fetchall()
    conn.close()
    return users

def delete_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('DELETE FROM registered_users WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()

# ── Email Sender ───────────────────────────────────────────────────────────────
def send_email(to_email, name, area, risk_level, probability, message, nearest_zones):
    gmail_user = os.getenv('GMAIL_USER')
    gmail_pass = os.getenv('GMAIL_APP_PASSWORD')

    if not gmail_user or not gmail_pass:
        print(f"⚠ Email not configured. Skipping email to {to_email}")
        return False

    color = "#ff4444" if risk_level == "Critical" else "#ff8800"
    icon  = "🚨" if risk_level == "Critical" else "⚠️"

    # Build nearest zones HTML
    zones_html = ""
    for i, z in enumerate(nearest_zones, 1):
        maps_link = get_google_maps_link(area, z['lat'], z['lon'])
        type_icon = "🏠" if z['type'] == 'shelter' else "🏥" if z['type'] == 'hospital' else "⛰️"
        zones_html += f"""
        <div style="background:#1a1a2e;border-left:4px solid {color};padding:12px;margin:8px 0;border-radius:6px;">
            <div style="font-weight:bold;color:#ffffff;">{type_icon} {z['name']}</div>
            <div style="color:#aaaaaa;font-size:13px;margin-top:4px;">
                📍 {z['distance_km']} km away &nbsp;|&nbsp; 
                👥 Capacity: {z['capacity']} people &nbsp;|&nbsp;
                🏷️ {z['type'].capitalize()}
            </div>
            <a href="{maps_link}" 
               style="display:inline-block;margin-top:8px;background:#4285f4;color:white;
                      padding:6px 14px;border-radius:4px;text-decoration:none;font-size:13px;">
                🗺️ Get Directions on Google Maps
            </a>
        </div>
        """

    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#0d0d0d;padding:20px;color:#ffffff;">
      <div style="max-width:620px;margin:auto;background:#161b22;border-radius:12px;overflow:hidden;">

        <!-- Header -->
        <div style="background:{color};padding:24px;text-align:center;">
          <h1 style="color:white;margin:0;font-size:22px;">{icon} FLOOD ALERT — {risk_level.upper()} RISK</h1>
        </div>

        <!-- Body -->
        <div style="padding:24px;">
          <p style="font-size:15px;">Dear <strong>{name}</strong>,</p>
          <p style="color:#cccccc;">FloodSense has detected a <strong style="color:{color};">{risk_level} flood risk</strong> in your area.</p>

          <!-- Risk Info -->
          <div style="background:#21262d;border-radius:8px;padding:16px;margin:16px 0;">
            <div>📍 <strong>Area:</strong> {area}</div>
            <div>⚡ <strong>Risk Level:</strong> <span style="color:{color};">{risk_level}</span></div>
            <div>📊 <strong>Flood Probability:</strong> {probability}%</div>
          </div>

          <!-- Warning Message -->
          <p style="color:{color};font-weight:bold;font-size:15px;border:1px solid {color};padding:12px;border-radius:8px;">
            {message}
          </p>

          <!-- Nearest Safe Zones -->
          <h3 style="color:#f97316;margin-top:24px;">🚗 Nearest Safe Zones & Evacuation Routes</h3>
          <p style="color:#888;font-size:13px;">Click "Get Directions" to navigate from your area to the safe zone:</p>
          {zones_html}

          <!-- Emergency Contacts -->
          <div style="background:#21262d;border-radius:8px;padding:16px;margin-top:20px;">
            <h4 style="color:#f97316;margin:0 0 10px;">🆘 Emergency Contacts</h4>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:13px;">
              <div>🚨 Emergency: <strong>112</strong></div>
              <div>🌊 Flood Control: <strong>1913</strong></div>
              <div>🏙️ Chennai Corp: <strong>044-1077</strong></div>
              <div>🪖 NDRF: <strong>1800-425-1987</strong></div>
            </div>
          </div>

          <hr style="border-color:#30363d;margin-top:24px;">
          <p style="color:#555;font-size:12px;text-align:center;">
            This is an automated alert from FloodSense AI Flood Prediction System.<br>
            Stay safe and follow local authority instructions.
          </p>
        </div>
      </div>
    </body></html>
    """

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"{icon} FloodSense Alert: {risk_level} Flood Risk in {area} — Evacuation Routes Inside"
        msg['From']    = gmail_user
        msg['To']      = to_email
        msg.attach(MIMEText(html, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(gmail_user, gmail_pass)
            server.sendmail(gmail_user, to_email, msg.as_string())

        print(f"✅ Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Email failed for {to_email}: {e}")
        return False

# ── SMS Sender ─────────────────────────────────────────────────────────────────
def send_sms(to_phone, area, risk_level, probability, message, nearest_zone=None):
    try:
        from twilio.rest import Client
        sid   = os.getenv('TWILIO_ACCOUNT_SID')
        token = os.getenv('TWILIO_AUTH_TOKEN')
        from_ = os.getenv('TWILIO_PHONE')

        if not all([sid, token, from_]):
            print(f"⚠ Twilio not configured. Skipping SMS to {to_phone}")
            return False

        # Include nearest shelter in SMS
        shelter_line = ""
        if nearest_zone:
            maps_link = get_google_maps_link(area, nearest_zone['lat'], nearest_zone['lon'])
            shelter_line = f"\n\n🏠 Nearest shelter: {nearest_zone['name']} ({nearest_zone['distance_km']}km)\n📍 {maps_link}"

        body = (
            f"🚨 FloodSense Alert\n"
            f"Area: {area}\n"
            f"Risk: {risk_level} ({probability}%)\n"
            f"{message}"
            f"{shelter_line}\n\n"
            f"Emergency: 112 | Flood: 1913"
        )
        client = Client(sid, token)
        client.messages.create(body=body, from_=from_, to=to_phone)
        print(f"✅ SMS sent to {to_phone}")
        return True
    except Exception as e:
        print(f"❌ SMS failed for {to_phone}: {e}")
        return False

# ── Mass Alert Trigger ─────────────────────────────────────────────────────────
def trigger_mass_alert(area, risk_level, probability):
    if risk_level not in ['High', 'Critical']:
        return {'sent': 0, 'skipped': True, 'reason': 'Risk too low'}

    users = get_users_by_area(area)
    if not users:
        print(f"⚠ No registered users in {area}")
        return {'sent': 0, 'skipped': True, 'reason': 'No users in area'}

    if risk_level == 'Critical':
        message = "🚨 EVACUATE immediately if in flood-prone area. Contact emergency services: 112."
    else:
        message = "⚠️ Stay indoors, avoid low-lying areas. Monitor local updates."

    # Find nearest safe zones for this area
    nearest_zones = find_nearest_zones(area, top_n=3)

    sent_count = 0
    for name, email, phone in users:
        if email:
            send_email(email, name, area, risk_level, probability, message, nearest_zones)
            sent_count += 1
        if phone:
            top_zone = nearest_zones[0] if nearest_zones else None
            send_sms(phone, area, risk_level, probability, message, top_zone)
            sent_count += 1

    print(f"\n📢 Mass alert sent to {len(users)} people in {area}")
    return {'sent': len(users), 'skipped': False}

# ── Init DB on import ──────────────────────────────────────────────────────────
init_db()