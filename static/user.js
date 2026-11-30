let picked = null, mine = [];

const map = L.map('map').setView([28.61, 77.21], 11);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap'
}).addTo(map);
const layer = L.layerGroup().addTo(map);

function draw() {
    layer.clearLayers();
    mine.filter(r => r.lat).forEach(r =>
        L.circleMarker([r.lat, r.lng], {
            radius: 9,
            color: r.priority === 'High' ? '#d32f2f' : '#f57c00',
            fillOpacity: .8
        }).bindPopup(`<b>${esc(r.type)}</b><br>${esc(r.status)}`).addTo(layer)
    );
    if (picked) L.circleMarker(picked, { radius: 7, color: '#1976d2' }).addTo(layer);
}

function setPick(lat, lng) {
    picked = [lat, lng];
    $('pin').textContent = `📌 ${lat.toFixed(4)}, ${lng.toFixed(4)}`;
    weather(lat, lng);
    draw();
}

map.on('click', e => setPick(e.latlng.lat, e.latlng.lng));

function gps() {
    navigator.geolocation.getCurrentPosition(
        p => {
            setPick(p.coords.latitude, p.coords.longitude);
            map.setView(picked, 13);
        },
        () => show('GPS permission nahi mili.')
    );
}

async function loadMine() {
    const d = await api('/api/my-requests');
    if (!d) return;
    mine = d;
    $('list').innerHTML = mine.length ? mine.map(r => `
    <div class="card ${r.priority}">
      <b>${esc(r.type)}</b> · ${esc(r.priority)}
      <span class="st ${esc(r.status)}">${esc(r.status)}</span><br>
      📍 ${esc(r.location)} · 👥 ${r.people}<br>
      <small>${esc(r.created)}</small>
    </div>`).join('') : '<p>Abhi koi request nahi hai.</p>';
    draw();
}

async function loadAlerts() {
    const d = await api('/api/alerts');
    if (d) renderAlerts(d);
}

async function submitSOS() {
    if (!$('loc').value.trim()) return show('Location bharo.');
    const d = await api('/api/requests', 'POST', {
        type: $('type').value,
        location: $('loc').value,
        people: Number($('people').value || 1),
        description: $('desc').value,
        lat: picked ? picked[0] : null,
        lng: picked ? picked[1] : null
    });
    if (!d) return;
    if (d.error) return show(d.error);
    show('SOS request admin ko bhej di gayi.');
    $('desc').value = '';
    loadMine();
}

(async () => {
    const me = await api('/api/me');
    if (me) $('who').textContent = '👤 ' + me.name;
})();

weather(28.61, 77.21);
loadMine();
loadAlerts();
setInterval(loadMine, 8000);
setInterval(loadAlerts, 8000);