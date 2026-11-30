let st = [], ds = [], sh = [];
const COL = { Normal: '#2e7d32', Warning: '#f57c00', Danger: '#d32f2f' };
const arrow = { up: '⬆️ badh raha', down: '⬇️ ghat raha', steady: '➡️ sthir' };

const map = L.map('map').setView([30.2, 79.3], 7);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap' }).addTo(map);
const layer = L.layerGroup().addTo(map);
let fitted = false;

function draw() {
    layer.clearLayers();
    const pts = [];
    st.forEach(s => {
        pts.push([s.lat, s.lng]);
        L.circleMarker([s.lat, s.lng], { radius: 10, color: COL[s.status], fillOpacity: .8 })
            .bindPopup(`<b>🌊 ${esc(s.name)}</b><br>${s.level} m (${esc(s.status)})`).addTo(layer);
    });
    ds.filter(d => d.lat && d.status === 'Active').forEach(d => {
        pts.push([d.lat, d.lng]);
        L.circleMarker([d.lat, d.lng], { radius: 12, color: '#b71c1c', fillOpacity: .5 })
            .bindPopup(`<b>⚠️ ${esc(d.title)}</b><br>${esc(d.severity)}`).addTo(layer);
    });
    sh.filter(s => s.lat).forEach(s => {
        pts.push([s.lat, s.lng]);
        L.circleMarker([s.lat, s.lng], { radius: 8, color: '#1976d2', fillOpacity: .8 })
            .bindPopup(`<b>🏕️ ${esc(s.name)}</b><br>${esc(s.location)}<br>Khaali jagah: ${Math.max(0, s.capacity - s.occupied)}`).addTo(layer);
    });
    if (pts.length && !fitted) { map.fitBounds(pts, { padding: [30, 30], maxZoom: 11 }); fitted = true; }
}

async function load() {
    const [a, d, s, h] = await Promise.all([
        api('/api/alerts'), api('/api/disasters'), api('/api/stations'), api('/api/shelters')
    ]);
    if (!a || !d || !s || !h) return;
    ds = d; st = s; sh = h;
    renderAlerts(a);

    const active = ds.filter(x => x.status === 'Active');
    $('disasters').innerHTML = active.length ? active.map(x => `
    <div class="card ${x.severity === 'High' || x.severity === 'Critical' ? 'High' : ''}">
      <b>${esc(x.type)}: ${esc(x.title)}</b> · ${esc(x.severity)}<br>
      📍 ${esc(x.location)}<br>
      ${x.description ? '📝 ' + esc(x.description) + '<br>' : ''}
      <small>${esc(x.created)}</small>
    </div>`).join('') : '<p>✅ Abhi koi active disaster nahi hai.</p>';

    $('stations').innerHTML = st.length ? st.map(x => {
        const pct = Math.min(100, Math.round(x.level / x.danger * 100));
        return `
    <div class="card" style="border-left-color:${COL[x.status]}">
      <b>${esc(x.name)}</b> · ${esc(x.river)}
      <span class="st ${x.status}">${x.status}</span><br>
      💧 <b>${x.level} m</b> ${arrow[x.trend]}
      <div class="bar"><div style="width:${pct}%;background:${COL[x.status]}"></div></div>
      <small>Warning ${x.warning} m · Danger ${x.danger} m · ${esc(x.updated)}</small>
    </div>`;
    }).join('') : '<p>Abhi koi station nahi hai.</p>';

    $('shelters').innerHTML = sh.length ? sh.map(x => `
    <div class="card" style="border-left-color:#1976d2">
      <b>${esc(x.name)}</b><br>
      📍 ${esc(x.location)}<br>
      👥 Khaali jagah: <b>${Math.max(0, x.capacity - x.occupied)}</b> / ${x.capacity}<br>
      ${x.phone ? '📞 ' + esc(x.phone) : ''}
    </div>`).join('') : '<p>Abhi koi shelter nahi hai.</p>';

    draw();
}

load();
setInterval(load, 10000);
