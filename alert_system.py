"""
alert_system.py  –  Real-time flood alert engine for FloodSense
Handles: Email (SMTP), SMS (Twilio), Browser Push (Flask-SSE), In-App log
"""

import smtplib
import json
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from threading import Lock

# ── Optional Twilio (SMS) ──────────────────────────────────────────────────
try:
    from twilio.rest import Client as TwilioClient
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False

# ── In-memory alert log (replace with SQLite/DB in production) ─────────────
_alert_log = []
_log_lock  = Lock()

# ── SSE subscribers ────────────────────────────────────────────────────────
_sse_subscribers = []
_sse_lock = Lock()


# ════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION  –  fill these from environment variables
# ════════════════════════════════════════════════════════════════════════════
class AlertConfig:
    # Email (Gmail SMTP example)
    SMTP_HOST     = os.getenv("SMTP_HOST",     "smtp.gmail.com")
    SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER     = os.getenv("SMTP_USER",     "")          # your Gmail
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")          # App Password
    ALERT_FROM    = os.getenv("ALERT_FROM",    "FloodSense Alerts <your@gmail.com>")

    # Twilio SMS
    TWILIO_SID    = os.getenv("TWILIO_SID",    "")
    TWILIO_TOKEN  = os.getenv("TWILIO_TOKEN",  "")
    TWILIO_FROM   = os.getenv("TWILIO_FROM",   "")          # +1xxxxxxxxxx

    # Risk thresholds that trigger alerts
    # Keys match your model's output labels
    ALERT_LEVELS  = {"High", "Critical"}


# ════════════════════════════════════════════════════════════════════════════
#  RISK LEVEL HELPERS
# ════════════════════════════════════════════════════════════════════════════
RISK_EMOJI = {
    "Low":      "🟢",
    "Medium":   "🟡",
    "High":     "🔴",
    "Critical": "🚨",
}

def should_alert(risk_level: str) -> bool:
    return risk_level in AlertConfig.ALERT_LEVELS


# ════════════════════════════════════════════════════════════════════════════
#  EMAIL ALERT
# ════════════════════════════════════════════════════════════════════════════
def send_email_alert(to_email: str, prediction: dict) -> dict:
    """
    prediction = {
        "risk_level": "High",
        "area": "Chetput",
        "confidence": 95,
        "latitude": 13.04,
        "longitude": 80.23,
        "rainfall": 12.5,
        "timestamp": "2026-06-15 12:38:04"
    }
    """
    if not AlertConfig.SMTP_USER:
        return {"success": False, "error": "SMTP not configured"}

    risk  = prediction.get("risk_level", "Unknown")
    area  = prediction.get("area", "Unknown Area")
    emoji = RISK_EMOJI.get(risk, "⚠️")
    ts    = prediction.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    subject = f"{emoji} FloodSense Alert: {risk} Flood Risk – {area}"

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;background:#0d1117;color:#e6edf3;padding:24px;">
      <div style="max-width:520px;margin:auto;background:#161b22;border-radius:12px;padding:28px;
                  border:1px solid #30363d;">
        <h2 style="color:#f0883e;margin:0 0 8px">{emoji} Flood Risk Alert</h2>
        <p style="color:#8b949e;margin:0 0 20px;font-size:13px">{ts}</p>

        <div style="background:#21262d;border-radius:8px;padding:16px;margin-bottom:16px;">
          <p style="margin:0;font-size:24px;font-weight:bold;color:{'#f85149' if risk=='Critical' else '#e3b341' if risk=='High' else '#3fb950'}">
            {risk.upper()} RISK
          </p>
          <p style="margin:4px 0 0;color:#8b949e;font-size:13px">Confidence: {prediction.get('confidence',0)}%</p>
        </div>

        <table style="width:100%;border-collapse:collapse;font-size:14px;">
          <tr><td style="color:#8b949e;padding:6px 0">📍 Area</td>
              <td style="color:#e6edf3;font-weight:bold">{area}</td></tr>
          <tr><td style="color:#8b949e;padding:6px 0">🌧️ Rainfall</td>
              <td style="color:#e6edf3">{prediction.get('rainfall',0)} mm/hr</td></tr>
          <tr><td style="color:#8b949e;padding:6px 0">📌 Coordinates</td>
              <td style="color:#e6edf3">{prediction.get('latitude','')}, {prediction.get('longitude','')}</td></tr>
          <tr><td style="color:#8b949e;padding:6px 0">🌡️ Temperature</td>
              <td style="color:#e6edf3">{prediction.get('temperature','N/A')}°C</td></tr>
          <tr><td style="color:#8b949e;padding:6px 0">💧 Humidity</td>
              <td style="color:#e6edf3">{prediction.get('humidity','N/A')}%</td></tr>
        </table>

        <div style="margin-top:20px;padding:12px;background:#1c2128;border-left:3px solid #f85149;border-radius:4px;">
          <p style="margin:0;color:#f85149;font-size:13px;font-weight:bold">⚠️ Safety Advisory</p>
          <p style="margin:6px 0 0;color:#8b949e;font-size:13px">
            {_get_advisory(risk)}
          </p>
        </div>

        <p style="margin-top:20px;font-size:11px;color:#484f58;text-align:center">
          Sent by FloodSense AI · Real-Time Flood Prediction System
        </p>
      </div>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = AlertConfig.ALERT_FROM
    msg["To"]      = to_email
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(AlertConfig.SMTP_HOST, AlertConfig.SMTP_PORT) as server:
            server.starttls()
            server.login(AlertConfig.SMTP_USER, AlertConfig.SMTP_PASSWORD)
            server.sendmail(AlertConfig.SMTP_USER, to_email, msg.as_string())
        return {"success": True, "method": "email", "to": to_email}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ════════════════════════════════════════════════════════════════════════════
