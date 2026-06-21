"""
FloodSense - Evacuation Routes
Provides safe evacuation routes and shelter locations for Chennai
"""
from flask import Blueprint, jsonify, render_template_string, request

evacuation_bp = Blueprint('evacuation', __name__)

# ── Safe Zones & Shelters ──────────────────────────────────────────────────────
SAFE_ZONES = [
    {"name": "IIT Madras Campus",        "lat": 12.9916, "lon": 80.2336, "type": "shelter",   "capacity": 5000},
    {"name": "Anna University",          "lat": 13.0100, "lon": 80.2350, "type": "shelter",   "capacity": 3000},
    {"name": "Rajiv Gandhi Govt Hospital","lat": 13.0827, "lon": 80.2707, "type": "hospital",  "capacity": 1000},
    {"name": "Stanley Medical College",  "lat": 13.1082, "lon": 80.2876, "type": "hospital",  "capacity": 800},
    {"name": "Guindy High Ground",       "lat": 13.0067, "lon": 80.2206, "type": "highground", "capacity": 2000},
    {"name": "Adyar High Ground",        "lat": 13.0067, "lon": 80.2572, "type": "highground", "capacity": 1500},
    {"name": "Chennai Central Station",  "lat": 13.0827, "lon": 80.2750, "type": "shelter",   "capacity": 4000},
    {"name": "Nehru Indoor Stadium",     "lat": 13.0732, "lon": 80.2609, "type": "shelter",   "capacity": 6000},
    {"name": "Government Multi Super Speciality Hospital", "lat": 13.0500, "lon": 80.2100, "type": "hospital", "capacity": 1200},
    {"name": "Anna Nagar Tower Park",    "lat": 13.0891, "lon": 80.2095, "type": "highground", "capacity": 3000},
    {"name": "Valluvar Kottam",          "lat": 13.0569, "lon": 80.2425, "type": "shelter",   "capacity": 2500},
    {"name": "Jawaharlal Nehru Stadium", "lat": 13.0024, "lon": 80.2036, "type": "shelter",   "capacity": 5000},
]

# ── Evacuation Page ────────────────────────────────────────────────────────────

