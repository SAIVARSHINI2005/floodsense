"""
alert_routes.py  –  Flask blueprint for alert endpoints
Add to your app.py:  from alert_routes import alert_bp; app.register_blueprint(alert_bp)
"""

import queue
import json
from flask import Blueprint, request, jsonify, Response, stream_with_context
from alert_system import (
    dispatch_alerts, get_alert_log,
    register_sse_subscriber, unregister_sse_subscriber
)

alert_bp = Blueprint("alerts", __name__)


# ── 1.  TRIGGER ALERT  ────────────────────────────────────────────────────
# Call this from your existing /predict route after getting the prediction.
# Example payload:
# {
#   "risk_level": "High", "area": "Chetput", "confidence": 95,
#   "latitude": 13.04, "longitude": 80.23, "rainfall": 12.5,
#   "temperature": 38.4, "humidity": 50,
#   "email": "user@example.com",          ← optional
#   "phone": "+919876543210"              ← optional
# }
@alert_bp.route("/api/alert/send", methods=["POST"])
def send_alert():
    data  = request.get_json(force=True) or {}
    email = data.pop("email", "")
    phone = data.pop("phone", "")

    results = dispatch_alerts(prediction=data, email=email, phone=phone)
    return jsonify({"status": "ok", "results": results})


# ── 2.  ALERT LOG  ────────────────────────────────────────────────────────
@alert_bp.route("/api/alert/log", methods=["GET"])
def alert_log():
    return jsonify(get_alert_log())


# ── 3.  SERVER-SENT EVENTS STREAM  ───────────────────────────────────────
# Frontend connects once; receives real-time JSON alerts as they happen.
@alert_bp.route("/api/alert/stream")
def alert_stream():
    q = queue.Queue(maxsize=20)
    register_sse_subscriber(q)

    def generate():
        # Heartbeat comment to keep connection alive
        yield ": connected\n\n"
        try:
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield msg
                except queue.Empty:
                    yield ": ping\n\n"   # keep-alive
        except GeneratorExit:
            pass
        finally:
            unregister_sse_subscriber(q)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        }
    )


# ── 4.  TEST ENDPOINT  ────────────────────────────────────────────────────
# Visit /api/alert/test?risk=High in browser to fire a test alert.
@alert_bp.route("/api/alert/test")
def test_alert():
    risk = request.args.get("risk", "High")
    fake = {
        "risk_level": risk,
        "area":        "Test Area – Chennai",
        "confidence":  99,
        "latitude":    13.04,
        "longitude":   80.23,
        "rainfall":    18.5,
        "temperature": 38.4,
        "humidity":    65,
    }
    results = dispatch_alerts(prediction=fake,
                              email=request.args.get("email", ""),
                              phone=request.args.get("phone", ""))
    return jsonify({"test": True, "results": results})