#  SMS ALERT  (Twilio)
# ════════════════════════════════════════════════════════════════════════════
def send_sms_alert(to_phone: str, prediction: dict) -> dict:
    """to_phone must be E.164 format, e.g. +919876543210"""
    if not TWILIO_AVAILABLE:
        return {"success": False, "error": "twilio package not installed. Run: pip install twilio"}
    if not AlertConfig.TWILIO_SID:
        return {"success": False, "error": "Twilio not configured"}

    risk  = prediction.get("risk_level", "Unknown")
    area  = prediction.get("area", "Unknown")
    conf  = prediction.get("confidence", 0)
    rain  = prediction.get("rainfall", 0)
    emoji = RISK_EMOJI.get(risk, "⚠️")

    body = (
        f"{emoji} FLOODSENSE ALERT\n"
        f"Risk: {risk} ({conf}% confidence)\n"
        f"Area: {area}\n"
        f"Rainfall: {rain} mm/hr\n"
        f"Advisory: {_get_advisory(risk)}\n"
        f"Time: {datetime.now().strftime('%H:%M, %d %b %Y')}"
    )

    try:
        client  = TwilioClient(AlertConfig.TWILIO_SID, AlertConfig.TWILIO_TOKEN)
        message = client.messages.create(body=body, from_=AlertConfig.TWILIO_FROM, to=to_phone)
        return {"success": True, "method": "sms", "sid": message.sid, "to": to_phone}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ════════════════════════════════════════════════════════════════════════════
#  BROWSER PUSH  (Server-Sent Events)
# ════════════════════════════════════════════════════════════════════════════
def push_sse_alert(prediction: dict):
    """Push alert to all connected browser tabs via SSE."""
    payload = json.dumps({
        "type":       "flood_alert",
        "risk_level": prediction.get("risk_level"),
        "area":       prediction.get("area"),
        "confidence": prediction.get("confidence"),
        "rainfall":   prediction.get("rainfall"),
        "timestamp":  prediction.get("timestamp", datetime.now().isoformat()),
        "advisory":   _get_advisory(prediction.get("risk_level", ""))
    })
    dead = []
    with _sse_lock:
        for q in _sse_subscribers:
            try:
                q.put_nowait(f"data: {payload}\n\n")
            except Exception:
                dead.append(q)
        for q in dead:
            _sse_subscribers.remove(q)


def register_sse_subscriber(queue):
    with _sse_lock:
        _sse_subscribers.append(queue)

def unregister_sse_subscriber(queue):
    with _sse_lock:
        if queue in _sse_subscribers:
            _sse_subscribers.remove(queue)


# ════════════════════════════════════════════════════════════════════════════
#  IN-APP ALERT LOG
# ════════════════════════════════════════════════════════════════════════════
def log_alert(prediction: dict, channels: list):
    entry = {
        "id":         len(_alert_log) + 1,
        "timestamp":  datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "risk_level": prediction.get("risk_level"),
        "area":       prediction.get("area"),
        "confidence": prediction.get("confidence"),
        "channels":   channels,
    }
    with _log_lock:
        _alert_log.append(entry)
        if len(_alert_log) > 100:       # keep last 100
            _alert_log.pop(0)
    return entry

def get_alert_log():
    with _log_lock:
        return list(reversed(_alert_log))


# ════════════════════════════════════════════════════════════════════════════
#  MASTER DISPATCH  –  call this from app.py after every prediction
# ════════════════════════════════════════════════════════════════════════════
def dispatch_alerts(prediction: dict, email: str = "", phone: str = "") -> dict:
    """
    Call after every flood prediction.
    Only fires external alerts when risk is High / Critical.
    Always pushes SSE + logs.
    """
    risk      = prediction.get("risk_level", "")
    results   = {}
    channels  = ["sse"]

    # Always push to connected browser tabs
    push_sse_alert(prediction)

    if should_alert(risk):
        if email:
            results["email"] = send_email_alert(email, prediction)
            if results["email"].get("success"):
                channels.append("email")

        if phone:
            results["sms"] = send_sms_alert(phone, prediction)
            if results["sms"].get("success"):
                channels.append("sms")

    log_entry = log_alert(prediction, channels)
    results["log"] = log_entry
    results["alert_fired"] = should_alert(risk)
    return results


# ════════════════════════════════════════════════════════════════════════════
#  ADVISORY TEXT
# ════════════════════════════════════════════════════════════════════════════
def _get_advisory(risk_level: str) -> str:
    advisories = {
        "Low":      "No immediate action needed. Monitor conditions.",
        "Medium":   "Stay informed. Avoid low-lying areas if rainfall increases.",
        "High":     "Avoid waterlogged roads. Move valuables to higher floors. Stay indoors.",
        "Critical": "EVACUATE immediately if in flood-prone area. Contact emergency services: 112.",
    }
    return advisories.get(risk_level, "Monitor local conditions closely.")
