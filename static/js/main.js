/* ═══════════════════════════════════════════════════════════════════
   FloodSense — Main JavaScript
   Leaflet map · Chart.js charts · Form handling · Regional table
   ═══════════════════════════════════════════════════════════════════ */

// ── Globals ─────────────────────────────────────────────────────────
let map, marker;
const charts = {};          // keeps Chart.js instances so we can destroy on re-draw
const CHENNAI = [13.08, 80.27];

// ── Kick-off ────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initClock();
    initMap();
    document.getElementById('predict-form').addEventListener('submit', handlePredict);
    document.getElementById('btn-regions').addEventListener('click', handleRegions);
});


// ═══════════════════════════════════════════════════════════════════
//  CLOCK
// ═══════════════════════════════════════════════════════════════════
function initClock() {
    const el = document.getElementById('header-time');
    const tick = () => { el.textContent = new Date().toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'medium' }); };
    tick(); setInterval(tick, 1000);
}


// ═══════════════════════════════════════════════════════════════════
//  MAP
// ═══════════════════════════════════════════════════════════════════
function initMap() {
    map = L.map('map', { zoomControl: true }).setView(CHENNAI, 12);

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap © CARTO',
        maxZoom: 18,
    }).addTo(map);

    map.on('click', onMapClick);
}

async function onMapClick(e) {
    const { lat, lng } = e.latlng;

    // Fill form fields
    document.getElementById('latitude').value  = lat.toFixed(5);
    document.getElementById('longitude').value = lng.toFixed(5);

    // Place / move marker
    if (marker) { marker.setLatLng(e.latlng); }
    else { marker = L.marker(e.latlng).addTo(map); }

    // Fetch weather for popup
    marker.bindPopup('<div style="text-align:center">Loading…</div>').openPopup();

    try {
        const res  = await fetch(`/api/weather/${lat}/${lng}`);
        const data = await res.json();

        if (data.success) {
            const riskClass = riskColor(data.flood_risk);
            marker.setPopupContent(`
                <div class="popup-title">${data.region_name || 'Unknown Area'}</div>
                <b>Rainfall:</b> ${data.rainfall_mm} mm/hr<br>
                <b>Temperature:</b> ${data.temperature}°C<br>
                <b>Humidity:</b> ${data.humidity}%<br>
                <b>Wind:</b> ${data.wind_speed} km/h<br>
                <b>Weather:</b> ${data.weather_desc}<br>
                <b>Drainage dist:</b> ${data.drainage_km} km<br>
                <b>Elevation:</b> ${data.elevation} m<br>
                <b>Flood Risk:</b> <span class="popup-risk" style="background:${riskClass.bg};color:${riskClass.fg}">${data.flood_risk}</span>
            `);
        } else {
            marker.setPopupContent(`<div class="popup-title">Weather unavailable</div>${data.error || ''}`);
        }
    } catch {
        marker.setPopupContent('<div class="popup-title">Could not fetch weather</div>');
    }
}


// ═══════════════════════════════════════════════════════════════════
//  PREDICT
// ═══════════════════════════════════════════════════════════════════
async function handlePredict(e) {
    e.preventDefault();

    const lat = document.getElementById('latitude').value;
    const lon = document.getElementById('longitude').value;
    if (!lat || !lon) { alert('Please click on the map or enter latitude & longitude.'); return; }

    showLoader(true);
    hideResults();

    const payload = {
        latitude:            lat,
        longitude:           lon,
        use_manual:          document.querySelector('input[name="data_source"]:checked').value === 'manual',
        rainfall:            document.getElementById('rainfall').value,
        water_level:         document.getElementById('water_level').value,
        drainage_condition:  document.getElementById('drainage_condition').value,
        soil_condition:      document.getElementById('soil_condition').value,
    };

   try {
        const res  = await fetch('/predict', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(payload),
        });
        const data = await res.json();

        if (data.success) { 
            renderResults(data);
            if (data.risk_label === 'High' || data.risk_label === 'Critical') {
                loadEvacuationPlan(data);
                document.getElementById('evacuation-frame').style.display = 'block';
            }
        }
        else { alert('Prediction failed: ' + (data.error || 'unknown error')); }
    } catch (err) {
        alert('Network error – is the server running?');
        console.error(err);
    } finally {
        showLoader(false);
    }
}


