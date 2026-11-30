let picked = null, st = [], ds = [], sh = [];
const COL = { Normal: '#2e7d32', Warning: '#f57c00', Danger: '#d32f2f' };

const map = L.map('map').setView([30.2, 79.3], 7);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap' }).addTo(map);
const layer = L.layerGroup().addTo(map);

map.on('click', e => {
    picked = [e.latlng.lat, e.latlng.lng];
    $('pin').textContent = `📌 ${picked[0].toFixed(4)}, ${picked[1].toFixed(4)}`;
    draw();
});

function draw() {
    layer.clearLayers();
    st.forEach(s => L.circleMarker([s.lat, s.lng], { radius: 10, color: COL[s.status], fillOpacity: .8 })
        .bindPopup(`<b>🌊 ${esc(s.name)}</b><br>${s.level} m (${esc(s.status)})`).addTo(layer));
    ds.filter(d => d.lat && d.status === 'Active').forEach(d => L.circleMarker([d.lat, d.lng], { radius: 12, color: '#b71c1c', fillOpacity: .5 })
        .bindPopup(`<b>⚠️ ${esc(d.title)}</b><br>${esc(d.severity)}`).addTo(layer));
    sh.filter(s => s.lat).forEach(s => L.circleMarker([s.lat, s.lng], { radius: 8, color: '#1976d2', fillOpacity: .8 })
        .bindPopup(`<b>🏕️ ${esc(s.name)}</b><br>${s.occupied}/${s.capacity}`).addTo(layer));
    if (picked) L.circleMarker(picked, { radius: 5, color: '#000' }).addTo(layer);
}

const arrow = { up: '⬆️ badh raha', down: '⬇️ ghat raha', steady: '➡️ sthir' };

async function loadStations() {
    const d = await api('/api/stations'); if (!d) return; st = d;
    $('stations').innerHTML = st.length ? st.map(s => `
    <div class="card" style="border-left-color:${COL[s.status]}">
      <b>${esc(s.name)}</b> · ${esc(s.river)}
      <span class="st ${s.status}">${s.status}</span><br>
      💧 <b>${s.level} m</b> ${arrow[s.trend]}<br>
      <small>Warning ${s.warning} m · Danger ${s.danger} m · ${esc(s.updated)}</small>
      <div class="row">
        <input id="lv-${s.id}" type="number" step="0.1" placeholder="Naya level (m)">
        <button class="blue" onclick="setLevel(${s.id})">Update</button>
      </div>
      <button class="gray" onclick="delStation(${s.id})">🗑️ Delete</button>
    </div>`).join('') : '<p>Abhi koi station nahi hai.</p>';
    draw();
}

async function loadDisasters() {
    const d = await api('/api/disasters'); if (!d) return; ds = d;
    $('disasters').innerHTML = ds.length ? ds.map(x => `
    <div class="card ${x.severity === 'High' || x.severity === 'Critical' ? 'High' : ''}">
      <b>${esc(x.type)}: ${esc(x.title)}</b>
      <span class="st ${x.status}">${x.status}</span><br>
      📍 ${esc(x.location)} · ${esc(x.severity)}<br>
      ${x.description ? '📝 ' + esc(x.description) + '<br>' : ''}
      <small>${esc(x.created)}</small>
      <div class="row">
        <button class="blue" onclick="setDis(${x.id}, '${x.status === 'Active' ? 'Resolved' : 'Active'}')">${x.status === 'Active' ? '✅ Resolve' : '↩️ Reopen'}</button>
        <button class="gray" onclick="delDis(${x.id})">🗑️ Delete</button>
      </div>
    </div>`).join('') : '<p>Abhi koi disaster nahi hai.</p>';
    draw();
}

async function loadShelters() {
    const d = await api('/api/shelters'); if (!d) return; sh = d;
    $('shelters').innerHTML = sh.length ? sh.map(s => `
    <div class="card" style="border-left-color:#1976d2">
      <b>${esc(s.name)}</b> · 📍 ${esc(s.location)}<br>
      👥 ${s.occupied}/${s.capacity} · 📞 ${esc(s.phone)}
      <div class="row">
        <input id="oc-${s.id}" type="number" min="0" placeholder="Kitne log abhi hain">
        <button class="blue" onclick="setOcc(${s.id})">Update</button>
      </div>
      <button class="gray" onclick="delShelter(${s.id})">🗑️ Delete</button>
    </div>`).join('') : '<p>Abhi koi shelter nahi hai.</p>';
    draw();
}

async function addStation() {
    if (!picked) return show('Pehle map pe location chuno.');
    const d = await api('/api/admin/stations', 'POST', {
        name: $('stName').value, river: $('stRiver').value,
        warning: $('stWarn').value, danger: $('stDanger').value, level: $('stLevel').value,
        lat: picked[0], lng: picked[1]
    });
    if (!d) return; if (d.error) return show(d.error);
    show('Station add ho gaya.'); loadStations();
}

async function setLevel(id) {
    const v = $('lv-' + id).value;
    if (v === '') return show('Level likho.');
    const d = await api(`/api/admin/stations/${id}/level`, 'POST', { level: v, sms: $('stSms').checked });
    if (!d) return; if (d.error) return show(d.error);
    show(d.auto_alert ? `Status: ${d.status}. Alert users ko bhej diya (SMS: ${d.sent}).` : `Level update hua (${d.status}).`);
    loadStations();
}

async function delStation(id) {
    if (!confirm('Station delete karna hai?')) return;
    await api('/api/admin/stations/' + id, 'DELETE'); loadStations();
}

async function addDisaster() {
    const d = await api('/api/admin/disasters', 'POST', {
        type: $('dType').value, title: $('dTitle').value, location: $('dLoc').value,
        severity: $('dSev').value, description: $('dDesc').value,
        alert: $('dAlert').checked, sms: $('dSms').checked,
        lat: picked ? picked[0] : null, lng: picked ? picked[1] : null
    });
    if (!d) return; if (d.error) return show(d.error);
    show('Disaster add hua.' + ($('dAlert').checked ? ` SMS bheje: ${d.sent}` : ''));
    $('dTitle').value = ''; $('dDesc').value = '';
    loadDisasters();
}

async function setDis(id, status) { await api('/api/admin/disasters/' + id, 'PATCH', { status }); loadDisasters(); }
async function delDis(id) {
    if (!confirm('Delete karna hai?')) return;
    await api('/api/admin/disasters/' + id, 'DELETE'); loadDisasters();
}

async function addShelter() {
    const d = await api('/api/admin/shelters', 'POST', {
        name: $('shName').value, location: $('shLoc').value,
        capacity: $('shCap').value, phone: $('shPhone').value,
        lat: picked ? picked[0] : null, lng: picked ? picked[1] : null
    });
    if (!d) return; if (d.error) return show(d.error);
    show('Shelter add hua.'); loadShelters();
}

async function setOcc(id) {
    await api('/api/admin/shelters/' + id, 'PATCH', { occupied: $('oc-' + id).value || 0 });
    loadShelters();
}
async function delShelter(id) {
    if (!confirm('Delete karna hai?')) return;
    await api('/api/admin/shelters/' + id, 'DELETE'); loadShelters();
}

loadStations(); loadDisasters(); loadShelters();