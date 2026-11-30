let reqs = [];

const map = L.map('map').setView([28.61, 77.21], 6);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap'
}).addTo(map);
const layer = L.layerGroup().addTo(map);

function draw() {
    layer.clearLayers();
    reqs.filter(r => r.lat).forEach(r =>
        L.circleMarker([r.lat, r.lng], {
            radius: 9,
            color: r.priority === 'High' ? '#d32f2f' : '#f57c00',
            fillOpacity: .8
        }).bindPopup(
            `<b>${esc(r.type)}</b><br>${esc(r.name)}<br>${esc(r.phone)}<br>${esc(r.status)}`
        ).addTo(layer)
    );
}

async function loadReqs() {
    const d = await api('/api/admin/requests');
    if (!d) return;
    reqs = d;
    $('sTotal').textContent = reqs.length;
    $('sPend').textContent = reqs.filter(r => r.status === 'Pending').length;
    $('sPpl').textContent = reqs.reduce((t, r) => t + r.people, 0);

    $('list').innerHTML = reqs.length ? reqs.map(r => `
    <div class="card ${r.priority}">
      <b>${esc(r.type)}</b> · ${esc(r.priority)}<br>
      👤 ${esc(r.name)} · 📞 ${esc(r.phone)}<br>
      📍 ${esc(r.location)} · 👥 ${r.people}<br>
      ${r.description ? '📝 ' + esc(r.description) + '<br>' : ''}
      <small>${esc(r.created)}</small>
      <select onchange="setStatus(${r.id}, this.value)">
        ${['Pending', 'Assigned', 'In Progress', 'Rescued']
            .map(s => `<option ${s === r.status ? 'selected' : ''}>${s}</option>`).join('')}
      </select>
      <div class="row">
        <button class="blue" onclick="smsReporter(${r.id})">📲 SMS</button>
        <button class="gray" onclick="del(${r.id})">🗑️ Delete</button>
      </div>
    </div>`).join('') : '<p>Abhi koi SOS nahi hai.</p>';
    draw();
}

async function loadUsers() {
    const d = await api('/api/admin/users');
    if (!d) return;
    $('sUsers').textContent = d.length;
    $('users').innerHTML = d.length ? d.map(u => `
    <div class="card">
      <b>${esc(u.name)}</b> · 📞 ${esc(u.phone)}<br>
      <small>Requests: ${u.total} · Joined: ${esc(u.created)}</small>
    </div>`).join('') : '<p>Abhi koi user registered nahi hai.</p>';
}

async function loadAlerts() {
    const d = await api('/api/alerts');
    if (d) renderAlerts(d);
}

async function setStatus(id, status) {
    await api('/api/admin/requests/' + id, 'PATCH', { status });
    loadReqs();
}

async function del(id) {
    if (!confirm('Ye request delete karni hai?')) return;
    await api('/api/admin/requests/' + id, 'DELETE');
    loadReqs();
}

async function smsReporter(id) {
    const message = prompt('Is request wale user ko kya SMS bhejna hai?');
    if (!message) return;
    const d = await api('/api/admin/sms-request/' + id, 'POST', { message });
    if (d) show(d.ok ? 'SMS bhej diya.' : 'SMS fail: ' + d.error);
}

async function sendAlert() {
    const message = $('almsg').value.trim();
    if (!message) return show('Alert message likho.');
    show('Bhej raha hai...');
    const d = await api('/api/admin/alert', 'POST', {
        message,
        level: $('level').value,
        sms: $('alsms').checked
    });
    if (!d) return;
    if (d.error) return show(d.error);
    show(`Alert save ho gaya. SMS bheje: ${d.sent}`);
    $('almsg').value = '';
    loadAlerts();
}

weather(28.61, 77.21);
loadReqs();
loadUsers();
loadAlerts();
setInterval(loadReqs, 8000);
setInterval(loadUsers, 15000);
setInterval(loadAlerts, 15000);