// ═══════════════════════════════════════════════════════════════════
//  RENDER RESULTS
// ═══════════════════════════════════════════════════════════════════
function renderResults(d) {
    // ── Risk badge ──
    const badge = document.getElementById('risk-badge');
    badge.textContent = `${d.risk_label} Risk`;
    badge.className   = 'risk-badge risk-' + d.risk_label.toLowerCase();

    // ── Risk details ──
    const weather = d.weather || {};
    document.getElementById('risk-details').innerHTML = `
        <b>Area:</b> <span>${d.region_name}</span><br>
        <b>Confidence:</b> <span>${d.risk_probability}%</span><br>
        ${weather.temperature !== undefined ? `<b>Temperature:</b> <span>${weather.temperature}°C</span><br>` : ''}
        ${weather.humidity    !== undefined ? `<b>Humidity:</b> <span>${weather.humidity}%</span><br>` : ''}
        ${weather.wind_speed  !== undefined ? `<b>Wind Speed:</b> <span>${weather.wind_speed} km/h</span><br>` : ''}
        ${weather.weather_desc ? `<b>Weather:</b> <span>${weather.weather_desc}</span><br>` : ''}
        <b>Drainage Distance:</b> <span>${d.region_info.drainage_km} km</span><br>
        <b>Elevation:</b> <span>${d.region_info.elevation} m</span><br>
        <b>Historical Flood Frequency:</b> <span>${d.region_info.flood_history}%</span><br>
        <small style="color:var(--text-dim)">Predicted at ${d.timestamp}</small>
    `;

    // ── Impact cards ──
    const imp = d.impact;
    const grid = document.getElementById('impact-grid');
    grid.innerHTML = impactCard('🚧', 'Road Blockage',       `${imp.road_blockage_pct}%`, imp.road_blockage_pct)
                   + impactCard('🛣️', 'Roads Blocked',        `${imp.roads_blocked} / ${imp.total_roads}`, (imp.roads_blocked / imp.total_roads) * 100)
                   + impactCard('⏱️', 'Avg Travel Delay',     `${imp.avg_delay_mins} min`, imp.avg_delay_mins)
                   + impactCard('⏳', 'Max Travel Delay',     `${imp.max_delay_mins} min`, imp.max_delay_mins)
                   + impactCard('⛰️', 'Landslide Risk',       `${imp.landslide_risk}%`, imp.landslide_risk)
                   + impactCard('🔨', 'Road Damage',          `${imp.road_damage_pct}%`, imp.road_damage_pct)
                   + impactCard('💧', 'Waterlogging Duration', `${imp.waterlog_hours} hrs`, imp.waterlog_hours * 8)
                   + impactCard('👥', 'People Affected',       imp.affected_population.toLocaleString(), imp.affected_population / 500);

    // Show sections
    document.getElementById('results-section').classList.remove('hidden');
    document.getElementById('charts-section').classList.remove('hidden');

    // ── Charts ──
    drawForecastChart(d.rainfall_history, d.forecast);
    drawRiskFactorsChart(d.risk_factors);
    drawImpactPie(d.impact);
    drawScatterChart(d.risk_proba_all);
    drawRadarChart(d.risk_factors);
    drawHistogramChart(d.rainfall_history);
    
    if (d.model_comparison) {
        drawComparisonChart(d.model_comparison);
    }

    // Smooth scroll to results
    document.getElementById('results-section').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function impactCard(icon, label, value, severity) {
    let cls = 'safe';
    if (severity > 60) cls = 'danger';
    else if (severity > 30) cls = 'warning';
    return `<div class="impact-item">
        <div class="impact-label">${icon} ${label}</div>
        <div class="impact-value ${cls}">${value}</div>
    </div>`;
}


// ═══════════════════════════════════════════════════════════════════
//  CHARTS
// ═══════════════════════════════════════════════════════════════════
const CHART_COLORS = { cyan: '#38bdf8', purple: '#a78bfa', green: '#22c55e', yellow: '#facc15', orange: '#f97316', red: '#ef4444', pink: '#ec4899', teal: '#2dd4bf' };
const GRID_COLOR   = 'rgba(255,255,255,.08)';
const TICK_COLOR   = '#94a3b8';

function baseOptions(titleText) {
    return {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { labels: { color: TICK_COLOR, font: { family: 'Inter' } } },
            title:  { display: false },
        },
        scales: {
            x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
            y: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
        },
    };
}

