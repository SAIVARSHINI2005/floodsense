"""
FloodSense - Admin Routes
Manage registered users per area (add/delete/view)
"""
from flask import Blueprint, request, jsonify, render_template_string
from mass_alert import add_user, get_all_users, delete_user, init_db, DB_PATH
import sqlite3

admin_bp = Blueprint('admin', __name__)

# ── Admin Panel HTML ───────────────────────────────────────────────────────────

ADMIN_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>FloodSense Admin — User Management</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: Arial, sans-serif; background: #0f172a; color: #e2e8f0; padding: 30px; }
    h1 { color: #f97316; margin-bottom: 5px; }
    h2 { color: #94a3b8; font-size: 14px; margin-bottom: 30px; font-weight: normal; }
    .card { background: #1e293b; border-radius: 12px; padding: 24px; margin-bottom: 24px; }
    .card h3 { color: #f97316; margin-bottom: 16px; }
    label { display: block; color: #94a3b8; font-size: 13px; margin-bottom: 4px; margin-top: 12px; }
    input, select { width: 100%; padding: 10px; border-radius: 8px; border: 1px solid #334155;
                    background: #0f172a; color: #e2e8f0; font-size: 14px; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    button { margin-top: 16px; padding: 10px 24px; background: #f97316; color: white;
             border: none; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: bold; }
    button:hover { background: #ea6a00; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; }
    th { text-align: left; padding: 10px; background: #0f172a; color: #94a3b8; font-size: 13px; }
    td { padding: 10px; border-bottom: 1px solid #334155; font-size: 13px; }
    .del-btn { background: #ef4444; padding: 4px 12px; margin-top: 0; font-size: 12px; }
    .del-btn:hover { background: #dc2626; }
    .area-filter { display: flex; gap: 10px; align-items: flex-end; margin-bottom: 16px; }
    .area-filter select { width: auto; min-width: 200px; }
    .area-filter button { margin-top: 0; }
    #msg { padding: 10px; border-radius: 8px; margin-bottom: 16px; display: none; }
    .success { background: #14532d; color: #86efac; }
    .error   { background: #7f1d1d; color: #fca5a5; }
  </style>
</head>
<body>
  <h1>🌊 FloodSense Admin Panel</h1>
  <h2>Manage residents who receive flood alerts by area</h2>

  <div id="msg"></div>

  <!-- Add User -->
  <div class="card">
    <h3>➕ Add Resident</h3>
    <div class="row">
      <div>
        <label>Full Name *</label>
        <input id="name" placeholder="e.g. Ramesh Kumar">
      </div>
      <div>
        <label>Area *</label>
        <select id="area">
          <option value="">-- Select Area --</option>
          <option>Velachery</option><option>T. Nagar</option><option>Adyar</option>
          <option>Tambaram</option><option>Anna Nagar</option><option>Mylapore</option>
          <option>Guindy</option><option>Perungudi</option><option>Sholinganallur</option>
          <option>Porur</option><option>Chromepet</option><option>Kodambakkam</option>
          <option>Nungambakkam</option><option>Thiruvanmiyur</option><option>Saidapet</option>
          <option>Madhavaram</option><option>Tondiarpet</option><option>Royapuram</option>
          <option>Egmore</option><option>Alandur</option>
        </select>
      </div>
    </div>
    <div class="row">
      <div>
        <label>Email Address</label>
        <input id="email" type="email" placeholder="ramesh@gmail.com">
      </div>
      <div>
        <label>Phone (SMS) — include country code</label>
        <input id="phone" placeholder="+919876543210">
      </div>
    </div>
    <button onclick="addUser()">Add Resident</button>
  </div>

  <!-- View Users -->
  <div class="card">
    <h3>👥 Registered Residents</h3>
    <div class="area-filter">
      <div>
        <label>Filter by Area</label>
        <select id="filter-area" onchange="loadUsers()">
          <option value="">-- Select Area --</option>
          <option>Velachery</option><option>T. Nagar</option><option>Adyar</option>
          <option>Tambaram</option><option>Anna Nagar</option><option>Mylapore</option>
          <option>Guindy</option><option>Perungudi</option><option>Sholinganallur</option>
          <option>Porur</option><option>Chromepet</option><option>Kodambakkam</option>
          <option>Nungambakkam</option><option>Thiruvanmiyur</option><option>Saidapet</option>
          <option>Madhavaram</option><option>Tondiarpet</option><option>Royapuram</option>
          <option>Egmore</option><option>Alandur</option>
        </select>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>#</th><th>Name</th><th>Email</th><th>Phone</th><th>Area</th><th>Action</th>
        </tr>
      </thead>
      <tbody id="users-table">
        <tr><td colspan="6" style="color:#64748b;text-align:center;">Select an area to view residents</td></tr>
      </tbody>
    </table>
  </div>

  <script>
    function showMsg(text, type) {
      const el = document.getElementById('msg');
      el.textContent = text;
      el.className = type;
      el.style.display = 'block';
      setTimeout(() => el.style.display = 'none', 3000);
    }

    async function addUser() {
      const name  = document.getElementById('name').value.trim();
      const area  = document.getElementById('area').value;
      const email = document.getElementById('email').value.trim();
      const phone = document.getElementById('phone').value.trim();

      if (!name || !area) return showMsg('Name and Area are required!', 'error');
      if (!email && !phone) return showMsg('Please enter at least email or phone!', 'error');

      const res = await fetch('/admin/add_user', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, area, email, phone })
      });
      const data = await res.json();
      if (data.success) {
        showMsg(`✅ ${name} added to ${area}!`, 'success');
        document.getElementById('name').value = '';
        document.getElementById('email').value = '';
        document.getElementById('phone').value = '';
        loadUsers();
      } else {
        showMsg('❌ Error: ' + data.error, 'error');
      }
    }

    async function loadUsers() {
      const area = document.getElementById('filter-area').value;
      if (!area) return;
      const res = await fetch(`/admin/users?area=${encodeURIComponent(area)}`);
      const data = await res.json();
      const tbody = document.getElementById('users-table');
      if (!data.users.length) {
        tbody.innerHTML = '<tr><td colspan="6" style="color:#64748b;text-align:center;">No residents registered in this area</td></tr>';
        return;
      }
      tbody.innerHTML = data.users.map((u, i) => `
        <tr>
          <td>${i+1}</td>
          <td>${u.name}</td>
          <td>${u.email || '—'}</td>
          <td>${u.phone || '—'}</td>
          <td>${u.area}</td>
          <td><button class="del-btn" onclick="deleteUser(${u.id})">Remove</button></td>
        </tr>
      `).join('');
    }

    async function deleteUser(id) {
      if (!confirm('Remove this resident?')) return;
      const res = await fetch(`/admin/delete_user/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        showMsg('✅ Resident removed', 'success');
        loadUsers();
      }
    }
  </script>
</body>
</html>
"""

# ── API Routes ─────────────────────────────────────────────────────────────────

@admin_bp.route('/admin')
def admin_panel():
    return render_template_string(ADMIN_HTML)


@admin_bp.route('/admin/add_user', methods=['POST'])
def api_add_user():
    try:
        d = request.json
        name  = d.get('name', '').strip()
        area  = d.get('area', '').strip()
        email = d.get('email', '').strip() or None
        phone = d.get('phone', '').strip() or None
        if not name or not area:
            return jsonify({'success': False, 'error': 'Name and area required'})
        add_user(name, area, email, phone)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@admin_bp.route('/admin/users')
def api_get_users():
    area = request.args.get('area', '')
    users = get_all_users(area)
    return jsonify({'users': [
        {'id': u[0], 'name': u[1], 'email': u[2], 'phone': u[3], 'area': u[4]}
        for u in users
    ]})


@admin_bp.route('/admin/delete_user/<int:user_id>', methods=['DELETE'])
def api_delete_user(user_id):
    try:
        delete_user(user_id)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