EVACUATION_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>FloodSense — Evacuation Routes</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: Arial, sans-serif; background: #0f172a; color: #e2e8f0; }

    .header { background: #1e293b; padding: 16px 24px; border-bottom: 2px solid #f97316; display: flex; align-items: center; gap: 12px; }
    .header h1 { color: #f97316; font-size: 20px; }
    .header p  { color: #94a3b8; font-size: 13px; }

    .risk-banner { padding: 12px 24px; text-align: center; font-weight: bold; font-size: 15px; display: none; }
    .risk-banner.High     { background: #7c2d12; color: #fed7aa; display: block; }
    .risk-banner.Critical { background: #7f1d1d; color: #fecaca; display: block; }

    #map { width: 100%; height: 500px; }

    .legend { background: #1e293b; padding: 16px 24px; display: flex; gap: 24px; flex-wrap: wrap; }
    .legend-item { display: flex; align-items: center; gap: 8px; font-size: 13px; }
    .dot { width: 14px; height: 14px; border-radius: 50%; flex-shrink: 0; }
    .dot-shelter    { background: #3b82f6; }
    .dot-hospital   { background: #ef4444; }
    .dot-highground { background: #22c55e; }
    .dot-flood      { background: #f97316; }

    .zones-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; padding: 20px 24px; }
    .zone-card { background: #1e293b; border-radius: 10px; padding: 14px; border-left: 4px solid #3b82f6; }
    .zone-card.hospital   { border-color: #ef4444; }
    .zone-card.highground { border-color: #22c55e; }
    .zone-name { font-weight: 600; font-size: 14px; margin-bottom: 4px; }
    .zone-meta { font-size: 12px; color: #94a3b8; }
    .zone-cap  { font-size: 12px; color: #22c55e; margin-top: 4px; }

    .emergency { background: #1e293b; padding: 16px 24px; border-top: 1px solid #334155; }
    .emergency h3 { color: #f97316; margin-bottom: 10px; }
    .emergency-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
    .emergency-card { background: #0f172a; padding: 12px; border-radius: 8px; text-align: center; }
    .emergency-card .num { font-size: 22px; font-weight: bold; color: #f97316; }
    .emergency-card .lbl { font-size: 12px; color: #94a3b8; }
  </style>
</head>
<body>

<div class="header">
  <span style="font-size:28px;">🚗</span>
  <div>
    <h1>Evacuation Route Map</h1>
    <p>Safe zones, shelters, hospitals and high-ground points — Chennai</p>
  </div>
</div>

<div class="risk-banner {{ risk_class }}" id="risk-banner">
  {{ risk_message }}
</div>

<div id="map"></div>

<div class="legend">
  <div class="legend-item"><div class="dot dot-shelter"></div> Shelter</div>
  <div class="legend-item"><div class="dot dot-hospital"></div> Hospital</div>
  <div class="legend-item"><div class="dot dot-highground"></div> High Ground</div>
  <div class="legend-item"><div class="dot dot-flood"></div> Flood-Prone Zone</div>
</div>

<div class="zones-grid">
  {% for z in safe_zones %}
  <div class="zone-card {{ z.type }}">
    <div class="zone-name">
      {% if z.type == 'shelter' %}🏠
      {% elif z.type == 'hospital' %}🏥
      {% else %}⛰️{% endif %}
      {{ z.name }}
    </div>
    <div class="zone-meta">{{ z.type | capitalize }} · {{ z.lat }}, {{ z.lon }}</div>
    <div class="zone-cap">✅ Capacity: {{ z.capacity }} people</div>
  </div>
  {% endfor %}
</div>

<div class="emergency">
  <h3>🆘 Emergency Contacts</h3>
  <div class="emergency-grid">
    <div class="emergency-card"><div class="num">112</div><div class="lbl">Emergency Services</div></div>
    <div class="emergency-card"><div class="num">1913</div><div class="lbl">Flood Control Room</div></div>
    <div class="emergency-card"><div class="num">044-1077</div><div class="lbl">Chennai Corporation</div></div>
    <div class="emergency-card"><div class="num">1800-425-1987</div><div class="lbl">NDRF Helpline</div></div>
  </div>
</div>

<script>
const map = L.map('map').setView([13.0827, 80.2707], 12);

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '© OpenStreetMap contributors'
}).addTo(map);

const zones = {{ safe_zones_json | safe }};

const colors = { shelter: '#3b82f6', hospital: '#ef4444', highground: '#22c55e' };

zones.forEach(z => {
  const color = colors[z.type] || '#3b82f6';
  const icon = z.type === 'hospital' ? '🏥' : z.type === 'highground' ? '⛰️' : '🏠';

  L.circleMarker([z.lat, z.lon], {
    radius: 12,
    fillColor: color,
    color: '#fff',
    weight: 2,
    opacity: 1,
    fillOpacity: 0.85
  }).bindPopup(`
    <b>${icon} ${z.name}</b><br>
    Type: ${z.type}<br>
    Capacity: ${z.capacity} people
  `).addTo(map);
});

// Flood-prone zones (orange circles)
const floodZones = [
  { lat: 12.9815, lon: 80.2180, name: "Velachery (High Risk)" },
  { lat: 12.9653, lon: 80.2461, name: "Perungudi (High Risk)" },
  { lat: 13.1242, lon: 80.2885, name: "Tondiarpet (High Risk)" },
  { lat: 13.0215, lon: 80.2233, name: "Saidapet (High Risk)" },
];

floodZones.forEach(z => {
  L.circle([z.lat, z.lon], {
    radius: 800,
    color: '#f97316',
    fillColor: '#f97316',
    fillOpacity: 0.15,
    weight: 2,
    dashArray: '6'
  }).bindPopup(`⚠️ <b>${z.name}</b>`).addTo(map);
});
</script>

</body>
</html>
"""

@evacuation_bp.route('/evacuation')
def evacuation():
    import json
    risk  = request.args.get('risk', '')
    area  = request.args.get('area', 'Chennai')

    risk_class   = risk if risk in ['High', 'Critical'] else ''
    risk_message = ''
    if risk == 'Critical':
        risk_message = f'🚨 CRITICAL FLOOD RISK in {area} — EVACUATE IMMEDIATELY! Go to nearest shelter.'
    elif risk == 'High':
        risk_message = f'⚠️ HIGH FLOOD RISK in {area} — Move to high ground or shelter now!'

    return render_template_string(
        EVACUATION_HTML,
        safe_zones     = SAFE_ZONES,
        safe_zones_json= json.dumps(SAFE_ZONES),
        risk_class     = risk_class,
        risk_message   = risk_message,
    )


@evacuation_bp.route('/api/evacuation/zones')
def api_zones():
    return jsonify({'zones': SAFE_ZONES})