function getOrCreate(id, type, cfg) {
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(document.getElementById(id), { type, ...cfg });
}

// 1 ─ Line: Forecast
function drawForecastChart(history, forecast) {
    const labels = [];
    for (let i = -history.length + 1; i <= forecast.length; i++) labels.push(i <= 0 ? `${i}h` : `+${i}h`);

    getOrCreate('chart-forecast', 'line', {
        data: {
            labels,
            datasets: [
                { label: 'Past Rainfall (mm)', data: [...history, ...Array(forecast.length).fill(null)],
                  borderColor: CHART_COLORS.cyan, backgroundColor: 'rgba(56,189,248,.1)', fill: true, tension: .35, pointRadius: 0 },
                { label: 'Forecast (mm)', data: [...Array(history.length - 1).fill(null), history[history.length - 1], ...forecast],
                  borderColor: CHART_COLORS.purple, borderDash: [6, 3], backgroundColor: 'rgba(167,139,250,.08)', fill: true, tension: .35, pointRadius: 2 },
            ],
        },
        options: baseOptions(),
    });
}

// 2 ─ Bar: Risk Factors
function drawRiskFactorsChart(factors) {
    const labels = Object.keys(factors);
    const values = Object.values(factors);
    const colors = values.map(v => v > 70 ? CHART_COLORS.red : v > 40 ? CHART_COLORS.orange : CHART_COLORS.green);

    getOrCreate('chart-risk-factors', 'bar', {
        data: { labels, datasets: [{ label: 'Risk Score', data: values, backgroundColor: colors, borderRadius: 6, barThickness: 28 }] },
        options: { ...baseOptions(), indexAxis: 'y' },
    });
}

// 3 ─ Doughnut: Impact
function drawImpactPie(impact) {
    getOrCreate('chart-impact-pie', 'doughnut', {
        data: {
            labels: ['Road Blockage', 'Landslide Risk', 'Road Damage', 'Waterlogging'],
            datasets: [{
                data: [impact.road_blockage_pct, impact.landslide_risk, impact.road_damage_pct, impact.waterlog_hours * 5],
                backgroundColor: [CHART_COLORS.orange, CHART_COLORS.red, CHART_COLORS.yellow, CHART_COLORS.cyan],
                borderWidth: 0, hoverOffset: 12,
            }],
        },
        options: { responsive: true, maintainAspectRatio: false,
            plugins:{ legend:{ position:'right', labels:{ color: TICK_COLOR, font:{ family:'Inter', size:11 } } } },
        },
    });
}

// 4 ─ Bar (horizontal): Risk Probability
function drawScatterChart(proba) {
    getOrCreate('chart-scatter', 'bar', {
        data: {
            labels: ['Low', 'Medium', 'High', 'Critical'],
            datasets: [{
                label: 'Probability %',
                data: proba,
                backgroundColor: [CHART_COLORS.green, CHART_COLORS.yellow, CHART_COLORS.orange, CHART_COLORS.red],
                borderRadius: 8, barThickness: 36,
            }],
        },
        options: baseOptions(),
    });
}

