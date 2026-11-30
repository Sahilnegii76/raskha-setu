const $ = id => document.getElementById(id);

function esc(s) {
    return String(s ?? '').replace(/[&<>"]/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'
    }[c]));
}

function show(t) {
    const m = $('msg');
    m.textContent = t;
    m.style.display = 'block';
    setTimeout(() => m.style.display = 'none', 4000);
}

async function api(url, method = 'GET', body) {
    const r = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined
    });
    if (r.status === 401 && !url.includes('/api/login')) {
        location = '/login';
        return null;
    }
    return r.json();
}

async function logout() {
    await api('/api/logout', 'POST');
    location = '/login';
}

async function weather(lat, lng) {
    try {
        const d = await (await fetch(
            `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lng}&current=temperature_2m,precipitation,wind_speed_10m`
        )).json();
        const w = d.current;
        $('wxText').textContent =
            `🌡️ ${w.temperature_2m}°C · 🌧️ ${w.precipitation} mm · 💨 ${w.wind_speed_10m} km/h`;
        $('wx').className = 'panel banner' +
            ((w.precipitation >= 5 || w.wind_speed_10m >= 50) ? ' warn' : '');
    } catch {
        $('wxText').textContent = 'Weather load nahi hua';
    }
}

function renderAlerts(list) {
    $('alerts').innerHTML = list.length ? list.map(a => `
    <div class="al ${esc(a.level)}">
      <b>${a.level === 'Critical' ? '🚨' : a.level === 'Warning' ? '⚠️' : 'ℹ️'} ${esc(a.level)}</b>
      · <small>${esc(a.created)}</small><br>${esc(a.message)}
    </div>`).join('') : '<p>Abhi koi alert nahi hai.</p>';
}