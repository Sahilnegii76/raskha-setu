const ICON = { water_level: '🌊', rain: '🌧️', temperature: '🌡️', humidity: '💧' };
const COL = { Normal: '#2e7d32', Warning: '#f57c00', Danger: '#d32f2f' };
let isAdmin = false;

function spark(h, color) {
    if (h.length < 2) return '';
    const w = 200, ht = 40;
    const mn = Math.min(...h), mx = Math.max(...h), r = (mx - mn) || 1;
    const pts = h.map((v, i) =>
        `${(i / (h.length - 1) * w).toFixed(1)},${(ht - 4 - ((v - mn) / r) * (ht - 8)).toFixed(1)}`).join(' ');
    return `<svg viewBox="0 0 ${w} ${ht}" style="width:100%;height:40px"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2"/></svg>`;
}

function back() { location = isAdmin ? '/admin' : '/user'; }

async function load() {
    const d = await api('/api/sensors');
    if (!d) return;
    $('list').innerHTML = d.length ? d.map(s => `
    <div class="card" style="border-left-color:${COL[s.status] || '#999'}">
      <b>${ICON[s.type] || '📡'} ${esc(s.name)}</b>
      <span class="st ${esc(s.status)}">${esc(s.status)}</span>
      <span class="st ${s.online ? 'Normal' : 'Pending'}">${s.online ? '● Online' : '○ Offline'}</span><br>
      <span style="font-size:26px;font-weight:bold">${s.value === null ? '--' : s.value} ${esc(s.unit)}</span><br>
      ${spark(s.history, COL[s.status] || '#1976d2')}
      <small>Warning ${s.warn ?? '-'} · Danger ${s.danger ?? '-'} · ${esc(s.updated)}</small>
      ${isAdmin ? `<br><small>🔑 Key: <b>${esc(s.api_key)}</b></small>
        <button class="gray" onclick="del(${s.id})">🗑️ Delete</button>` : ''}
    </div>`).join('') : '<p>Abhi koi sensor nahi hai.</p>';
}

async function addSensor() {
    const d = await api('/api/admin/sensors', 'POST', {
        name: $('sName').value, type: $('sType').value, station_id: $('sStation').value,
        warn: $('sWarn').value, danger: $('sDanger').value, sms: $('sSms').checked
    });
    if (!d) return;
    if (d.error) return show(d.error);
    $('sName').value = '';
    show('Sensor ban gaya. Key neeche card me hai.');
    load();
}

async function del(id) {
    if (!confirm('Sensor delete karna hai?')) return;
    await api('/api/admin/sensors/' + id, 'DELETE');
    load();
}

(async () => {
    const me = await api('/api/me');
    if (!me) return;
    isAdmin = me.role === 'admin';
    $('who').textContent = isAdmin ? 'Admin Panel' : 'Live Updates';
    if (isAdmin) {
        $('adminBox').style.display = 'block';
        const st = await api('/api/stations');
        if (st) st.forEach(s => $('sStation').insertAdjacentHTML('beforeend',
            `<option value="${s.id}">${esc(s.name)} (${esc(s.river)})</option>`));
    }
    load();
    setInterval(load, 5000);
})();