// 5 ─ Radar
function drawRadarChart(factors) {
    const labels = Object.keys(factors);
    const values = Object.values(factors);
    getOrCreate('chart-radar', 'radar', {
        data: {
            labels,
            datasets: [{
                label: 'Risk Profile',
                data: values,
                borderColor: CHART_COLORS.purple,
                backgroundColor: 'rgba(167,139,250,.15)',
                pointBackgroundColor: CHART_COLORS.purple,
                pointRadius: 4,
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { labels: { color: TICK_COLOR } } },
            scales: { r: { angleLines: { color: GRID_COLOR }, grid: { color: GRID_COLOR },
                           pointLabels: { color: TICK_COLOR, font: { size: 10 } },
                           ticks: { display: false }, suggestedMin: 0, suggestedMax: 100 } },
        },
    });
}

// 6 ─ Bar (histogram-style): Rainfall history
function drawHistogramChart(history) {
    const labels = history.map((_, i) => `${i - history.length + 1}h`);
    const colors = history.map(v => v > 40 ? CHART_COLORS.red : v > 20 ? CHART_COLORS.orange : CHART_COLORS.cyan);
    getOrCreate('chart-histogram', 'bar', {
        data: { labels, datasets: [{ label: 'Rainfall mm', data: history, backgroundColor: colors, borderRadius: 3 }] },
        options: baseOptions(),
    });
}

// 7 ─ Bar (grouped): Model Comparison
function drawComparisonChart(comp) {
    getOrCreate('chart-comparison', 'bar', {
        data: {
            labels: comp.labels,
            datasets: [
                {
                    label: 'LightGBM (Classification)',
                    data: comp['LightGBM'],
                    backgroundColor: CHART_COLORS.purple,
                    borderRadius: 4
                },
                {
                    label: 'LSTM (Forecasting)',
                    data: comp['LSTM (Fallback)'],
                    backgroundColor: CHART_COLORS.cyan,
                    borderRadius: 4
                }
            ]
        },
        options: {
            ...baseOptions(),
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'top', labels: { color: TICK_COLOR } }
            }
        }
    });
}


// ═══════════════════════════════════════════════════════════════════
//  REGIONAL RAINFALL TABLE
// ═══════════════════════════════════════════════════════════════════
async function handleRegions() {
    const section = document.getElementById('regions-section');
    section.classList.remove('hidden');
    section.scrollIntoView({ behavior: 'smooth' });

    const tbody = document.querySelector('#regions-table tbody');
    tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;padding:2rem">Loading rainfall for all areas… this may take a moment</td></tr>';

    try {
        const res  = await fetch('/api/regions');
        const data = await res.json();

        if (!data.regions || data.regions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" style="text-align:center">No data available</td></tr>';
            return;
        }

        tbody.innerHTML = data.regions.map(r => {
            const bc = badgeClass(r.flood_risk);
            return `<tr>
                <td>${r.name}</td>
                <td>${r.rainfall_mm}</td>
                <td>${r.temperature}</td>
                <td>${r.humidity}</td>
                <td>${r.weather_desc}</td>
                <td>${r.drainage_km} km</td>
                <td>${r.elevation} m</td>
                <td><span class="badge ${bc}">${r.flood_risk}</span></td>
            </tr>`;
        }).join('');

        // Also add markers on map for each region
        data.regions.forEach(r => {
            const rc = riskColor(r.flood_risk);
            L.circleMarker([r.lat, r.lon], { radius: 8, color: rc.fg, fillColor: rc.fg, fillOpacity: .5, weight: 2 })
             .addTo(map)
             .bindPopup(`<div class="popup-title">${r.name}</div>
                <b>Rainfall:</b> ${r.rainfall_mm} mm<br>
                <b>Flood Risk:</b> <span class="popup-risk" style="background:${rc.bg};color:${rc.fg}">${r.flood_risk}</span>`);
        });

    } catch {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--red)">Failed to load – is the server running?</td></tr>';
    }
}


// ═══════════════════════════════════════════════════════════════════
//  UTILITIES
// ═══════════════════════════════════════════════════════════════════
function showLoader(show) { document.getElementById('loader').classList.toggle('hidden', !show); }
function hideResults()    {
    document.getElementById('results-section').classList.add('hidden');
    document.getElementById('charts-section').classList.add('hidden');
}

function riskColor(label) {
    const m = {
        Low:      { bg: 'rgba(34,197,94,.18)',  fg: '#22c55e' },
        Medium:   { bg: 'rgba(250,204,21,.18)', fg: '#facc15' },
        High:     { bg: 'rgba(249,115,22,.18)', fg: '#f97316' },
        Critical: { bg: 'rgba(239,68,68,.18)',  fg: '#ef4444' },
    };
    return m[label] || m.Low;
}

function badgeClass(label) {
    return 'badge-' + (label || 'unknown').toLowerCase();
}
