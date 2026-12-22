// Frontend React 18 (UMD + htm, sin build) servido por FastAPI. Aspecto y rutas de maqueta/index.html.
// Estado global mutable `S` (como la maqueta) + `up()` para repintar. Todos los datos salen de /api/v1.
const { useState, useEffect, useRef } = React;
const html = htm.bind(React.createElement);
const Frag = React.Fragment;
const L = window.L;
let lang = 'ca';
const t = k => (L[lang][k] ?? L.ca[k] ?? k);
const range = n => Array.from({ length: n }, (_, k) => k + 1);
const API = '/api/v1';
const MAX_MB = 50; // igual que MAX_UPLOAD_MB del backend

// ---------- validadores (DNI/NIE e IBAN ES) ----------
const DNI_L = 'TRWAGMYFPDXBNJZSQVHLCKE';
// Devuelve la versión corregida si la letra no cuadra, o null si es válido.
function dniFix(s) {
    const num = s.slice(0, -1).replace(/^[XYZ]/, c => 'XYZ'.indexOf(c));
    const want = DNI_L[Number(num) % 23];
    return want === s.slice(-1) ? null : s.slice(0, -1) + want;
}
const mod97 = digits => { let r = 0; for (const ch of digits) r = (r * 10 + Number(ch)) % 97; return r; };
function ibanFix(raw) {
    const s = raw.replace(/\s/g, ''), bban = s.slice(4);
    if (mod97(bban + '1428' + s.slice(2, 4)) === 1) return null; // ES = 14 28
    const ck = String(98 - mod97(bban + '142800')).padStart(2, '0');
    return ('ES' + ck + bban).replace(/(.{4})/g, '$1 ').trim();
}
const RE_ID = /\b(?:\d{8}|[XYZ]\d{7})[A-Z]\b|\bES\d{2}(?: ?\d{4}){5}\b/g;

// ---------- estado ----------
const S = {
    user: null, booting: true, apiErr: '', docs: [], curDoc: null, cur: 1, mode: 'double', rej: [], q: '', f: { estado: '', per: '', modo: '' }, sel: new Set(),
    hl: null, pop: null, modal: null, toast: '',
    jg: null, jgId: '', an: null, anMode: 'esborrar', anonPage: 1, original: false, anHl: null, anSel: null, anCat: '', anOpen: { mode: true },
    anNota: null, zoom: 1, zoomTxt: 1, revSplit: 0.55, thumbs: true,
    exp: null, audit: [], auditUser: '', auditUsers: [], auditTotal: 0, auditPage: 0, auditDesde: '', auditHasta: '', auditTipo: '', summary: null, arxiu: [],
};
let rerender = () => {};
const up = () => rerender();
const go = h => { location.hash = h; };
let toastTimer = null;
function toast(m) { S.toast = m; up(); clearTimeout(toastTimer); toastTimer = setTimeout(() => { S.toast = ''; up(); }, 2600); }
const remember = id => { try { sessionStorage.setItem('icat_doc', id); } catch (e) { /* sin storage */ } };

// ---------- API ----------
// Cookie HttpOnly `icat_token` (misma origen): no hace falta guardar el token en JS.
// `timeout` (ms) solo para peticiones que deben contestar ya: si el puerto reenviado está muerto,
// sin esto el navegador se queda «pensando» hasta que el sistema corta la conexión.
async function api(path, opts = {}) {
    const { timeout = 0, signal, ...resto } = opts;
    const senal = timeout ? (signal ? AbortSignal.any([signal, AbortSignal.timeout(timeout)]) : AbortSignal.timeout(timeout)) : signal;
    let r;
    try {
        r = await fetch(API + path, { credentials: 'same-origin', ...resto, ...(senal ? { signal: senal } : {}) });
    } catch (e) {
        if (e.name === 'TimeoutError') {
            const x = new Error(t('api_timeout')); x.code = 'API_TIMEOUT'; throw x;
        }
        throw e;
    }
    if (r.status === 401 && !path.startsWith('/user/login')) { S.user = null; go('#login'); up(); throw new Error(t('sessio_cad')); }
    if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        const e = new Error((j.error && j.error.message) || (typeof j.detail === 'string' ? j.detail : 'HTTP ' + r.status));
        e.code = j.error && j.error.code; e.status = r.status;
        throw e;
    }
    return r;
}
const getJ = async (p, opts) => (await api(p, opts)).json();
const sendJ = async (p, method, body, headers = {}) => {
    const r = await api(p, { method, headers: { 'Content-Type': 'application/json', ...headers }, body: body === undefined ? undefined : JSON.stringify(body) });
    return r.status === 204 ? null : r.json();
};
const fail = e => toast('Error: ' + e.message);
function download(blob, name) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const hhmm = iso => (iso ? new Date(iso).toLocaleString(lang === 'ca' ? 'ca-ES' : 'es-ES', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '');

// ---------- modelo de página ----------
const newPage = n => ({ n, status: 'q', fixes: {}, ver: 0 });
// `ev` es un evento `page` del stream o una fila de GET /pages: mismos campos.
function setPageData(p, ev) {
    const txt = ev.texto || '';
    let diff = ev.diferencias || null;
    // Si el texto se editó después del OCR, las diferencias guardadas ya no casan: se descartan.
    if (diff && diff.map(s => s.t).join('') !== txt) diff = null;
    if (diff) {
        const boxes = (ev.avisos || []).filter(a => a.tipo === 'doble_lectura');
        let k = 0;
        diff = diff.map(s => (s.diff ? { ...s, bbox: (boxes[k++] || {}).bbox || null } : s));
    }
    Object.assign(p, {
        status: 'done', text: txt, diff, time: ev.tiempo, contrast: ev.contraste_bruto ?? ev.contraste,
        quality: ev.estado === 'ilegible' ? 'bad' : 'ok', fixes: {}, edit: undefined,
        validated: !!ev.validada, esc: false, tablas: ev.tablas || [], tcad: ev.tablas_caducadas || 0, imgs: ev.imagenes || [], ancho: ev.ancho, alto: ev.alto, _segs: null, _loc: null, img: Date.now(), html: ev.html || null, fmt: !!ev.html,
        _undo: [], _redo: [],
    });
    p.ver++;
}
function splitInvalid(text, bbox, out) {
    let last = 0, m;
    RE_ID.lastIndex = 0;
    while ((m = RE_ID.exec(text))) {
        const iban = m[0].startsWith('ES'), alt = iban ? ibanFix(m[0]) : dniFix(m[0]);
        if (alt === null) continue;
        if (m.index > last) out.push({ t: text.slice(last, m.index) });
        out.push({ t: m[0], kind: 'invalid', sub: iban ? 'iban' : 'dni', alt, bbox });
        last = m.index + m[0].length;
    }
    if (last < text.length) out.push({ t: text.slice(last) });
}
// Pista para localizar el aviso en la página: altura proporcional en la transcripción y
// palabras vecinas (desempatan textos repetidos y confirman la zona).
function pistaTexto(texto, ini, fin) {
    const antes = (texto.slice(0, ini).match(/\S+/g) || []).slice(-6).join(' ');
    const despues = (texto.slice(fin).match(/\S+/g) || []).slice(0, 6).join(' ');
    return { pos: +(((ini + fin) / 2) / Math.max(texto.length, 1)).toFixed(4), antes, despues };
}
// Segmentos de la página: texto plano + avisos (doubt = doble lectura, invalid = DNI/IBAN).
function pageSegs(p) {
    if (p._segs) return p._segs;
    const out = [];
    if (p.diff) p.diff.forEach(s => (s.diff ? out.push({ t: s.t, kind: 'doubt', alt: s.other ?? '', bbox: s.bbox }) : splitInvalid(s.t, null, out)));
    else splitInvalid(p.text || '', null, out);
    let cursor = 0;
    const full = out.map(s => s.t).join('');
    for (const s of out) {
        if (s.kind) s.pista = pistaTexto(full, cursor, cursor + s.t.length);
        cursor += s.t.length;
    }
    out.forEach((s, i) => { if (s.kind) s.id = 'w' + i; });
    return (p._segs = out);
}
const warns = p => (p && p.status === 'done' && p.quality !== 'bad' && !p.validated ? pageSegs(p).filter(s => s.kind) : []);
const pending = p => warns(p).filter(s => !(s.id in p.fixes));
function pstate(p) {
    if (!p || p.status !== 'done') return 'n';
    if (p.validated) return 'v';
    if (p.esc) return 'esc';
    if (p.quality === 'bad') return 'bad';
    return pending(p).length ? 'w' : 'ok';
}
const finalText = p => p.edit ?? pageSegs(p).map(s => (s.id in p.fixes ? p.fixes[s.id] : s.t)).join('');
// Cuerpo del PATCH: si la página tiene formato se manda el HTML (el backend saca el texto); si no, el texto (borra el HTML).
const pageBody = p => (p.fmt && p.html ? { html: p.html } : { texto: finalText(p) });
const docPages = d => range(d.total).map(n => d.pages[n]).filter(Boolean);
const docAllDone = d => d.total > 0 && docPages(d).every(p => ['v', 'esc'].includes(pstate(p)));
// Con la cola de OCR, las páginas ya guardadas se editan aunque el resto siga en proceso.
const RUNNING = ['pendiente', 'ocr_procesando'];
const editable = d => d && (d.estado === 'ocr_completado' || RUNNING.includes(d.estado));
function nextAttention(d, from) {
    for (let k = 1; k <= d.total; k++) {
        const m = ((from - 1 + k) % d.total) + 1;
        if (!['v', 'esc'].includes(pstate(d.pages[m]))) return m;
    }
    return null;
}

// ---------- sesión ----------
// El backend puede estar ocupado con una comprobación de IA larga: un timeout de 10 s no
// significa que el contenedor esté parado, así que se reintenta antes de enseñar el aviso.
async function meConEspera(intentos = 3) {
    for (let i = 0; ; i++) {
        try { return await getJ('/user/me', { timeout: 20000 }); }
        catch (e) {
            if (e.code !== 'API_TIMEOUT' || i >= intentos - 1) throw e;
            await new Promise(listo => setTimeout(listo, 3000));
        }
    }
}
async function boot() {
    try {
        S.user = await meConEspera();
        S.apiErr = '';
        let id = null;
        try { id = sessionStorage.getItem('icat_doc'); } catch (e) { /* sin storage */ }
        if (id) await loadDoc(id).catch(() => null);
    } catch (e) { S.user = null; if (e.code === 'API_TIMEOUT') S.apiErr = e.message; }
    S.booting = false;
    if (!S.user && !S.apiErr) go('#login');
    up();
}
async function logout() {
    stopPoll();
    try { await api('/user/logout', { method: 'POST' }); } catch (e) { /* ya caducada */ }
    S.user = null; S.curDoc = null; S.an = null; S.jg = null; S.exp = null;
    try { sessionStorage.removeItem('icat_doc'); } catch (e) { /* sin storage */ }
    go('#login'); up();
}

// ---------- documentos ----------
async function loadDoc(id) {
    stopPoll();
    const [det, pg] = await Promise.all([getJ(`/documents/${id}`), getJ(`/documents/${id}/pages`)]);
    const meta = (det.version_actual && det.version_actual.metadatos_proceso) || {};
    if (RUNNING.includes(det.estado) && !det.num_paginas) det.num_paginas = (await getJ(`/documents/${id}/progress`).catch(() => ({}))).total_pages;
    const d = {
        id, name: det.nombre_original, estado: det.estado, mode: meta.modo === 'simple' ? 'single' : 'double',
        total: Math.max(pg.items.length, det.num_paginas || 0), pages: {}, done: true, error: '', jg: det.justicia_gratuita,
    };
    pg.items.forEach(r => { const p = newPage(r.numero); setPageData(p, r); d.pages[r.numero] = p; });
    range(d.total).forEach(n => { d.pages[n] = d.pages[n] || newPage(n); });
    S.curDoc = d; remember(id);
    if (RUNNING.includes(d.estado)) pollDoc(d);
    return d;
}
async function openDoc(row) {
    try {
        const d = await loadDoc(row.id);
        S.cur = nextAttention(d, d.total) || 1; S.hl = null;
        go(['ocr_completado'].includes(d.estado) ? '#revisio' : ['en_revision', 'aprobado'].includes(d.estado) ? '#anonimitzar' : d.estado === 'exportado' ? '#exportat' : '#revisio');
    } catch (e) { fail(e); }
}
// Documento en cola o transcribiéndose: a revisión si ya hay páginas hechas; si no, al progreso.
async function openRunning(row) {
    try {
        const d = await loadDoc(row.id);
        S.hl = null;
        // Con alguna página ya transcrita se entra a revisarla mientras el OCR sigue con las demás.
        const lista = docPages(d).find(p => p.status === 'done');
        S.cur = lista ? lista.n : 1;
        go(lista ? '#revisio' : '#processant'); up();
    } catch (e) { fail(e); }
}
async function loadList() {
    try {
        const q = S.q.trim();
        const j = await getJ('/documents?limit=100' + (q ? '&q=' + encodeURIComponent(q) : ''));
        // pendiente puede ser «en cola» o «falló»: el error solo viene en /progress
        await Promise.all(j.items.filter(d => RUNNING.includes(d.estado)).map(d => {
            const prev = S.docs.find(x => x.id === d.id);
            return getJ(`/documents/${d.id}/progress`).then(g => {
                d._err = g.error; marcaPaginas(d, g.pages_done || 0, prev); d.queue_position = g.queue_position; d.num_paginas = d.num_paginas || g.total_pages; d.elapsed = g.elapsed_seconds; d.elapsedAt = Date.now(); d.avg_page = g.avg_page_seconds; d.last_page = g.last_page_seconds;
            }, () => null);
        }));
        S.docs = j.items; up();
    } catch (e) { fail(e); }
}
// Solo admin: borra cualquier documento (borrado lógico, estado `eliminado`).
async function borrarDoc(d) {
    if (!confirm(`${t('del_doc_conf')}\n${d.nombre_original || d.title || ''}`)) return;
    try {
        await sendJ(`/documents/${d.id}`, 'DELETE');
        S.docs = S.docs.filter(x => x.id !== d.id);
        S.arxiu = S.arxiu.filter(x => x.id !== d.id);
        S.sel.delete(d.id); up();
        toast('✓ ' + t('del_doc_ok'));
        loadList();
        if (location.hash === '#arxiu') loadArxiu();
    } catch (e) { fail(e); }
}
async function loadArxiu() {
    try {
        const q = S.q.trim();
        const j = await getJ('/documents?estado=exportado&limit=100' + (q ? '&q=' + encodeURIComponent(q) : ''));
        S.arxiu = j.items; up();
    } catch (e) { fail(e); }
}

// Progreso por sondeo corto: `/progress` cada 2 s y `/pages` solo cuando termina una página nueva.
// Un NDJSON abierto durante todo el OCR se quedaba colgado en el reenvío de puertos (VSC), dejaba de
// llegar cualquier petición y retenía una conexión de BD por documento; aquí cada petición es corta.
let pollTimer = null;
function stopPoll() { if (pollTimer) { clearInterval(pollTimer); pollTimer = null; } }
function pollDoc(d) {
    stopPoll();
    d.done = false;
    let vistas = -1, busy = false;
    const tick = async () => {
        if (busy || document.hidden || !d.id) return;
        busy = true;
        try {
            const g = await getJ(`/documents/${d.id}/progress`);
            if (S.curDoc !== d) { stopPoll(); return; }
            d.queue = g.queue_position || 0;
            d.total = Math.max(d.total, g.total_pages || 0);
            d.num_paginas = d.total;
            d.estado = g.estado;
            // Tiempos para la ETA del progreso: el servidor manda y aquí se repintan cada segundo.
            d.elapsed = g.elapsed_seconds; d.elapsedAt = Date.now();
            d.avg_page = g.avg_page_seconds; d.last_page = g.last_page_seconds;
            marcaPaginas(d, g.pages_done || 0);
            if ((g.pages_done || 0) !== vistas) {  // una lectura por página terminada, no por sondeo
                vistas = g.pages_done || 0;
                const pg = await getJ(`/documents/${d.id}/pages`);
                pg.items.forEach(r => {
                    const p = d.pages[r.numero] || (d.pages[r.numero] = newPage(r.numero));
                    if (p.status !== 'done') setPageData(p, r);  // igual que el stream: no pisar lo que se edita
                });
                range(d.total).forEach(n => { d.pages[n] = d.pages[n] || newPage(n); });
                const primera = docPages(d).find(p => p.status !== 'done');
                if (primera && !g.queue_position && RUNNING.includes(g.estado)) primera.status = 'run';
            }
            if (g.error) { d.error = g.error === 'CANCELADO' ? t('q_cancelat') : t('q_error'); d.done = true; stopPoll(); }
            else if (!RUNNING.includes(g.estado)) { d.done = true; stopPoll(); }
            up();
        } catch (e) { /* fallo puntual de red: se reintenta en el siguiente sondeo */ }
        finally { busy = false; }
    };
    tick();
    pollTimer = setInterval(tick, 2000);
}
// Reintento del OCR de un documento fallido o cancelado: vuelve a la cola y se sigue su progreso.
async function retryDoc(d) {
    try {
        await sendJ(`/documents/${d.id}/retry`, 'POST');
        d.error = ''; d._err = ''; d.done = false;
        toast(t('q_retry_ok'));
        if (d.total) { docPages(d).forEach(p => { p.status = 'q'; }); pollDoc(d); }
        up(); loadList();
    } catch (e) { fail(e); }
}
// Varios ficheros: se encolan sin stream (202) y se sigue el progreso desde la safata.
async function queueUploads(files) {
    for (const file of files) {
        // Los rechazados quedan en un aviso fijo: un toast se pisaría con el siguiente fichero.
        if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) { S.rej.push(file.name + ': ' + t('err_pdf')); continue; }
        if (file.size > MAX_MB * 1024 * 1024) { S.rej.push(file.name + ': ' + t('err_size')); continue; }
        const fd = new FormData();
        fd.append('file', file); fd.append('modo', S.mode === 'double' ? 'doble' : 'simple');
        try { await api('/transform/document', { method: 'POST', body: fd }); toast('✓ ' + file.name + ' · ' + t('q_added')); } catch (e) { S.rej.push(file.name + ': ' + (e.code === 'DOCUMENTO_DUPLICADO' ? t('dup') : e.message)); up(); }
    }
    loadList();
}
function startUpload(file) {
    if (!file) return;
    if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) return toast(t('err_pdf'));
    if (file.size > MAX_MB * 1024 * 1024) return toast(t('err_size'));
    stopPoll();
    const doc = { id: null, name: file.name, mode: S.mode, estado: 'pendiente', total: 0, pages: {}, stats: null, error: '', done: false };
    S.curDoc = doc; S.cur = 1;
    go('#processant'); up();
    const fd = new FormData();
    fd.append('file', file); fd.append('modo', S.mode === 'double' ? 'doble' : 'simple');
    // Subida y 202: el OCR lo hace la cola; el progreso se sigue con sondeos cortos.
    api('/transform/document', { method: 'POST', body: fd })
        .then(async r => { const j = await r.json(); doc.id = j.id; remember(j.id); pollDoc(doc); })
        .catch(e => { doc.error = e.code === 'DOCUMENTO_DUPLICADO' ? t('dup') : e.message; doc.done = true; stopPoll(); up(); });
}
async function reOcr(d, n, file) {
    const p = d.pages[n], fd = new FormData();
    fd.append('modo', d.mode === 'double' ? 'doble' : 'simple');
    if (file) fd.append('file', file);
    p.status = 'run'; S.hl = null; up();
    try {
        setPageData(p, await (await api(`/documents/${d.id}/pages/${n}/ocr`, { method: 'POST', body: fd })).json());
        toast('✓ ' + (file ? t('esc_ok') : t('retranscriure')));
    } catch (e) { p.status = 'done'; fail(e); }
    up();
}
// Guardado de la transcripción: PATCH con retardo para no enviar cada tecla.
const saveTimers = {};
function saveText(d, p) {
    if (!editable(d)) return;
    clearTimeout(saveTimers[p.n]);
    saveTimers[p.n] = setTimeout(() => {
        sendJ(`/documents/${d.id}/pages/${p.n}`, 'PATCH', pageBody(p)).catch(fail);
    }, 800);
}
// PDF de la transcripción antes de anonimizar: <nombre>_trans.pdf
async function exportTranscrit(id, name) {
    try {
        const r = await api(`/documents/${id}/export/transcrito`, { method: 'POST' });
        download(await r.blob(), (name || 'document').replace(/\.[^.]+$/, '') + '_trans.pdf');
    } catch (e) { fail(e); }
}
async function exportDoc(id, name) {
    try {
        const r = await api(`/documents/${id}/export`, { method: 'POST' });
        const blob = await r.blob();
        const fname = (name || 'document').replace(/\.[^.]+$/, '') + '_anon.pdf';
        S.exp = { id, name: fname, hash: r.headers.get('X-Document-Hash'), blob };
        S.audit = (await getJ(`/audit?entidad_id=${id}&limit=100`)).items;
        go('#exportat'); up();
    } catch (e) { fail(e); }
}

// ---------- revisión: avisos en el texto ----------
function warnNode(s, p) {
    const el = document.createElement('span');
    el.dataset.wid = s.id;
    if (s.id in p.fixes) { el.className = 'fixed'; el.textContent = p.fixes[s.id]; return el; }
    el.className = s.kind;
    el.textContent = s.t;
    el.tabIndex = 0;
    el.contentEditable = 'false';
    el.setAttribute('role', 'button');
    el.setAttribute('aria-label', s.kind === 'doubt' ? t('dues') : s.sub === 'dni' ? t('dni_bad') : t('iban_bad'));
    return el;
}
// Pinta el texto con nodos DOM (nunca HTML del OCR). Si hay edición, se reubican los avisos pendientes en ella.
function buildText(el, p) {
    el.replaceChildren();
    if (p.html) { el.append(cleanFrag(p.html)); markWarns(el, p); return; }
    const segs = pageSegs(p);
    let changed = false;
    if (!p.text && p.edit === undefined) { el.append(t('buit')); return; }
    if (p.edit === undefined) {
        segs.forEach(s => el.append(s.kind ? warnNode(s, p) : s.t));
    } else {
        let pos = 0;
        for (const s of segs.filter(x => x.kind && !(x.id in p.fixes))) {
            const i = p.edit.indexOf(s.t, pos);
            if (i < 0) { p.fixes[s.id] = ''; changed = true; continue; } // el usuario lo cambió a mano
            el.append(p.edit.slice(pos, i), warnNode(s, p));
            pos = i + s.t.length;
        }
        el.append(p.edit.slice(pos));
    }
    if (changed) setTimeout(up);
}
function onTextInput(d, p, el, ev, sinHistorial) {
    if (!sinHistorial && !histCmd) histGuardar(p, ev && /^format/.test(ev.inputType || '') ? 'cmd' : 'texto');
    if (ev && /^format/.test(ev.inputType || '')) p.fmt = true; // Ctrl+B/I/U nativos
    p.edit = plainOf(el);
    if (p.fmt) p.html = toHtml(el);
    for (const s of pending(p)) if (!el.querySelector(`[data-wid="${s.id}"]`)) p.fixes[s.id] = '';
    saveText(d, p);
    up();
}
function openWarn(el, p) {
    const r = el.getBoundingClientRect();
    S.pop = { type: 'warn', p, id: el.dataset.wid, left: r.left + scrollX, top: r.bottom + scrollY + 8 };
    up();
}
function applyFix(p, id, val, manual) {
    const tx = document.getElementById('txt');
    histGuardar(p, 'cmd');
    const el = tx && tx.querySelector(`[data-wid="${id}"]`);
    // El tramo dudoso lleva pegado el espacio o salto de línea siguiente: se conserva al corregir.
    const s = pageSegs(p).find(x => x.id === id), orig = s ? s.t : '';
    if (orig.trim()) val = /^\s*/.exec(orig)[0] + val.trim() + /\s*$/.exec(orig)[0];
    p.fixes[id] = val;
    if (el) {
        el.textContent = val; el.className = 'fixed';
        ['contenteditable', 'tabindex', 'role', 'aria-label'].forEach(a => el.removeAttribute(a));
    }
    if (tx) { p.edit = plainOf(tx); if (p.fmt) p.html = toHtml(tx); }
    saveText(S.curDoc, p);
    S.pop = null; up();
    if (manual && el) {
        tx.focus();
        const r = document.createRange(); r.selectNodeContents(el);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    }
}
function setHl(v) {
    if (JSON.stringify(v) === JSON.stringify(S.hl)) return;
    S.hl = v; up();
}
function hoverWarn(target, p, d) {
    const w = target.closest && target.closest('[data-wid]');
    const s = w && pageSegs(p).find(x => x.id === w.dataset.wid);
    if (!s) return setHl(null);
    hoverSeg(s, p, d);
}
function hoverSeg(s, p, d) {
    if (s.bbox || s.bbox === false) return setHl(s.bbox || 'none');
    S.hlWant = s.id;
    setHl('wait'); // contorno que late mientras llega la caja
    if (p._locBusy) return; // la llamada en lote ya la traerá
    // Sin caja (el lote falló o no se pidió): se pide sola al backend con la misma pista.
    const pi = s.pista || {}, qs = new URLSearchParams({ q: s.t.trim() });
    if (pi.pos != null) qs.set('pos', pi.pos);
    if (pi.antes) qs.set('antes', pi.antes);
    if (pi.despues) qs.set('despues', pi.despues);
    getJ(`/documents/${d.id}/pages/${p.n}/locate?${qs}`)
        .then(r => { s.bbox = r.bbox || undefined; if (S.hlWant === s.id) setHl(s.bbox || 'none'); })
        .catch(() => { if (S.hlWant === s.id) setHl('none'); }); // fallo de red: se reintenta al pasar
}
// Al mostrar la página se recalculan los avisos de doble lectura: páginas guardadas pueden
// conservar cajas antiguas, anteriores a la búsqueda por posición/contexto.
function prefetchBoxes(d, p) {
    if (!d || !d.id || !p || p.status !== 'done' || p._loc) return;
    const miss = warns(p).filter(s => s.t.trim() && (s.kind === 'doubt' || (!s.bbox && s.bbox !== false)));
    if (!miss.length) return;
    miss.forEach(s => { s.bbox = undefined; }); // evita mostrar una caja guardada y obsoleta mientras se recalcula
    p._locBusy = true;
    p._loc = sendJ(`/documents/${d.id}/pages/${p.n}/locate`, 'POST', {
        q: miss.map(s => s.t.trim()), pistas: miss.map(s => s.pista || null),
    })
        .then(r => miss.forEach((s, i) => { s.bbox = (r.bboxes || [])[i] || undefined; }), () => null)
        .then(() => { p._locBusy = false; const s = miss.find(x => x.id === S.hlWant); if (s) hoverSeg(s, p, d); });
}

// ---------- mini Word: formato del texto ----------
const FONTS = ['Georgia', 'Times New Roman', 'Arial', 'Verdana', 'Courier New', 'Roboto'];
const SIZES = [10, 11, 12, 14, 16, 18, 20, 24, 28, 32];
const COLORS = ['#1F2328', '#B2051B', '#1A5FB4', '#26A269', '#C64600', '#613583'];
const TAGS = new Set(['P', 'DIV', 'BR', 'B', 'STRONG', 'I', 'EM', 'U', 'S', 'MARK', 'SPAN', 'FONT',
    'TABLE', 'THEAD', 'TBODY', 'TFOOT', 'TR', 'TD', 'TH', 'CAPTION']);
const font1 = v => (v || '').split(',')[0].replace(/["']/g, '').trim();
// Copia solo los estilos permitidos (misma lista que el backend).
function cleanStyle(src, dst) {
    if (FONTS.includes(font1(src.fontFamily))) dst.fontFamily = font1(src.fontFamily);
    const m = /^(\d+(?:\.\d+)?)(px|pt)$/.exec(src.fontSize || '');
    if (m && +m[1] >= 8 && +m[1] <= 48) dst.fontSize = src.fontSize;
    ['color', 'backgroundColor', 'fontWeight', 'fontStyle'].forEach(k => { if (src[k]) dst[k] = src[k]; });
    if (['left', 'center', 'right', 'justify'].includes(src.textAlign)) dst.textAlign = src.textAlign;
    // execCommand escribe text-decoration-line; el backend solo admite text-decoration
    const td = src.textDecoration || src.textDecorationLine;
    if (td && td !== 'none') dst.textDecoration = td;
}
// Reconstruye el árbol con nodos nuevos: etiquetas fuera de la lista se desenvuelven; de los atributos solo queda style filtrado.
function cleanNode(n, out) {
    for (const c of n.childNodes) {
        if (c.nodeType === 3) { out.append(c.data); continue; }
        if (c.nodeType !== 1 || ['SCRIPT', 'STYLE', 'TEMPLATE', 'TITLE'].includes(c.tagName)) continue;
        if (!TAGS.has(c.tagName)) { cleanNode(c, out); continue; }
        const e = document.createElement(c.tagName === 'FONT' ? 'span' : c.tagName.toLowerCase());
        cleanStyle(c.style, e.style);
        if (c.tagName === 'TD' || c.tagName === 'TH') {
            ['colspan', 'rowspan'].forEach(a => {
                const v = c.getAttribute(a);
                if (v && /^\d{1,2}$/.test(v)) e.setAttribute(a, v);
            });
        }
        if (c.tagName === 'FONT') {
            if (FONTS.includes(font1(c.getAttribute('face')))) e.style.fontFamily = font1(c.getAttribute('face'));
            if (c.getAttribute('color')) e.style.color = c.getAttribute('color');
        }
        cleanNode(c, e);
        out.append(e);
    }
    return out;
}
const cleanFrag = str => cleanNode(new DOMParser().parseFromString(str, 'text/html').body, document.createDocumentFragment());
// HTML a guardar: sin las marcas de aviso (son solo UI) y saneado.
function toHtml(el) {
    const c = el.cloneNode(true);
    c.querySelectorAll('[data-img]').forEach(x => x.remove()); // las imágenes van aparte (imagenes_layout)
    c.querySelectorAll('[data-wid]').forEach(w => w.replaceWith(...w.childNodes));
    const box = document.createElement('div');
    cleanNode(c, box);
    return box.innerHTML;
}
// En páginas con formato, los avisos pendientes se vuelven a marcar buscando su texto en los nodos de texto.
// shortcut: un aviso partido entre dos estilos no se encuentra y se da por resuelto, como al editar a mano.
function markWarns(el, p) {
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node = w.nextNode(), changed = false;
    for (const s of pageSegs(p).filter(x => x.kind && !(x.id in p.fixes) && x.t)) {
        let i = -1;
        while (node && (i = node.data.indexOf(s.t)) < 0) node = w.nextNode();
        if (!node) { p.fixes[s.id] = ''; changed = true; continue; }
        const hit = node.splitText(i), after = hit.splitText(s.t.length);
        hit.replaceWith(warnNode(s, p));
        node = after; w.currentNode = after;
    }
    if (changed) setTimeout(up);
}
let fmtRange = null; // última selección dentro del texto: los controles de la barra la roban al recibir foco
// Historial por página para Ctrl+Z / Ctrl+Y: texto, formato, tablas y correcciones de avisos.
// Se guarda el estado antes de cada cambio; al escribir seguido se agrupa en un solo paso.
const HIST_MAX = 100;
let histCmd = false, histUltimo = null;
const histSnap = p => ({ fmt: !!p.fmt, html: p.html, edit: p.edit, fixes: { ...p.fixes }, imgs: p.imgs && p.imgs.map(im => ({ ...im })) });
function histGuardar(p, tipo) {
    if (tipo === 'texto' && histUltimo && histUltimo.p === p && Date.now() - histUltimo.t < 800) {
        histUltimo.t = Date.now();
        return;
    }
    (p._undo || (p._undo = [])).push(histSnap(p));
    if (p._undo.length > HIST_MAX) p._undo.shift();
    p._redo = [];
    histUltimo = tipo === 'texto' ? { p, t: Date.now() } : null;
}
function undoRedo(d, p, rehacer) {
    if (!editable(d) || !p) return;
    const desde = rehacer ? '_redo' : '_undo', hacia = rehacer ? '_undo' : '_redo';
    if (!p[desde] || !p[desde].length) return;
    (p[hacia] || (p[hacia] = [])).push(histSnap(p));
    const s = p[desde].pop();
    p.fmt = s.fmt; p.html = s.html; p.edit = s.edit; p.fixes = { ...s.fixes };
    p.imgs = (s.imgs || []).map(im => ({ ...im }));
    histUltimo = null;
    const el = document.getElementById('txt');
    if (el) {
        buildText(el, p);
        placeExtras(el, d, p);
        el.focus();
        const r = document.createRange(); r.selectNodeContents(el); r.collapse(false);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    }
    saveText(d, p);
    if (p.imgs) saveImagenes(d, p);
    up();
}
function fmtCmd(d, p, fn) {
    const el = document.getElementById('txt');
    if (!el) return;
    el.focus();
    if (fmtRange) { const sel = getSelection(); sel.removeAllRanges(); sel.addRange(fmtRange); }
    histGuardar(p, 'cmd');
    document.execCommand('styleWithCSS', false, true);
    histCmd = true;
    try { fn(el); } finally { histCmd = false; }
    p.fmt = true;
    onTextInput(d, p, el, null, true);
}
const exec = (c, v) => () => document.execCommand(c, false, v);
// Con texto seleccionado la tabla se construye a partir de él: cada línea es una fila y las
// columnas salen del espaciado (tabuladores, 2+ espacios, «|» o, si todas las líneas tienen las
// mismas palabras, espacios simples). Sin selección, una tabla 2×2.
// Las celdas se editan como texto normal (Tab escribe un tabulador dentro de la celda).
const partir = l => l.includes('\t') ? l.split(/\t+/)
    : /\s{2,}/.test(l) ? l.split(/\s{2,}/)
    : l.includes('|') ? l.split(/\s*\|\s*/) : null;
function insertTable() {
    const sel = getSelection();
    const lineas = (sel && sel.rangeCount ? sel.toString() : '').split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    let filas = lineas.map(partir);
    if (lineas.length && filas.some(f => !f)) {
        const porPalabra = lineas.map(l => l.split(/\s+/));
        const n = porPalabra[0].length;
        filas = n > 1 && porPalabra.every(f => f.length === n) ? porPalabra : lineas.map(l => [l]);
    }
    if (!filas.length) {
        document.execCommand('insertHTML', false,
            '<table><tbody><tr><td><br></td><td><br></td></tr><tr><td><br></td><td><br></td></tr></tbody></table><p><br></p>');
        return;
    }
    const columnas = Math.max(...filas.map(f => f.length));
    const tabla = document.createElement('table'), cuerpo = document.createElement('tbody');
    for (const celdas of filas) {
        const tr = document.createElement('tr');
        for (let i = 0; i < columnas; i++) {
            const td = document.createElement('td'), texto = (celdas[i] || '').trim();
            if (texto) td.textContent = texto; else td.append(document.createElement('br'));
            tr.append(td);
        }
        cuerpo.append(tr);
    }
    tabla.append(cuerpo);
    document.execCommand('insertHTML', false, tabla.outerHTML + '<p><br></p>');
}
// Tabla donde está el cursor (los controles de columna solo salen con el cursor dentro).
function tablaActual() {
    const sel = getSelection();
    if (!sel || !sel.rangeCount) return null;
    const n = sel.anchorNode, el = n && (n.nodeType === 1 ? n : n.parentElement);
    const celda = el && el.closest && el.closest('td,th');
    const tabla = celda && celda.closest('table');
    return tabla && document.getElementById('txt')?.contains(tabla) ? { tabla, col: celda.cellIndex } : null;
}
// Columnas: se opera sobre la columna del cursor; filas irregulares (colspan) se dejan quietas.
function colAdd() {
    const c = tablaActual(); if (!c) return;
    for (const tr of c.tabla.rows) {
        const ref = tr.cells[c.col], td = document.createElement(ref && ref.tagName === 'TH' ? 'th' : 'td');
        td.append(document.createElement('br'));
        tr.insertBefore(td, tr.cells[c.col + 1] || null);
    }
}
function colDel() {
    const c = tablaActual(); if (!c || c.tabla.rows[0].cells.length <= 1) return;
    for (const tr of c.tabla.rows) if (tr.cells[c.col]) tr.deleteCell(c.col);
}
const colMove = dir => () => {
    const c = tablaActual(); if (!c) return;
    const j = c.col + dir;
    if (j < 0 || c.tabla.rows.some(tr => !tr.cells[c.col] || !tr.cells[j])) return;
    const [a, b] = dir > 0 ? [j, c.col] : [c.col, j];
    for (const tr of c.tabla.rows) tr.insertBefore(tr.cells[a], tr.cells[b]);
};
const colBg = color => () => {
    const c = tablaActual(); if (!c) return;
    for (const tr of c.tabla.rows) if (tr.cells[c.col]) tr.cells[c.col].style.backgroundColor = color;
};
// Tamaño real de lo seleccionado: el del primer carácter de la selección, no el del contenedor
// (que en una celda o un <span> heredado daría el de la página entera).
function tamSeleccion(r) {
    let n = r.startContainer;
    if (n.nodeType !== 3) n = document.createTreeWalker(n, NodeFilter.SHOW_TEXT).nextNode();
    const e = n && n.parentElement;
    return (e && Math.round(parseFloat(getComputedStyle(e).fontSize))) || null;
}
// «Quitar formato» (⨯) sobre una tabla deja su texto: una línea por fila, celdas separadas por un
// espacio, igual que el texto del OCR del que salió. execCommand('removeFormat') no la deshace.
function quitarFormato() {
    const raiz = document.getElementById('txt'), sel = getSelection();
    if (!raiz || !sel || !sel.rangeCount) return;
    const r = sel.getRangeAt(0);
    // Solo las tablas enteras dentro de la selección: con el cursor o media tabla dentro,
    // el ⨯ quita formato al texto sin deshacer la tabla.
    const tablas = r.collapsed ? [] : [...raiz.querySelectorAll('table')].filter(tb => r.containsNode(tb));
    if (!tablas.length) { document.execCommand('removeFormat'); return; }
    const nuevos = [];
    for (const tb of tablas) {
        const ps = [...tb.rows].map(tr => {
            const p = document.createElement('p');
            const txt = [...tr.cells].map(td => td.textContent.trim()).filter(Boolean).join(' ');
            if (txt) p.textContent = txt; else p.append(document.createElement('br'));
            return p;
        });
        if (!ps.length) continue;
        tb.replaceWith(...ps);
        nuevos.push(...ps);
    }
    const nuevo = document.createRange();
    nuevo.setStartBefore(nuevos[0]);
    nuevo.setEndAfter(nuevos[nuevos.length - 1]);
    sel.removeAllRanges();
    sel.addRange(nuevo);
    fmtRange = nuevo.cloneRange();
    document.execCommand('removeFormat');  // el texto que queda pierde negritas y tamaños
}
// Alinear (Left/Center/Right/Full) el párrafo de la selección. Si la página es texto plano, la
// línea se envuelve antes en un <div>: si no, el navegador alinearía la página entera.
function alinear(v) {
    const el = document.getElementById('txt'), sel = getSelection();
    if (!el || !sel || !sel.rangeCount) return;
    const n = sel.anchorNode, a = n && (n.nodeType === 1 ? n : n.parentElement);
    if (!(a && a !== el && el.contains(a) && a.closest('p,div,td,th')))
        document.execCommand('formatBlock', false, 'div');
    document.execCommand('justify' + v);
    // El bloque nuevo ya da el salto de línea; el \n que queda en el texto de al lado lo duplicaría
    // y el texto plano ganaría una línea en blanco por párrafo alineado.
    el.querySelectorAll('div,p').forEach(b => {
        [b.previousSibling, b.nextSibling].forEach((t, i) => {
            if (t && t.nodeType === 3) t.data = t.data.replace(i ? /^\n/ : /\n$/, '');
        });
    });
}
// execCommand fontSize solo admite 1-7: se aplica 7 y se cambia por la medida real.
const setSize = v => el => {
    document.execCommand('fontSize', false, '7');
    el.querySelectorAll('font[size="7"],[style*="xxx-large"]').forEach(f => { f.removeAttribute('size'); f.style.fontSize = v + 'px'; });
};
const markIcon = html`<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" focusable="false">
    <path d="M9.9 2.2 13.8 6.1 7.4 12.5 4.6 13.4 2.6 11.4 3.5 8.6Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
    <path d="M2.6 14.4h10.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
</svg>`;
const alignIcon = tipo => {
    const corto = tipo === 'center' ? 3 : tipo === 'right' ? 5 : 1;
    const anchos = tipo === 'justify' ? [10, 10, 10, 10] : [10, 6, 10, 6];
    return html`<svg viewBox="0 0 12 12" width="14" height="14" aria-hidden="true" focusable="false">
        ${anchos.map((w, i) => html`<rect key=${i} x=${w === 10 ? 1 : corto} y=${1.3 + i * 2.8}
            width=${w} height="1.4" rx="0.4" />`)}
    </svg>`;
};
function FmtBar({ d, p, ed }) {
    const [st, setSt] = useState({});
    useEffect(() => {
        const on = () => {
            const sel = getSelection(), el = document.getElementById('txt');
            if (!sel.rangeCount || !el || !el.contains(sel.anchorNode)) return;
            fmtRange = sel.getRangeAt(0).cloneRange();
            const a = sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement;
            const q = c => { try { return document.queryCommandState(c); } catch (e) { return false; } };
            const celda = a.closest && a.closest('td,th');
            const ta = (getComputedStyle((a.closest && a.closest('p,div,td,th')) || el).textAlign || '').toLowerCase();
            setSt({ b: q('bold'), i: q('italic'), u: q('underline'), s: q('strikeThrough'),
                font: font1(document.queryCommandValue('fontName')), size: tamSeleccion(sel.getRangeAt(0)),
                tab: !!celda && !!celda.closest('table'),
                al: !['center', 'right', 'justify'].includes(ta),
                ac: ta === 'center', ar: ta === 'right', aj: ta === 'justify' });
        };
        document.addEventListener('selectionchange', on);
        return () => { document.removeEventListener('selectionchange', on); fmtRange = null; };
    }, []);
    const run = fn => fmtCmd(d, p, fn);
    const keep = e => e.preventDefault(); // que el botón no quite la selección del texto
    const hbtn = (k, label, rehacer) => html`<button key=${label} type="button" disabled=${!ed} aria-label=${t(label)} title=${t(label)}
        onMouseDown=${keep} onClick=${() => undoRedo(d, p, rehacer)}>${k}</button>`;
    const btn = (k, label, fn, pressed, style, cls) => html`<button key=${label} type="button" className=${cls} disabled=${!ed} aria-label=${t(label)} title=${t(label)}
        aria-pressed=${pressed} style=${style} onMouseDown=${keep} onClick=${() => run(fn)}>${k}</button>`;
    const sw = (c, label, cmd) => html`<button key=${cmd + c} type="button" className="sw" disabled=${!ed} aria-label=${label + ' ' + c} title=${label + ' ' + c}
        style=${{ background: c }} onMouseDown=${keep} onClick=${() => run(exec(cmd, c))}></button>`;
    return html`<div className="fmt" role="toolbar" aria-label=${t('f_bar')}>
        <select aria-label=${t('f_font')} title=${t('f_font')} disabled=${!ed} value=${FONTS.includes(st.font) ? st.font : ''}
            onChange=${e => e.target.value && run(exec('fontName', e.target.value))}>
            <option value="" disabled hidden>${t('f_font')}</option>
            ${FONTS.map(f => html`<option key=${f} value=${f} style=${{ fontFamily: f }}>${f}</option>`)}
        </select>
        <select aria-label=${t('f_size')} title=${t('f_size')} disabled=${!ed} value=${st.size ? String(st.size) : ''}
            onChange=${e => e.target.value && run(setSize(e.target.value))}>
            <option value="">${t('f_size')}</option>
            ${[...new Set([...SIZES, st.size].filter(Boolean))].sort((a, b) => a - b)
                .map(z => html`<option key=${z} value=${String(z)}>${z}</option>`)}
        </select>
        <span className="sep" aria-hidden="true"></span>
        ${btn('B', 'f_bold', exec('bold'), !!st.b, { fontWeight: 700 })}
        ${btn('I', 'f_italic', exec('italic'), !!st.i, { fontStyle: 'italic' })}
        ${btn('U', 'f_under', exec('underline'), !!st.u, { textDecoration: 'underline' })}
        ${btn('S', 'f_strike', exec('strikeThrough'), !!st.s, { textDecoration: 'line-through' })}
        <span className="sep" aria-hidden="true"></span>
        ${btn(alignIcon('left'), 'f_align_left', () => alinear('Left'), !!st.al, null, 'ali')}
        ${btn(alignIcon('center'), 'f_align_center', () => alinear('Center'), !!st.ac, null, 'ali')}
        ${btn(alignIcon('right'), 'f_align_right', () => alinear('Right'), !!st.ar, null, 'ali')}
        ${btn(alignIcon('justify'), 'f_align_justify', () => alinear('Full'), !!st.aj, null, 'ali')}
        <span className="sep" aria-hidden="true"></span>
        <details className="clr">
            <summary aria-label=${t('f_color')} title=${t('f_color')}><span aria-hidden="true">A</span>▾</summary>
            <div className="clr-pop"
                onClick=${e => { if (e.target.closest('button')) e.currentTarget.closest('details').open = false; }}>
                ${COLORS.map(c => sw(c, t('f_color'), 'foreColor'))}
                <input type="color" aria-label=${t('f_color') + ' · ' + t('f_custom')} title=${t('f_custom')} disabled=${!ed}
                    onChange=${e => { run(exec('foreColor', e.target.value)); e.currentTarget.closest('details').open = false; }} />
            </div>
        </details>
        <span className="sep" aria-hidden="true"></span>
        <details className="clr">
            <summary aria-label=${t('f_mark')} title=${t('f_mark')}>${markIcon}▾</summary>
            <div className="clr-pop"
                onClick=${e => { if (e.target.closest('button')) e.currentTarget.closest('details').open = false; }}>
                ${COLORS.map(c => sw(c, t('f_mark'), 'hiliteColor'))}
                <input type="color" aria-label=${t('f_mark') + ' · ' + t('f_custom')} title=${t('f_custom')} disabled=${!ed}
                    onChange=${e => { run(exec('hiliteColor', e.target.value)); e.currentTarget.closest('details').open = false; }} />
                <button type="button" className="sw" disabled=${!ed} aria-label=${t('f_none')} title=${t('f_none')} onMouseDown=${keep}
                    onClick=${() => run(exec('hiliteColor', 'transparent'))}>⌀</button>
            </div>
        </details>
        <span className="sep" aria-hidden="true"></span>
        ${btn(t('f_table_btn'), 'f_table', insertTable, false, null, 'tbl')}
        ${st.tab ? html`<span key="tsep" className="sep" aria-hidden="true"></span>
            ${btn('+▥', 'f_col_add', colAdd)}
            ${btn('−▥', 'f_col_del', colDel)}
            ${btn('⇠', 'f_col_left', colMove(-1))}
            ${btn('⇢', 'f_col_right', colMove(1))}
            <input key="tbg" type="color" aria-label=${t('f_col_bg')} title=${t('f_col_bg')} disabled=${!ed}
                onChange=${e => run(colBg(e.target.value))} />` : null}
        ${hbtn('↶', 'f_undo', false)}
        ${hbtn('↷', 'f_redo', true)}
        ${btn('⨯', 'f_clear', quitarFormato)}
    </div>`;
}

// Tablas detectadas (decisión 0023): solo lectura, así se reconstruyen en el PDF. Si se edita el
// texto, el backend deja de enviarlas (la huella no casa) y aquí se ocultan ya mientras se edita.
// [texto, columna, ancho] de cada celda visible: las combinadas (spans [fila, c0, c1]) ocupan su tramo.
const celdasFila = (tb, f) => tb.filas[f].flatMap((c, j) => {
    const sp = (tb.spans || []).find(s => s[0] === f && j >= s[1] && j <= s[2]);
    return sp && j > sp[1] ? [] : [[c, j, sp ? sp[2] - sp[1] + 1 : 1]];
});
function TablasCad({ p }) {
    return (!p.tablas || !p.tablas.length) && p.tcad ? html`<p className="doc-s tprev">${t('tab_cad')}</p>` : null;
}
// Tabla OCR como tabla real del editor (como en Word): se edita celda a celda y, al guardar con
// formato, va en el HTML y el PDF la reconstruye igual. `data-len` = largo del tramo de texto que sustituye.
function tablaNode(tb) {
    const tabla = document.createElement('table'), cuerpo = document.createElement('tbody');
    tb.filas.forEach((_, f) => {
        const tr = document.createElement('tr');
        celdasFila(tb, f).forEach(([c, , n]) => {
            const td = document.createElement(f ? 'td' : 'th');
            td.textContent = c;
            if (n > 1) td.setAttribute('colspan', n);
            tr.append(td);
        });
        cuerpo.append(tr);
    });
    tabla.append(cuerpo);
    tabla.dataset.len = tb.rango.fin - tb.rango.inicio;
    return tabla;
}
// Punto del DOM [nodo, índice] del carácter `off` del texto. Un aviso o una tabla cuentan enteros
// (no se parten); las imágenes no cuentan. shortcut: con formato (HTML) los saltos de <p>/<br> no
// suman, así que la posición puede bajar alguna línea; vale mientras el PDF use el mismo offset.
function domPos(el, off) {
    let pos = 0, res = null;
    (function walk(n) {
        for (const c of [...n.childNodes]) {
            if (res) return;
            if (c.nodeType === 3) {
                if (pos + c.data.length >= off) { res = [c, off - pos]; return; }
                pos += c.data.length; continue;
            }
            if (c.nodeType !== 1 || c.dataset.img !== undefined) continue;
            if (c.dataset.len || c.dataset.wid) {
                const len = c.dataset.len ? +c.dataset.len : c.textContent.length;
                if (pos + len >= off) { res = [n, [...n.childNodes].indexOf(c) + (off - pos > len / 2 ? 1 : 0)]; return; }
                pos += len; continue;
            }
            walk(c);
        }
    })(el);
    return res || [el, el.childNodes.length];
}
function insertAt(el, ini, fin, nodo) {
    const r = document.createRange();
    r.setStart(...domPos(el, ini));
    r.setEnd(...domPos(el, fin));
    r.deleteContents();
    r.insertNode(nodo);
}
// Tablas (solo sin formato: con HTML ya van dentro) e imágenes en su sitio del texto, de atrás
// adelante para que los offsets anteriores sigan valiendo.
function placeExtras(el, d, p) {
    const ops = [];
    if (!p.html) (p.tablas || []).forEach(tb => { if (tb.rango) ops.push([tb.rango.inicio, tb.rango.fin, () => tablaNode(tb)]); });
    (p.imgs || []).forEach((im, i) => { if (p.ancho && !im.borrada) ops.push([im.offset || 0, im.offset || 0, () => imgNode(d, p, im, i)]); });
    ops.sort((a, b) => b[0] - a[0]).forEach(([a, b, mk]) => insertAt(el, a, b, mk()));
}
function rePlaceImgs(d, p) {
    const el = document.getElementById('txt');
    if (!el) return;
    el.querySelectorAll('[data-img]').forEach(x => x.remove());
    p.imgs.forEach((im, i) => { if (!im.borrada) insertAt(el, im.offset || 0, im.offset || 0, imgNode(d, p, im, i)); });
}
// Texto del editor sin las imágenes (son bloques: innerText les sumaría saltos de línea).
function plainOf(el) {
    el.classList.add('sin-img');
    const s = el.innerText;
    el.classList.remove('sin-img');
    return s;
}

// Fotos, firmas y sellos detectados: recorte de la imagen de la página (bbox en px de esa imagen).
// El revisor la arrastra (offset = línea donde cae, x = margen), la redimensiona desde la esquina (w)
// o la borra; todo en fracciones de la columna de texto, igual que en el PDF.
function cortesTexto(p) {
    const txt = p.edit !== undefined ? p.edit : (p.text || '');
    const cortes = [0, ...Array.from(txt.matchAll(/\n/g), m => m.index), txt.length];
    return { txt, cortes: [...new Set(cortes)].sort((a, b) => a - b) };
}
// Inverso de domPos: offset en el texto del punto [nodo, índice] del DOM.
function textOff(el, node, off) {
    let pos = 0, hit = null;
    (function walk(n) {
        const hijos = [...n.childNodes];
        for (let k = 0; k < hijos.length && hit === null; k++) {
            const c = hijos[k];
            if (n === node && k === off) { hit = pos; return; }
            if (c === node && c.nodeType === 3) { hit = pos + off; return; }
            if (c.nodeType === 3) { pos += c.data.length; continue; }
            if (c.nodeType !== 1 || c.dataset.img !== undefined) continue;
            if (c.dataset.len || c.dataset.wid) {
                if (c.contains(node)) { hit = pos; return; }
                pos += c.dataset.len ? +c.dataset.len : c.textContent.length; continue;
            }
            walk(c);
        }
    })(el);
    return hit ?? pos;
}
// Final de línea más cercano al punto de la hoja donde se suelta la imagen.
function offsetEnPunto(el, p, x, y) {
    const pt = document.caretPositionFromPoint ? document.caretPositionFromPoint(x, y) : null;
    const r = pt ? [pt.offsetNode, pt.offset] : (() => { const g = document.caretRangeFromPoint && document.caretRangeFromPoint(x, y); return g ? [g.startContainer, g.startOffset] : null; })();
    if (!r || !el.contains(r[0])) return null;
    const off = textOff(el, r[0], r[1]);
    const { cortes } = cortesTexto(p);
    return cortes.reduce((a, c) => (Math.abs(c - off) < Math.abs(a - off) ? c : a), cortes[0]);
}
// Ancho y margen por defecto: los del escaneo (fracción de la página).
const imgW = (p, im) => im.w ?? Math.min(1, im.bbox.ancho / p.ancho);
const imgX = (p, im) => Math.min(im.x ?? im.bbox.x / p.ancho, 1 - imgW(p, im));
function saveImagenes(d, p) {
    if (!editable(d)) return;
    clearTimeout(saveTimers['im' + p.n]);
    saveTimers['im' + p.n] = setTimeout(() => {
        sendJ(`/documents/${d.id}/pages/${p.n}`, 'PATCH', {
            imagenes: p.imgs.map((x, i) => ({ i, offset: x.offset, w: x.w ?? null, x: x.x ?? null, borrada: !!x.borrada })),
        }).catch(fail);
    }, 400);
}
function cambiaImg(d, p) { saveImagenes(d, p); rePlaceImgs(d, p); up(); }
// Arrastre con el puntero: `mover` mueve la imagen entera, `tam` cambia el ancho desde la esquina.
function arrastre(ev, d, p, im, caja, modo) {
    if (ev.button !== 0) return;
    histGuardar(p, 'cmd');
    ev.preventDefault(); ev.stopPropagation();
    const el = document.getElementById('txt'), col = el.getBoundingClientRect(), r0 = caja.getBoundingClientRect();
    const dx = ev.clientX - r0.left, dy = ev.clientY - r0.top;
    caja.classList.add('arrastrando');
    const mueve = e => {
        if (modo === 'tam') {
            caja.style.width = Math.max(0.05, Math.min(1 - imgX(p, im), (e.clientX - r0.left) / col.width)) * 100 + '%';
        } else {
            caja.style.transform = `translate(${e.clientX - ev.clientX}px, ${e.clientY - ev.clientY}px)`;
        }
    };
    const suelta = e => {
        removeEventListener('pointermove', mueve); removeEventListener('pointerup', suelta);
        caja.classList.remove('arrastrando');
        if (modo === 'tam') {
            im.w = Math.round(Math.max(0.05, Math.min(1, caja.getBoundingClientRect().width / col.width)) * 1000) / 1000;
            im.x = Math.min(imgX(p, im), 1 - im.w);
        } else {
            caja.style.visibility = 'hidden'; // que el punto de destino no caiga sobre la propia imagen
            const off = offsetEnPunto(el, p, e.clientX, e.clientY - dy + Math.min(r0.height, 24) / 2);
            if (off !== null) im.offset = off;
            im.w = imgW(p, im);
            im.x = Math.round(Math.max(0, Math.min(1 - im.w, (e.clientX - dx - col.left) / col.width)) * 1000) / 1000;
        }
        cambiaImg(d, p);
    };
    addEventListener('pointermove', mueve); addEventListener('pointerup', suelta);
}
function imgNode(d, p, im, i) {
    const b = im.bbox, NS = 'http://www.w3.org/2000/svg';
    const caja = document.createElement('span');
    caja.dataset.img = i; caja.contentEditable = 'false'; caja.className = 'img-pos';
    caja.style.width = imgW(p, im) * 100 + '%';
    caja.style.marginLeft = imgX(p, im) * 100 + '%';
    const svg = document.createElementNS(NS, 'svg'), img = document.createElementNS(NS, 'image');
    svg.setAttribute('viewBox', `${b.x} ${b.y} ${b.ancho} ${b.alto}`);
    svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', t('img_det'));
    img.setAttribute('href', `${API}/documents/${d.id}/pages/${p.n}/image?v=${p.img || 0}`);
    img.setAttribute('width', p.ancho); img.setAttribute('height', p.alto);
    svg.append(img); caja.append(svg);
    if (editable(d)) {
        caja.title = t('img_mou');
        caja.onpointerdown = e => arrastre(e, d, p, im, caja, 'mover');
        const asa = document.createElement('span');
        asa.className = 'img-asa'; asa.title = t('img_tam');
        asa.onpointerdown = e => arrastre(e, d, p, im, caja, 'tam');
        const barra = document.createElement('span');
        barra.className = 'img-bar';
        const boton = (txt, et, fn) => {
            const k = document.createElement('button');
            k.type = 'button'; k.textContent = txt; k.title = t(et); k.setAttribute('aria-label', t(et));
            k.onpointerdown = e => e.stopPropagation();
            k.onclick = e => { e.preventDefault(); histGuardar(p, 'cmd'); fn(); cambiaImg(d, p); };
            barra.append(k);
        };
        boton('↺', 'img_orig', () => { delete im.w; delete im.x; im.w = null; im.x = null; });
        boton('✕', 'img_del', () => { im.borrada = true; });
        caja.append(barra, asa);
    }
    return caja;
}
// Imágenes que el revisor quitó: se pueden recuperar.
function ImgsBorradas({ d, p }) {
    const n = (p.imgs || []).filter(x => x.borrada).length;
    if (!n || !editable(d)) return null;
    return html`<p className="doc-s tprev">${n} ${t('img_borr')} · <button type="button" className="btn"
        onClick=${() => { histGuardar(p, 'cmd'); p.imgs.forEach(x => { x.borrada = false; }); cambiaImg(d, p); }}>↺ ${t('img_rest')}</button></p>`;
}

function TextPane({ d, p }) {
    const ref = useRef(null);
    const ed = editable(d);
    useEffect(() => { buildText(ref.current, p); if (p.text || p.html) placeExtras(ref.current, d, p); }, []); // el padre usa key = doc+pàgina+versió
    return html`<div className="text" id="txt" ref=${ref} contentEditable=${ed ? 'true' : 'false'} spellCheck=${false}
        onInput=${e => onTextInput(d, p, ref.current, e.nativeEvent)}
        onClick=${e => { const w = e.target.closest('[data-wid]'); if (ed && w && !(w.dataset.wid in p.fixes)) openWarn(w, p); }}
        onKeyDown=${e => {
            const w = e.target.dataset && e.target.dataset.wid;
            if (ed && w && (e.key === 'Enter' || e.key === ' ') && !(w in p.fixes)) { e.preventDefault(); openWarn(e.target, p); return; }
            if (!ed) return;
            // Tab escribe un tabulador (espaciado) en vez de saltar el foco; Mayús+Tab sí sale.
            if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); document.execCommand('insertText', false, '\t'); return; }
            // Ctrl+B/I/U: se aplican aquí, no con el atajo del navegador, para que el cursor y el
            // desplazamiento no se muevan y el cambio quede en el historial de la página.
            const c = { b: 'bold', i: 'italic', u: 'underline' }[(e.key || '').toLowerCase()];
            if (c && (e.ctrlKey || e.metaKey) && !e.altKey) {
                e.preventDefault();
                const sel = getSelection(), r = sel.rangeCount ? sel.getRangeAt(0).cloneRange() : null;
                document.execCommand('styleWithCSS', false, true);
                document.execCommand(c);
                if (r) { sel.removeAllRanges(); sel.addRange(r); }
            }
        }}
        onMouseOver=${e => hoverWarn(e.target, p, d)} onMouseLeave=${() => { S.hlWant = null; setHl(null); }}
        onFocus=${e => hoverWarn(e.target, p, d)}></div>`;
}

// ---------- piezas comunes ----------
function Lang({ style }) {
    const set = l => { lang = l; document.documentElement.lang = l; up(); };
    return html`<div className="lang" role="group" aria-label="Idioma" style=${style}>
        ${['ca', 'es'].map(l => html`<button key=${l} type="button" className=${lang === l ? 'on' : ''} aria-pressed=${lang === l} onClick=${() => set(l)}>${l.toUpperCase()}</button>`)}
    </div>`;
}
const Logo = () => html`<div className="logo"><b>ICA<i>T</i></b><small>Il·lustre Col·legi de l'Advocacia de Tarragona</small></div>`;
const ROLS = { transcriptor: 'r_trans', revisor: 'r_rev', admin: 'r_admin' };
function Shell({ active, children }) {
    const u = S.user, full = `${u.nombre} ${u.apellidos}`.trim();
    const ini = full.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase();
    useEffect(() => { cpInit(); }, []); // la carpeta personal sigue trabajando en cualquier pantalla
    return html`<${Frag}>
    <header>
        <a href="#safata" className="logo-a" aria-label=${t('inici')}><${Logo} /></a>
        <nav aria-label="Principal">${[['safata', '#safata'], ['jg', '#jg'], ['arxiu', '#arxiu'], ['informes', '#informes']].map(([k, h]) =>
            html`<a key=${k} href=${h} className=${active === k ? 'on' : ''} aria-current=${active === k ? 'page' : undefined}>${t(k)}</a>`)}</nav>
        <${Lang} />
        <div className="user"><span><b>${full}</b><br />${u.roles.map(r => t(ROLS[r] || r)).join(' · ')}</span>
            <span className="avatar" title=${u.email} aria-hidden="true">${ini}</span>
            <button type="button" className="btn" onClick=${logout}>${t('sortir')}</button></div>
    </header>
    <main key=${active + location.hash.split('/')[0]}>${children}</main>
    <//>`;
}
const NoDoc = () => html`<${Shell} active="safata"><div className="card" style=${{ padding: '28px', textAlign: 'center' }}>
    <p>${t('no_doc')}</p><a className="btn pri" href="#safata">‹ ${t('safata')}</a></div><//>`;
const Empty = ({ msg }) => html`<div className="card" style=${{ padding: '28px', textAlign: 'center' }}><p className="doc-s">${msg}</p></div>`;
const chip = (cls, txt) => html`<span className=${'chip ' + cls}>${txt}</span>`;
function StatsKpis({ d }) {
    const s = d.stats;
    if (!s) return null;
    const n = d.total || 1;
    const k = [[d.total, 'st_total'], [s.total_time + ' s', 'st_time'], [(s.total_time / n).toFixed(2) + ' s', 'st_avg'],
        [s.total_time ? Math.round((3600 * d.total) / s.total_time) : '—', 'st_ph'], [s.total_chars, 'st_chars']];
    return html`<div className="kpis k5">${k.map(([v, l]) => html`<div key=${l} className="card kpi"><b>${v}</b><span>${t(l)}</span></div>`)}</div>`;
}
// Fragmento de ts_headline: solo se interpretan <b>…</b>; el resto se pinta como texto.
function Snippet({ s }) {
    if (!s) return null;
    return html`<div className="doc-s">…${s.split(/(<b>.*?<\/b>)/g).map((x, i) => (x.startsWith('<b>') ? html`<mark key=${i}>${x.slice(3, -4)}</mark>` : x))}…</div>`;
}

// ---------- login ----------
function Login() {
    const [email, setEmail] = useState('');
    const [pass, setPass] = useState('');
    const [err, setErr] = useState('');
    const [busy, setBusy] = useState(false);
    const submit = async e => {
        e.preventDefault(); setErr(''); setBusy(true);
        try {
            await sendJ('/user/login', 'POST', { email, password: pass });
            S.user = await getJ('/user/me');
            go('#safata'); up();
        } catch (x) { setErr(x.status === 401 ? t('login_err') : x.message); setBusy(false); }
    };
    return html`<div className="card login">
        <${Logo} />
        <h1 style=${{ margin: '28px 0 22px' }}>${t('login_t')}</h1>
        <form onSubmit=${submit}>
            <label className="fld">${t('correu')}<input type="email" value=${email} onChange=${e => setEmail(e.target.value)} required autoComplete="username" /></label>
            <label className="fld">${t('contrasenya')}<input type="password" value=${pass} onChange=${e => setPass(e.target.value)} required autoComplete="current-password" /></label>
            ${err && html`<div className="banner bad" role="alert">${err}</div>`}
            <button className="btn pri wide" type="submit" disabled=${busy}>${t('login_b')}</button>
        </form>
        <p className="banner ok" style=${{ marginTop: '22px' }}>🔒 ${t('local')}</p>
        <${Lang} style=${{ display: 'inline-flex', marginTop: '12px' }} />
    </div>`;
}
// ---------- carpeta personal en el equipo del usuario (File System Access API: Chrome/Edge) ----------
// Se elige una carpeta del PC y se crea <nombre>/ con sus subcarpetas. Mientras la app esté abierta,
// cada fichero que se deja en <nombre>/ se sube a la cola y pasa a en_cola; al acabar el OCR, el
// transcrito va a documentos_transcritos y el original a finalizados. Nada sale del PC salvo la subida.
// shortcut: solo trabaja con una pestaña de la app abierta; sin navegador, usar CARPETA_ENTRADA del servidor.
const CP = { dir: null, timer: null, busy: false, perm: '' };
const CP_SUBS = ['en_cola', 'documentos_transcritos', 'finalizados', 'rechazados'];
const cpOk = () => 'showDirectoryPicker' in window;
function idb(mode, fn) {
    return new Promise((res, rej) => {
        const o = indexedDB.open('icat', 1);
        o.onupgradeneeded = () => o.result.createObjectStore('kv');
        o.onerror = () => rej(o.error);
        o.onsuccess = () => { const tx = o.result.transaction('kv', mode), r = fn(tx.objectStore('kv')); tx.oncomplete = () => res(r.result); tx.onerror = () => rej(tx.error); };
    });
}
const kvGet = k => idb('readonly', st => st.get(k)).catch(() => null);
const kvSet = (k, v) => idb('readwrite', st => st.put(v, k)).catch(() => null);
const cpKey = k => `cp:${k}:${S.user && (S.user.id || S.user.email)}`;
const cpHas = (dir, n) => dir.getFileHandle(n).then(() => true, () => false);
async function cpLibre(dir, name) {
    let dest = name, n = 1;
    while (await cpHas(dir, dest)) dest = name.replace(/(\.[^.]*)?$/, ` (${n++})$1`);
    return dest;
}
async function cpWrite(dir, name, blob) {
    const dest = await cpLibre(dir, name), w = await (await dir.getFileHandle(dest, { create: true })).createWritable();
    await w.write(blob); await w.close();
    return dest;
}
// Copiar y borrar: move() de los handles locales no está en todos los Chromium.
async function cpMove(from, name, to) {
    const dest = await cpWrite(to, name, await (await from.getFileHandle(name)).getFile());
    await from.removeEntry(name);
    return dest;
}
async function cpSubs(d) { const o = {}; for (const k of CP_SUBS) o[k] = await d.getDirectoryHandle(k, { create: true }); return o; }
async function cpTick() {
    if (!CP.dir || CP.busy || CP.perm !== 'granted') return;
    CP.busy = true;
    try {
        const d = CP.dir, sub = await cpSubs(d), map = (await kvGet(cpKey('map'))) || {};
        const nuevos = [];
        for await (const [name, h] of d.entries()) if (h.kind === 'file' && !/^(~\$|\.)/.test(name)) nuevos.push(name);
        for (const name of nuevos) {
            const file = await (await d.getFileHandle(name)).getFile();
            if (Date.now() - file.lastModified < 5000) continue; // aún se está copiando
            if (!/\.(pdf|png|jpe?g)$/i.test(name) || file.size > MAX_MB * 1024 * 1024) { await cpMove(d, name, sub.rechazados); continue; }
            const fd = new FormData();
            fd.append('file', file); fd.append('modo', S.mode === 'double' ? 'doble' : 'simple');
            try {
                const r = await (await api('/transform/document', { method: 'POST', body: fd })).json();
                map[await cpMove(d, name, sub.en_cola)] = r.id;
                await kvSet(cpKey('map'), map);
                toast('✓ ' + name + ' · ' + t('q_added'));
                loadList(); // en la safata, sin esperar al siguiente refresco
            } catch (e) {
                if (e.status >= 500 || !e.status) throw e; // red o servidor caídos: se reintenta luego
                await cpMove(d, name, e.code === 'DOCUMENTO_DUPLICADO' ? sub.finalizados : sub.rechazados);
            }
        }
        const enCola = [];
        for await (const [name, h] of sub.en_cola.entries()) if (h.kind === 'file' && map[name]) enCola.push(name);
        for (const name of enCola) {
            const doc = await getJ(`/documents/${map[name]}`).catch(e => (e.status === 404 ? null : undefined));
            if (doc === undefined || (doc && RUNNING.includes(doc.estado))) continue;
            if (doc) {
                const pdf = await (await api(`/documents/${map[name]}/export/transcrito`, { method: 'POST' })).blob();
                await cpWrite(sub.documentos_transcritos, name.replace(/\.[^.]+$/, '') + '_trans.pdf', pdf);
            }
            await cpMove(sub.en_cola, name, sub.finalizados);
            delete map[name]; await kvSet(cpKey('map'), map);
        }
    } catch (e) { console.warn('carpeta personal', e); }
    finally { CP.busy = false; }
}
function cpStart() { if (!CP.timer) CP.timer = setInterval(cpTick, 10000); cpTick(); }
// Al entrar: recupera la carpeta guardada. El permiso de escritura caduca al cerrar el navegador
// y solo se puede volver a pedir con un clic (botón «Abrir carpeta personal»).
async function cpInit() {
    if (CP.dir || !cpOk() || !S.user) return;
    const dir = await kvGet(cpKey('dir'));
    if (!dir) return;
    CP.dir = dir; CP.perm = await dir.queryPermission({ mode: 'readwrite' }).catch(() => 'denied');
    if (CP.perm === 'granted') cpStart();
    up();
}
async function cpCrear(nombre) {
    // Chrome no deja elegir el Escritorio ni la carpeta de usuario enteros («archivos del sistema»):
    // se elige o crea una carpeta dentro. Si ya se llama como la personal, se usa tal cual.
    const base = await showDirectoryPicker({ id: 'icat-entrada', mode: 'readwrite', startIn: 'desktop' });
    const dir = base.name.toLowerCase() === nombre.toLowerCase() ? base : await base.getDirectoryHandle(nombre, { create: true });
    await cpSubs(dir);
    await kvSet(cpKey('dir'), dir);
    // El navegador no da la ruta completa: se guarda lo que se conoce (carpeta elegida y la creada).
    await kvSet(cpKey('ruta'), '…\\' + (dir === base ? base.name : base.name + '\\' + dir.name));
    CP.dir = dir; CP.perm = 'granted'; cpStart();
    return dir.name;
}
async function cpInfo() {
    if (CP.perm !== 'granted') CP.perm = await CP.dir.requestPermission({ mode: 'readwrite' });
    if (CP.perm !== 'granted') throw new Error(t('cp_perm'));
    cpStart();
    const names = async h => { const o = []; for await (const [n, x] of h.entries()) if (x.kind === 'file') o.push(n); return o.sort(); };
    const sub = await cpSubs(CP.dir), c = { nombre: CP.dir.name, ruta: (await kvGet(cpKey('ruta'))) || '…\\' + CP.dir.name, nuevos: await names(CP.dir) };
    for (const k of CP_SUBS) c[k] = await names(sub[k]);
    return c;
}
// Abre un fichero de la carpeta personal en otra pestaña (el visor del navegador muestra PDF e imágenes).
async function cpVer(k, name) {
    const w = open('', '_blank'); // se abre ya, dentro del clic, o el bloqueador de ventanas lo corta
    if (!w) return fail(new Error(t('cp_perm')));
    try {
        const dir = k === 'nuevos' ? CP.dir : (await cpSubs(CP.dir))[k];
        const f = await (await dir.getFileHandle(name)).getFile();
        w.location = URL.createObjectURL(f);
    } catch (e) { w.close(); fail(e); }
}
const loadCarpeta = () => cpInfo().then(c => { S.cp = { carpeta: c }; up(); }, e => { S.modal = null; fail(e); });

// ---------- safata / arxiu ----------
const EST = { pendiente: ['n', 'e_pend'], ocr_procesando: ['n', 'transcrivint'], ocr_completado: ['ok', 'transcrit'], anonimizando: ['n', 'e_anon'],
    en_revision: ['w', 'anonimitzar'], eliminado: ['n', 'e_elim'], aprobado: ['ok', 'e_aprov'], rechazado: ['bad', 'e_rebut'], exportado: ['ok', 'exportat'] };
function rowOf(d) {
    const [cls, k] = EST[d.estado] || ['n', d.estado];
    const st = d._err === 'CANCELADO' ? ['n', t('q_cancelat')] : d._err ? ['bad', '✕ ' + t('q_error')] : d.estado === 'pendiente' ? ['n', t('q_cua') + (d.queue_position ? ` (${t('q_pos')} ${d.queue_position})` : '')]
        : d.estado === 'ocr_procesando' ? ['n', `${t('transcrivint')} ${d.pages_done || 0}/${d.num_paginas || '…'}`] : [cls, t(k)];
    const q = d.paginas_ilegibles > 0 ? ['bad', `✕ ${d.paginas_ilegibles} ${t('tornar')}`]
        : d.paginas_revisar > 0 ? ['w', `! ${d.paginas_revisar} ${t('revisar')}`] : ['ok', '✓ ' + t('fiable')];
    return { id: d.id, title: d.nombre_original, frag: d.fragmento, p: d.num_paginas ?? '…', st, q, r: hhmm(d.creado_en), raw: d,
        open: d.estado === 'anonimizando' || d._err ? null : RUNNING.includes(d.estado) ? () => openRunning(d) : () => openDoc(d) };
}
// Filtros en el cliente sobre la lista ya cargada (≤100): estado, quién lo subió y modo de transcripción.
const filtra = list => list.filter(d => (!S.f.estado || d.estado === S.f.estado) && (!S.f.per || d.subido_por === S.f.per)
    && (!S.f.modo || d.modo_ocr === S.f.modo));
function Filters({ list, estados }) {
    const set = (k, v) => { S.f = { ...S.f, [k]: v }; S.sel = new Set(); up(); };
    const pers = [...new Set(list.map(d => d.subido_por).filter(Boolean))].sort();
    const sel = (k, label, opts) => html`<select className="search fsel" aria-label=${label} value=${S.f[k]} onChange=${e => set(k, e.target.value)}>
        <option value="">${label}: ${t('tots')}</option>${opts.map(([v, l]) => html`<option key=${v} value=${v}>${l}</option>`)}</select>`;
    return html`<div className="row wrap" style=${{ marginBottom: '12px' }}>
        ${estados && sel('estado', t('th_estat'), Object.keys(EST).filter(e => list.some(d => d.estado === e)).map(e => [e, t(EST[e][1])]))}
        ${sel('per', t('pujat_per'), pers.map(p => [p, p]))}
        ${sel('modo', t('mode_l'), [['doble', t('m_double')], ['simple', t('m_single')]])}
        ${(S.f.estado || S.f.per || S.f.modo) && html`<button type="button" className="btn" onClick=${() => { S.f = { estado: '', per: '', modo: '' }; S.sel = new Set(); up(); }}>✕ ${t('netejar')}</button>`}
    </div>`;
}
async function downloadZip(tipo) {
    try {
        const r = await api('/documents/export/zip', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ids: [...S.sel], tipo }) });
        download(await r.blob(), `documentos_${tipo}.zip`);
        const om = Number(r.headers.get('X-Omitidos') || 0);
        toast(om ? `✓ ZIP · ${om} ${t('zip_omesos')}` : '✓ ZIP');
    } catch (e) { fail(e); }
}
function ZipBar({ rows, anon }) {
    const all = rows.length > 0 && rows.every(d => S.sel.has(d.id));
    return html`<div className="row wrap" style=${{ marginBottom: '8px' }}>
        <label className="cat"><input type="checkbox" checked=${all} onChange=${() => { S.sel = all ? new Set() : new Set(rows.map(d => d.id)); up(); }} /> ${t('sel_tots')} (${S.sel.size})</label>
        <span className="sp"></span>
        <button type="button" className="btn" disabled=${!S.sel.size} onClick=${() => downloadZip('trans')}>⬇ ZIP ${t('exp_transcrit')}</button>
        ${anon && html`<button type="button" className="btn pri" disabled=${!S.sel.size} onClick=${() => downloadZip('anon')}>⬇ ZIP ${t('zip_anon')}</button>`}
    </div>`;
}
const toggleSel = id => { const s = new Set(S.sel); s.has(id) ? s.delete(id) : s.add(id); S.sel = s; up(); };
function Rows({ rows, head }) {
    const admin = !!(S.user && S.user.roles.includes('admin'));
    return html`<div className="card"><table>
        ${head && html`<thead><tr><th></th><th></th><th>${t('th_doc')}</th><th>${t('th_pag')}</th><th>${t('th_estat')}</th><th>${t('th_q')}</th><th>${t('th_reb')}</th></tr></thead>`}
        <tbody>${rows.map(d => html`<tr key=${d.id} className=${d.open ? 'click' : ''} tabIndex=${d.open ? 0 : undefined}
                onClick=${d.open || undefined} onKeyDown=${e => { if (d.open && e.key === 'Enter') d.open(); }}>
                <td style=${{ width: '44px' }} onClick=${e => e.stopPropagation()}><input type="checkbox" className="rsel" aria-label=${d.title}
                    checked=${S.sel.has(d.id)} onChange=${() => toggleSel(d.id)} /></td>
                <td style=${{ width: '44px' }}><div className="tile" style=${{ minHeight: 0, padding: '4px', width: '30px' }}><div className="pg" style=${{ margin: 0, height: '28px', width: '20px' }}></div></div></td>
                <td><div className="doc-t">${d.title}</div><div className="mob">${chip(d.st[0], d.st[1])}</div>${d.raw.subido_por && html`<div className="doc-s">${t('pujat_per')} ${d.raw.subido_por}</div>`}
                    ${d.raw.modo_ocr && html`<div className="doc-s">${d.raw.modo_ocr === 'doble' ? '⧉ ' + t('m_double') : '▢ ' + t('m_single')}</div>`}<${Snippet} s=${d.frag} />
                    ${!RUNNING.includes(d.raw.estado) && !d.raw._err && html`<button type="button" className="btn" style=${{ marginTop: '4px' }}
                        onClick=${e => { e.stopPropagation(); exportTranscrit(d.id, d.title); }}>⬇ ${t('exp_transcrit')}</button>`}
                    ${admin && html`<button type="button" className="btn" style=${{ marginTop: '4px', marginLeft: '6px' }}
                        onClick=${e => { e.stopPropagation(); borrarDoc(d.raw); }}>🗑 ${t('b_del')}</button>`}</td><td>${d.p}</td>
                <td>${chip(d.st[0], d.st[1])}<${QueueInfo} d=${d.raw} /></td><td>${RUNNING.includes(d.raw.estado) ? '' : chip(d.q[0], d.q[1])}</td><td>${d.r}</td></tr>`)}</tbody></table></div>`;
}
// Progreso, cancelar y reintentar de los documentos de la cola (dentro de una fila clicable: no propagar el clic).
// Textos de error del backend que tienen traducción; el resto se muestra tal cual.
const errText = e => (e === 'CANCELADO' ? t('q_cancelat') : /^Transcripción interrumpida/.test(e) ? t('q_interr') : e);
function QueueInfo({ d, wide }) {
    if (!d || !RUNNING.includes(d.estado)) return null;
    const stop = e => e.stopPropagation();
    const cancel = async e => { stop(e); try { await sendJ(`/documents/${d.id}/cancel`, 'POST'); toast(t('q_cancelat')); } catch (x) { fail(x); } loadList(); };
    if (d._err) {
        return html`<div className="doc-s">${errText(d._err)} <button type="button" className="btn" onClick=${e => { stop(e); retryDoc(d); }}>↻ ${t('q_retry')}</button></div>`;
    }
    return html`<div className="row" style=${{ gap: '6px', marginTop: '4px' }}>
        ${d.estado === 'ocr_procesando' && html`<progress className=${wide ? 'qbar' : ''} max=${d.num_paginas || 1} value=${d.pages_done || 0} aria-label=${t('transcrivint')}></progress>`}
        ${d.estado === 'pendiente' && html`<button type="button" className="btn" onClick=${cancel}>${t('cancel')}</button>`}
    </div>`;
}
let searchTimer = null;
function Search({ reload }) {
    return html`<input className="search" value=${S.q} placeholder=${t('cerca')} aria-label=${t('cerca')}
        onChange=${e => { S.q = e.target.value; up(); clearTimeout(searchTimer); searchTimer = setTimeout(reload, 350); }} />`;
}
// Cola de OCR bajo el desplegable: lo que espera o se está transcribiendo, con páginas, tiempo y progreso.
const fmtDur = s => s < 60 ? `${s} s` : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
// Segundos transcurridos mostrados: el valor del servidor manda; entre peticiones avanza solo,
// un segundo por segundo, sin adelantarse nunca a lo que ya sabemos.
const segMostrados = d => d.elapsed == null ? null
    : d.elapsed + Math.max(0, Math.floor((Date.now() - (d.elapsedAt || Date.now())) / 1000));
// Cuándo se terminó la última página: la ETA resta lo que lleva la página en curso.
// `prev` conserva la marca al recrear la lista de la safata en cada sondeo (si no, la ETA saltaba).
function marcaPaginas(d, done, prev) {
    if (prev && prev.pages_done === done && prev.pagesAt) {
        d.pages_done = done;
        d.pagesAt = prev.pagesAt;
    } else if (d.pagesAt === undefined || d.pages_done !== done) {
        // La lista ya trae `pages_done`: sin `pagesAt` la ETA no descuenta la página en curso.
        d.pages_done = done;
        d.pagesAt = Date.now();
    }
}
// ETA: media de las páginas ya hechas (80 %) + la última (20 %), por las que quedan, menos los
// segundos que ya lleva la página en curso (si no, entre página y página la ETA se queda quieta).
// En doble lectura `tiempo` ya suma las dos pasadas, así que no hace falta duplicar.
// En la primera página sin media de referencia devuelve null (la interfaz muestra ~).
function etaSeg(d) {
    const total = d.num_paginas || 0, done = d.pages_done || 0, rest = total - done;
    if (d.estado !== 'ocr_procesando' || rest <= 0 || total <= 0) return null;
    const avg = d.avg_page || (done > 0 && d.elapsed != null ? d.elapsed / done : 0);
    if (!(avg > 0)) return null;
    const last = d.last_page ?? avg;
    const enCurso = done <= 0
        ? (d.elapsed != null ? segMostrados(d) : (d.pagesAt ? (Date.now() - d.pagesAt) / 1000 : 0))
        : (d.pagesAt ? (Date.now() - d.pagesAt) / 1000 : 0);
    return Math.max(0, Math.round((avg * 0.8 + last * 0.2) * rest - enCurso));
}
const etaTxt = eta => eta != null ? `~${fmtDur(eta)}` : '~';
function Queue({ docs }) {
    const rows = docs.filter(d => RUNNING.includes(d.estado))
        .sort((a, b) => (a.estado === 'ocr_procesando' ? -1 : b.estado === 'ocr_procesando' ? 1 : 0)
            || (a.queue_position || 99) - (b.queue_position || 99));
    // El tiempo se repinta cada segundo sin esperar al sondeo; en cuanto llega una respuesta,
    // `segMostrados` vuelve a partir del valor del servidor.
    const [, setTick] = useState(0);
    useEffect(() => {
        if (!rows.length) return;
        const iv = setInterval(() => setTick(n => n + 1), 1000);
        return () => clearInterval(iv);
    }, [rows.length]);
    if (!rows.length) return null;
    return html`<div className="card" style=${{ marginBottom: '12px' }}>
        <div className="box-h">${t('q_t')} · ${rows.length}</div>
        ${rows.map(d => {
            const total = d.num_paginas || 0, done = d.pages_done || 0;
            const pct = total ? Math.min(100, Math.round(done / total * 100)) : null;
            const el = d.estado === 'ocr_procesando' ? segMostrados(d) : null;
            const eta = etaSeg(d);
            const info = d.estado === 'pendiente'
                ? `${t('q_cua')}${d.queue_position ? ` (${t('q_pos')} ${d.queue_position})` : ''} · ${d.num_paginas ?? '…'} ${t('q_pages')}`
                : [`${t('q_pages')} ${done}/${total || '…'}`, pct != null && `${pct} %`,
                    el != null && `${t('q_elapsed')} ${fmtDur(el)}`,
                    d.estado === 'ocr_procesando' && `${t('q_eta')} ${etaTxt(eta)}`].filter(Boolean).join(' · ');
            return html`<div key=${d.id} className="row click" tabIndex="0" style=${{ padding: '8px 16px', alignItems: 'center' }}
                onClick=${() => openRunning(d)} onKeyDown=${e => { if (e.key === 'Enter') openRunning(d); }}>
                <div className="sp"><div className="doc-t">${d.nombre_original}</div>
                    <div className="doc-s">${info}</div></div>
                <${QueueInfo} d=${d} wide=${true} />
            </div>`;
        })}
    </div>`;
}
// Carpeta personal: si ya existe, el botón de la safata la abre en vez de crearla.
function Safata() {
    useEffect(() => {
        loadList();
        // Refresco continuo: también entran documentos sin subirlos aquí (carpeta personal, SharePoint,
        // otra pestaña). 3 s si hay algo en marcha; 5 s si no. Con la pestaña oculta no se pide nada.
        let n = 0;
        const iv = setInterval(() => {
            if (document.hidden) return;
            const busy = S.docs.some(d => RUNNING.includes(d.estado) && !d._err);
            if (++n % (busy ? 3 : 5) === 0) loadList();
        }, 1000);
        return () => clearInterval(iv);
    }, []);
    const pick = () => document.getElementById('pdfFile').click();
    const upload = fl => { const files = [...fl]; if (files.length > 1) queueUploads(files); else startUpload(files[0]); };
    const today = new Date().toDateString(), sum = k => S.docs.reduce((a, d) => a + (Number(d[k]) || 0), 0);
    const drag = {
        onDragEnter: e => { e.preventDefault(); e.currentTarget.classList.add('over'); },
        onDragOver: e => { e.preventDefault(); e.currentTarget.classList.add('over'); },
        onDragLeave: e => e.currentTarget.classList.remove('over'),
        onDrop: e => { e.preventDefault(); e.currentTarget.classList.remove('over'); upload(e.dataTransfer.files); },
    };
    return html`<${Shell} active="safata">
        <div className="row" style=${{ alignItems: 'flex-start' }}><div className="sp"><h1>${t('safata_t')}</h1><p className="sub">${t('safata_s')} ${t('local')}</p></div>
            ${!cpOk() ? html`<button type="button" className="btn" disabled title=${t('cp_nosup')}>＋ ${t('cp_btn')}</button>`
                : CP.dir
                ? html`<button type="button" className="btn" onClick=${() => { S.cp = null; S.modal = { type: 'micarpeta' }; loadCarpeta(); up(); }}>▤ ${t('cp_abrir')}</button>`
                : html`<button type="button" className="btn" onClick=${() => { S.modal = { type: 'carpeta', text: [S.user && S.user.nombre, S.user && S.user.apellidos].filter(Boolean).join(' ') }; up(); }}>＋ ${t('cp_btn')}</button>`}</div>
        <div className="kpis">
            <div className="card kpi"><b>${S.docs.filter(d => new Date(d.creado_en).toDateString() === today).length}</b><span>${t('k1')}</span></div>
            <div className="card kpi"><b>${sum('num_paginas')}</b><span>${t('k2')}</span></div>
            <div className="card kpi"><b style=${{ color: 'var(--w)' }}>${sum('paginas_revisar')}</b><span>${t('k3')}</span></div>
            <div className="card kpi"><b style=${{ color: 'var(--p)' }}>${sum('paginas_ilegibles')}</b><span>${t('k4')}</span></div>
        </div>
        <div className="mselect" role="radiogroup" aria-label=${t('mode_l')}>
            ${['single', 'double'].map(m => html`<label key=${m} className=${'mopt' + (S.mode === m ? ' on' : '')}>
                <input type="radio" name="mode" value=${m} checked=${S.mode === m} onChange=${() => { S.mode = m; up(); }} />
                ${t('m_' + m)}${m === 'double' ? ' · ' + t('m_double_n') : ''}</label>`)}
        </div>
        <button type="button" className="drop" onClick=${pick} ...${drag}><b>${t('drop')}</b> ${t('drop2')} · ${t('max50')}</button>
        <input type="file" id="pdfFile" accept=".pdf,application/pdf,image/png,image/jpeg" multiple hidden onChange=${e => { upload(e.target.files); e.target.value = ''; }} />
        <${Queue} docs=${S.docs} />
        <div className="row" style=${{ marginBottom: '12px' }}><${Search} reload=${loadList} /><button type="button" className="btn pri" onClick=${pick}>＋ ${t('nou')}</button></div>
        ${S.rej.length > 0 && html`<div className="banner bad row" role="alert"><div className="sp">${S.rej.map((m, i) => html`<div key=${i}>✕ ${m}</div>`)}</div>
            <button type="button" className="btn" onClick=${() => { S.rej = []; up(); }}>${t('tancar')}</button></div>`}
        <${Filters} list=${S.docs} estados=${true} />
        ${(() => { const rows = filtra(S.docs); return rows.length ? html`<${ZipBar} rows=${rows} anon=${true} /><${Rows} rows=${rows.map(rowOf)} head=${true} />`
            : html`<${Empty} msg=${S.q || S.f.estado || S.f.per || S.f.modo ? t('sense_res') : t('buida')} />`; })()}
    <//>`;
}
function Arxiu() {
    useEffect(() => { loadArxiu(); }, []);
    return html`<${Shell} active="arxiu">
        <h1>${t('arxiu_t')}</h1><p className="sub">${t('arxiu_s')}</p>
        <div style=${{ marginBottom: '12px' }}><${Search} reload=${loadArxiu} /></div>
        <${Filters} list=${S.arxiu} />
        ${(() => { const rows = filtra(S.arxiu); return rows.length ? html`<${ZipBar} rows=${rows} anon=${true} /><${Rows} rows=${rows.map(d => ({ ...rowOf(d), r: hhmm(d.exportado_en), open: () => exportDoc(d.id, d.nombre_original) }))} head=${true} />`
            : html`<${Empty} msg=${S.q || S.f.per || S.f.modo ? t('sense_res') : t('arxiu_buit')} />`; })()}
    <//>`;
}

// ---------- processant ----------
function tileBody(p) {
    if (!p || p.status === 'q') return t('cua');
    if (p.status === 'run') return html`<span><span className="spin" aria-hidden="true"></span> ${t('ocr')}…</span>`;
    const s = pstate(p);
    return s === 'bad' ? chip('bad', '✕ ' + t('tornar')) : s === 'w' ? chip('w', '! ' + t('revisar_n')) : s === 'v' ? chip('ok', '✓ ' + t('validat')) : chip('ok', '✓ ' + t('fiable'));
}
function Processant() {
    const d = S.curDoc;
    useEffect(() => {
        if (!S.docs.length) loadList();
        // La cola de al lado (otros documentos) también avanza: se refresca igual que en la safata.
        const iv = setInterval(() => { if (!document.hidden) loadList(); }, 5000);
        return () => clearInterval(iv);
    }, []);
    // Reloj propio para el tiempo transcurrido y la ETA: avanzan cada segundo aunque el sondeo vaya a 2 s.
    const [, setTick] = useState(0);
    useEffect(() => {
        if (!d || !RUNNING.includes(d.estado)) return;
        const iv = setInterval(() => setTick(n => n + 1), 1000);
        return () => clearInterval(iv);
    }, [d && d.estado]);
    if (!d) return html`<${NoDoc} />`;
    const pg = docPages(d), done = pg.filter(p => p.status === 'done').length;
    const sts = pg.map(p => [p.n, pstate(p)]);
    const ok = sts.filter(([, s]) => ['ok', 'v'].includes(s)).length, w = sts.filter(([, s]) => s === 'w').map(([n]) => n), bad = sts.filter(([, s]) => s === 'bad').map(([n]) => n);
    // Tiempos del documento en curso, los mismos que en la cola de al lado.
    const el = RUNNING.includes(d.estado) ? segMostrados(d) : null, eta = etaSeg({ ...d, pages_done: done });
    const info = [`${t('q_pages')} ${done}/${d.total || '…'}`, d.total && `${Math.round(done / d.total * 100)} %`,
        el != null && `${t('q_elapsed')} ${fmtDur(el)}`,
        d.estado === 'ocr_procesando' && `${t('q_eta')} ${etaTxt(eta)}`]
        .filter(Boolean).join(' · ');
    return html`<${Shell} active="safata">
        <h1 aria-live="polite">${d.error && !d.total ? d.name : d.done ? `${t('proc_fi')} · ${d.name}` : `${t('proc_t')} ${done}/${d.total || '…'} · ${d.name}`}</h1>
        <p className="sub">${t(d.mode === 'double' ? 'm_double' : 'm_single')} · ${t('proc_s2')}${done > 0 && !d.done ? ' · ' + t('proc_pages') : ''}</p>
        ${d.error && html`<div className="banner bad row"><div className="sp">Error: ${d.error}</div>
            ${d.id && html`<button type="button" className="btn" onClick=${() => retryDoc(d)}>↻ ${t('q_retry')}</button>`}</div>`}
        <${Queue} docs=${S.docs.filter(x => x.id !== d.id)} />
        ${!(d.error && !d.total) && html`<div className="card">
            <div className="tool doc-s">${info}</div>
            <div className="tiles">
                ${d.total === 0 && !d.done && html`<div className="tile run"><div className="pg"></div><span className="spin" aria-hidden="true"></span> …</div>`}
                ${range(d.total).map(n => {
                    const p = d.pages[n], listo = p && p.status === 'done';
                    const cls = 'tile' + (p && p.status === 'run' ? ' run' : '') + (listo ? ' done' : '');
                    const cuerpo = html`<div className="pg"></div>${t('pag')} ${n}<br />${tileBody(p)}`;
                    // Las páginas ya transcritas se abren en revisión aunque el resto siga en el OCR.
                    return listo
                        ? html`<a key=${n} href="#revisio" className=${cls} title=${t('obrir')} style=${{ textDecoration: 'none', color: 'inherit' }} onClick=${() => setCur(n)}>${cuerpo}</a>`
                        : html`<div key=${n} className=${cls}>${cuerpo}</div>`;
                })}
            </div></div>`}
        ${d.error && !d.total && html`<a className="btn" href="#safata">${t('tornar_safata')}</a>`}
        ${d.done && !(d.error && !d.total) && html`<div className="card" style=${{ marginTop: '16px', padding: '16px 18px' }}>
            <div className="row wrap">
                ${chip('ok', `✓ ${ok} ${t('sum_ok')}`)}
                ${w.length > 0 && chip('w', `! ${w.length} ${t('sum_w')} (${t('pag')} ${w.join(', ')})`)}
                ${bad.length > 0 && chip('bad', `✕ ${bad.length} ${t('sum_bad2')} (${t('pag')} ${bad.join(', ')})`)}
                <span className="sp"></span>
                <a className="btn" href="#safata">${t('tornar_safata')}</a>
                ${d.total > 0 && !d.error && html`<a className="btn pri" href="#revisio" onClick=${() => { S.cur = nextAttention(d, d.total) || 1; }}>${t('obrir')} →</a>`}
            </div>
            <${StatsKpis} d=${d} />
        </div>`}
    <//>`;
}

// ---------- revisió ----------
function setCur(n) { S.cur = n; S.hl = null; S.pop = null; up(); }
// Imagen de página: al cambiar de página no se queda la anterior a la vista; se muestra un
// spinner hasta que la nueva carga (y un aviso si falla).
function PageImg({ src, alt, ratio, onLoad }) {
    const [cargada, setCargada] = useState('');
    const [fallo, setFallo] = useState('');
    const lista = cargada === src, error = fallo === src;
    return html`<${Frag}>
        <img key=${src} src=${src} alt=${lista ? alt : ''} className=${lista ? '' : 'img-oculta'}
            onLoad=${e => { setCargada(src); onLoad?.(e); }} onError=${() => setFallo(src)} />
        ${!lista && html`<div className="imgload" style=${ratio ? { aspectRatio: ratio } : null}
            role="status" aria-label=${error ? t('img_load_err') : t('carregant')}>
            ${error ? html`<span className="doc-s">${t('img_load_err')}</span>` : html`<span className="spin" aria-hidden="true"></span>`}
        </div>`}
    <//>`;
}
function Revisio() {
    const d = S.curDoc;
    const [nat, setNat] = useState(null); // tamaño real del PNG: las cajas vienen en píxeles
    // La miniatura actual siempre a la vista (con 20+ páginas la columna no cabe entera).
    useEffect(() => { const el = document.querySelector('.thumbs .thumb.on'); if (el) el.scrollIntoView({ block: 'nearest' }); }, [S.cur, S.curDoc && S.curDoc.id]);
    useEffect(() => { const d = S.curDoc; if (d && d.id && d.pages) [S.cur, S.cur + 1].forEach(k => prefetchBoxes(d, d.pages[k])); });
    // Esc sale de pantalla completa sin pasar por el botón: hay que repintar el estado.
    useEffect(() => {
        const on = () => up();
        document.addEventListener('fullscreenchange', on);
        return () => document.removeEventListener('fullscreenchange', on);
    }, []);
    if (!d || !d.total || !d.id) return html`<${NoDoc} />`;
    const n = Math.min(S.cur, d.total), p = d.pages[n] || newPage(n), st = pstate(p), pend = pending(p);
    const totalW = docPages(d).reduce((a, x) => a + pending(x).length, 0), allDone = docAllDone(d);
    const hl = S.hl, done = p.status === 'done', ed = editable(d);
    const box = hl && hl.ancho && nat && {
        left: (hl.x / nat[0]) * 100 + '%', top: (hl.y / nat[1]) * 100 + '%', width: (hl.ancho / nat[0]) * 100 + '%', height: (hl.alto / nat[1]) * 100 + '%',
    };
    const validate = async () => {
        clearTimeout(saveTimers[n]);
        try {
            await sendJ(`/documents/${d.id}/pages/${n}`, 'PATCH', { ...pageBody(p), validada: true });
            p.validated = true;
            toast('✓ ' + t('validat'));
            const sig = nextAttention(d, n);  // en proceso, no saltar a una página que aún no está transcrita
            setCur(sig && (d.pages[sig] || {}).status === 'done' ? sig : n);
        } catch (e) { fail(e); }
    };
    const thumbKey = (e, k) => {
        if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
        e.preventDefault();
        const m = k + (e.key === 'ArrowDown' ? 1 : -1);
        if (m >= 1 && m <= d.total) { setCur(m); setTimeout(() => { const b = document.querySelector(`[data-p="${m}"]`); if (b) b.focus(); }); }
    };
    const dot = s => (s === 'esc' ? 'bad' : s);
    // Zoom del original: 50–300 % en pasos de 25; 100 % = ancho de la columna.
    const zoom = z => { S.zoom = Math.min(3, Math.max(0.5, Math.round(z * 100) / 100)); up(); };
    // Zoom del editor: igual que el del original, pero escala la hoja y el texto (como en Word).
    const setZoomTxt = z => { S.zoomTxt = Math.min(3, Math.max(0.5, Math.round(z * 100) / 100)); up(); };
    // Barra separadora original/editor: el original se queda entre el 25 % y el 80 % del ancho.
    const setSplit = v => { S.revSplit = Math.min(0.8, Math.max(0.25, Math.round(v * 100) / 100)); up(); };
    const splitKey = e => {
        const paso = e.key === 'ArrowLeft' ? -0.05 : e.key === 'ArrowRight' ? 0.05 : 0;
        if (!paso) return;
        e.preventDefault(); setSplit(S.revSplit + paso);
    };
    const startSplit = e => {
        e.preventDefault();
        const rev = e.currentTarget.parentElement;
        const scan = rev.querySelector('.scan'), rtxt = rev.querySelector('.rtxt');
        if (!scan || !rtxt) return;
        const x0 = e.clientX, ini = scan.getBoundingClientRect().width;
        const total = ini + rtxt.getBoundingClientRect().width;
        const mover = ev => setSplit((ini + ev.clientX - x0) / total);
        const fin = () => { window.removeEventListener('pointermove', mover); window.removeEventListener('pointerup', fin); window.removeEventListener('pointercancel', fin); };
        window.addEventListener('pointermove', mover);
        window.addEventListener('pointerup', fin);
        window.addEventListener('pointercancel', fin);
    };
    // Pantalla completa del original (el navegador exige un clic; si falla, se queda igual).
    const full = document.fullscreenElement && document.fullscreenElement.classList.contains('scan');
    const toggleFull = e => {
        const el = e.currentTarget.closest('.scan');
        const p = document.fullscreenElement ? document.exitFullscreen?.() : el && el.requestFullscreen?.();
        if (p && p.catch) p.catch(() => {});
    };
    return html`<${Shell} active="safata">
        <div className="card row wrap" style=${{ padding: '10px 14px', marginBottom: '12px' }}>
            <a href="#safata" className="btn">‹ ${t('safata')}</a><b>${d.name}</b><span>(${t('pag')} ${n} ${t('de')} ${d.total})</span>
            <button type="button" className="btn" disabled=${n >= d.total}
                onClick=${() => setCur(Math.min(d.total, n + 1))}>${t('next_pag')} →</button>
            ${RUNNING.includes(d.estado) && html`<a href="#processant" className="btn">${t('proc_t')} →</a>`}
            ${totalW > 0 && chip('w', `! ${t('revisar_n')}: ${totalW} ${t('avisos')}`)}
            <span className="sp"></span>
            <button type="button" className="btn" disabled=${!done || !ed} onClick=${() => reOcr(d, n)}>↻ ${t('retranscriure')}</button>
            ${!ed && html`<a className="btn" href="#anonimitzar">${t('an_t')} →</a>`}
            ${st === 'bad'
                ? html`<button type="button" className="btn pri" disabled=${!ed} onClick=${() => { S.modal = { type: 'esc', d, n }; up(); }}>${t('marcar_esc')}</button>`
                : html`<button type="button" className="btn pri" disabled=${!ed || !done || pend.length > 0 || st === 'v' || st === 'esc'} title=${pend.length ? t('resol') : undefined} onClick=${validate}>✓ ${st === 'v' ? t('validat') : t('validar')}</button>`}
        </div>
        ${!ed && html`<div className="banner w">${t('no_edit')}</div>`}
        ${allDone && html`<div className="banner ok row">✓ ${t('doc_ok')}<span className="sp"></span>
            <a className="btn" href="#safata">${t('nova')}</a><a className="btn" href="#jg" onClick=${() => { S.jgId = d.id; S.jg = null; }}>${t('comprovar')} →</a>
            <a className="btn pri" href="#anonimitzar">${t('an_t')} →</a></div>`}
        <div className=${'rev' + (S.thumbs ? '' : ' nothumbs')} style=${{ '--a': S.revSplit + 'fr', '--b': (1 - S.revSplit) + 'fr' }}>
            <div className=${'thumbs-wrap' + (S.thumbs ? '' : ' off')}>
                <button type="button" className="thumbs-tab" aria-expanded=${S.thumbs} aria-controls="rev-thumbs"
                    aria-label=${t(S.thumbs ? 'th_hide' : 'th_show')} title=${t(S.thumbs ? 'th_hide' : 'th_show')}
                    onClick=${() => { S.thumbs = !S.thumbs; up(); }}>${S.thumbs ? '◀' : '▶'}</button>
                <div className="card thumbs" id="rev-thumbs" role="list" aria-label=${t('th_pag')}>
                    <div className="thumbs-h">${d.total} ${t('pag')} · ${docPages(d).filter(x => x.status === 'done').length} ${t('th_fetes')}</div>
                    ${range(d.total).map(k => { const s = pstate(d.pages[k]); return html`<button key=${k} type="button" data-p=${k} className=${'thumb' + (k === n ? ' on' : '')} aria-current=${k === n ? 'page' : undefined}
                        onClick=${() => setCur(k)} onKeyDown=${e => thumbKey(e, k)}><span className=${'dot ' + dot(s)}></span>${t('pag')} ${k}${s === 'v' ? ' ✓' : ''}</button>`; })}
                </div>
            </div>
            <div className="scan card">
                <div className="zbar">
                    <button type="button" aria-label=${t('zoom_out')} title=${t('zoom_out')} onClick=${() => zoom(S.zoom - 0.25)}>−</button>
                    <button type="button" className="doc-s pct" aria-label=${t('zoom_fit')} title=${t('zoom_fit')} onClick=${() => zoom(1)}>${Math.round(S.zoom * 100)}%</button>
                    <button type="button" aria-label=${t('zoom_in')} title=${t('zoom_in')} onClick=${() => zoom(S.zoom + 0.25)}>+</button>
                    <button type="button" aria-pressed=${!!full} aria-label=${t(full ? 'full_off' : 'full_on')} title=${t(full ? 'full_off' : 'full_on')} onClick=${toggleFull}>⤢</button>
                </div>
                <div className=${'pimg' + (hl === 'none' ? ' outline' : hl === 'wait' ? ' wait' : '') + (st === 'bad' ? ' ilegible' : '')}
                    style=${{ width: Math.round(S.zoom * 100) + '%', maxWidth: S.zoom > 1 ? 'none' : '100%' }}>
                    ${d.id && html`<${PageImg} src=${`${API}/documents/${d.id}/pages/${n}/image?v=${p.img || 0}`} alt=${`${t('pag')} ${n}`}
                        ratio=${p.ancho && p.alto ? `${p.ancho} / ${p.alto}` : null}
                        onLoad=${e => setNat([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />`}
                    ${box && html`<span className="hlbox" style=${box}></span>`}
                </div>
            </div>
            <div className="split" role="separator" aria-orientation="vertical" aria-label=${t('split_t')}
                aria-valuemin="25" aria-valuemax="80" aria-valuenow=${Math.round(S.revSplit * 100)}
                tabIndex="0" onPointerDown=${startSplit} onKeyDown=${splitKey}></div>
            <div className="card rtxt">
                <div className="tool"><b style=${{ color: 'var(--t)' }}>Text</b> · ${ed ? t('desat') : t('nomes_lect')}
                    ${done && p.quality !== 'bad' && html`<span className=${'chip ' + (p.diff ? (p.diff.some(x => x.diff) ? 'bad' : 'ok') : 'n')}>${p.diff ? `${t('dues_l')} · ${p.diff.filter(x => x.diff).length} ${t('difs')}` : t('una_l')}</span>`}
                    <span className="sp"></span>
                    ${done && html`<span className="zoom" role="group" aria-label=${t('zoom_ed_fit')}>
                        <button type="button" aria-label=${t('zoom_ed_out')} title=${t('zoom_ed_out')} onClick=${() => setZoomTxt(S.zoomTxt - 0.25)}>−</button>
                        <button type="button" className="pct" aria-label=${t('zoom_ed_fit')} title=${t('zoom_ed_fit')} onClick=${() => setZoomTxt(1)}>${Math.round(S.zoomTxt * 100)}%</button>
                        <button type="button" aria-label=${t('zoom_ed_in')} title=${t('zoom_ed_in')} onClick=${() => setZoomTxt(S.zoomTxt + 0.25)}>+</button>
                    </span>`}</div>
                ${!done ? html`<div style=${{ padding: '20px' }} className="doc-s">${p.status === 'run' ? html`<span className="spin" aria-hidden="true"></span> ${t('pend_pag')}` : t('en_cua')}</div>`
                : st === 'bad' || (p.quality === 'bad' && p.esc) ? html`<div style=${{ padding: '20px' }}><div className="banner bad"><b>✕ ${t('il_t')}</b> (${t('contrast').toLowerCase()} ${p.contrast + ' < 80'})<br />${t('il_s2')}</div>
                    ${p.esc && html`<div className="banner w">${t('marcar_esc')} ✓</div>`}</div>`
                : html`<${Frag}><${FmtBar} d=${d} p=${p} ed=${ed} /><div className="hoja-wrap"><div className="hoja"
                    style=${{ ...(p.ancho && p.alto ? { '--ratio': `${p.ancho} / ${p.alto}` } : null), zoom: S.zoomTxt }}><${TextPane} key=${d.id + n + '-' + p.ver} d=${d} p=${p} /><${TablasCad} p=${p} /><${ImgsBorradas} d=${d} p=${p} /></div></div><//>`}
                ${hl === 'none' && html`<div className="tool foot doc-s">${t('no_capa')}</div>`}
            </div>
        </div>
    <//>`;
}

// ---------- justícia gratuïta ----------
// Al entrar solo se lee lo guardado: la detección (regex + IA) se lanza con el botón.
async function runJg(id) {
    S.jgId = id; S.jg = { loading: true }; S.jgPage = 1; up();
    try {
        const det = await getJ(`/documents/${id}`);
        const jg = det.justicia_gratuita;
        S.jg = jg ? { ...jg, id, name: det.nombre_original, sent: jg.enviado_en || null, ia_pendiente: false }
            : { id, name: det.nombre_original, sin_detectar: true, sent: null };
    } catch (e) { S.jg = null; fail(e); }
    up();
}
// El servidor responde al momento con el regex y deja el resumen a la IA en segundo plano.
// La interfaz consulta el documento hasta que la IA termina, sin bloquear peticiones largas.
async function detectarJg(recalcular = false) {
    const id = S.jg.id;
    const mismo = () => S.jg && S.jg.id === id;  // si se cambia de expediente mientras tanto, no se pisa
    S.jg = { ...S.jg, loading: true }; up();
    try {
        const base = await sendJ(`/documents/${id}/justicia-gratuita?fondo=true${recalcular ? '&recalcular=true' : ''}`, 'POST');
        if (!mismo()) return;
        S.jg = { ...S.jg, ...base, loading: false, ia_pendiente: true };
        delete S.jg.sin_detectar; up();
    } catch (e) {
        if (mismo()) S.jg = { ...S.jg, loading: false };
        fail(e); up();
        return;
    }
    for (let i = 0; i < 120; i++) {  // 10 min como máximo; la IA tiene su propio tope
        await new Promise(listo => setTimeout(listo, 5000));
        if (!mismo()) return;
        try {
            const jg = (await getJ(`/documents/${id}`)).justicia_gratuita;
            if (jg && !jg.ia_pendiente) { S.jg = { ...S.jg, ...jg, ia_pendiente: false }; up(); return; }
        } catch (e) { /* un fallo puntual de la consulta no corta la espera */ }
    }
    if (mismo()) { S.jg = { ...S.jg, ia_pendiente: false }; up(); }
}
// Correcciones manuales y «no aplica»: el backend devuelve el resultado entero y se repinta.
async function patchJg(cambios) {
    try {
        S.jg = { ...S.jg, ...await sendJ(`/documents/${S.jg.id}/justicia-gratuita`, 'PATCH', cambios) };
        up();
    } catch (e) { fail(e); }
}
const CAMPOS_JG = [['solicitante', 'sol', 'text'], ['dni', 'dni', 'text'],
    ['ingresos_anuales', 'ingressos', 'number'], ['miembros_unidad_familiar', 'membres', 'number'],
    ['procedimiento', 'proc', 'text'], ['domicilio', 'domicili', 'text']];
async function sendJg() {
    try {
        const r = await sendJ(`/documents/${S.jg.id}/justicia-gratuita/send`, 'POST');
        S.jg.sent = r.enviado_en; toast('✓ ' + t('env_ok')); up();
    } catch (e) { fail(e); }
}
function JG() {
    useEffect(() => { if (!S.docs.length) loadList(); if (S.jgId && (!S.jg || S.jg.id !== S.jgId)) runJg(S.jgId); }, []);
    const j = S.jg, ready = j && !j.loading;
    const opts = S.docs.filter(d => d.num_paginas);
    const col = c => (c === 'ok' ? 'var(--ok)' : c === 'w' ? 'var(--w)' : 'var(--p)');
    const cls = e => (e === 'presente' ? 'ok' : e === 'incompleto' ? 'w' : 'bad');
    const lbl = e => t(e === 'presente' ? 'complet' : e === 'incompleto' ? 'incomplet' : e === 'ilegible' ? 'il_t' : 'falta');
    const det = x => [x.paginas.length ? `${t('pag')} ${x.paginas.join(', ')}` : '', x.detalle || '', x.meses && x.meses.length ? x.meses.join(', ') : '',
        x.paginas_ilegibles.length ? `${t('pag')} ${x.paginas_ilegibles.join(', ')}: ${t('il_t').toLowerCase()}` : ''].filter(Boolean).join(' · ');
    const da = ready && j.datos;
    const ia = k => (da && (da.campos_ia || []).includes(k) ? html` <span className="chip n" title=${t('ia_rev')}>IA</span>` : '');
    const eur = v => (v == null ? '—' : v.toLocaleString(lang === 'ca' ? 'ca-ES' : 'es-ES', { minimumFractionDigits: 2 }) + ' €');
    return html`<${Shell} active="jg">
        <h1>${ready ? j.name + ' · ' : ''}${t('jg_t')}</h1><p className="sub">${t('jg_s2')}</p>
        <div className="row" style=${{ marginBottom: '12px' }}>
            <select className="search" aria-label=${t('tria_doc')} value=${S.jgId} onChange=${e => { if (e.target.value) runJg(e.target.value); else { S.jg = null; S.jgId = ''; up(); } }}>
                <option value="">${t('tria_doc')}</option>
                ${opts.map(d => html`<option key=${d.id} value=${d.id}>${d.nombre_original} (${d.num_paginas} ${t('pag')})</option>`)}
            </select>
        </div>
        ${!j && (opts.length ? html`<div className="feats">${opts.map(d => html`<button type="button" key=${d.id} className="card feat jgdoc" onClick=${() => runJg(d.id)}>
                <div className="doc-t">${d.nombre_original}</div>
                <div className="doc-s">${d.num_paginas} ${t('pag')}${d.subido_por ? ' · ' + d.subido_por : ''} · ${hhmm(d.creado_en)}</div>
                <div style=${{ marginTop: '8px' }}>${chip(...(EST[d.estado] ? [EST[d.estado][0], t(EST[d.estado][1])] : ['n', d.estado]))}</div></button>`)}</div>`
            : html`<${Empty} msg=${t('buida')} />`)}
        ${j && j.loading && html`<div className="card" style=${{ padding: '20px' }}><span className="spin" aria-hidden="true"></span> ${t('comprovant')}</div>`}
        ${ready && j.sin_detectar && html`<div className="card" style=${{ padding: '20px' }}>
            <div className="box-h" style=${{ padding: 0 }}>${t('aportada')}</div>
            <p>${t('jg_detectar_s')}</p>
            <button type="button" className="btn pri" onClick=${() => detectarJg()}>${t('jg_detectar')}</button>
        </div>`}
        ${ready && !j.sin_detectar && html`<${Frag}>
        ${j.sent && html`<div className="banner ok row">✓ ${t('env_ok')} (${hhmm(j.sent)})<span className="sp"></span><a className="btn pri" href="#anonimitzar" onClick=${() => { S.an = null; }}>${t('an_t')} →</a></div>`}
        <div className="grid2">
            <div className="card"><div className="box-h">${t('aportada')}</div>${j.documentos.map(x => { const c = cls(x.estado); return html`<div key=${x.tipo} className=${'check' + (x.paginas.length ? ' click' : '')} onClick=${x.paginas.length ? () => { S.jgPage = x.paginas[0]; up(); } : undefined}>
                <span className="ic" style=${{ color: col(c) }}>${c === 'ok' ? '✓' : c === 'w' ? '!' : '✕'}</span><div className="sp"><div>${jgName(x)}${x.requerido ? '' : ' · ' + t('opcional')}</div><div className="doc-s">${det(x)}</div></div>
                <button type="button" className="btn" onClick=${e => { e.stopPropagation(); const no = (j.no_aplica || []).filter(c2 => c2 !== x.tipo);
                    if (x.aplica !== false) no.push(x.tipo); patchJg({ no_aplica: no }); }}>${x.aplica === false ? t('jg_aplica') : t('jg_no_aplica')}</button>${chip(c, lbl(x.estado))}</div>`; })}
                ${j.paginas_sin_clasificar.length > 0 && html`<div className="check doc-s">${t('sense_classif')}: ${t('pag')} ${j.paginas_sin_clasificar.join(', ')}</div>`}
            </div>
            <div className="card"><div className="box-h row">${t('dades')}<span className="sp"></span>
                <button type="button" className="btn" onClick=${() => { S.modal = { type: 'jgedit', datos: { ...da } }; up(); }}>${t('jg_edit')}</button></div>
                ${j.ia_error && html`<div style=${{ padding: '0 18px' }}><div className="banner w"><b>${t('ia_err')}</b> ${iaMsg(j.ia_error)}</div></div>`}
                <div className="kv"><span>${t('sol')}${ia('solicitante')}</span><b>${da.solicitante || '—'}</b>
                    <span>DNI${ia('dni')}</span><b>${da.dni || '—'} ${da.dni && da.dni_valido != null && html`<span style=${{ color: da.dni_valido ? 'var(--ok)' : 'var(--p)' }}>${da.dni_valido ? '✓' : '✕'}</span>`}</b>
                    <span>${t('ingressos')}${ia('ingresos_anuales')}</span><b>${eur(da.ingresos_anuales)}</b><span>${t('membres')}${ia('miembros_unidad_familiar')}</span><b>${da.miembros_unidad_familiar ?? '—'}</b>
                    <span>${t('proc')}${ia('procedimiento')}</span><b>${da.procedimiento || '—'}</b><span>${t('domicili')}${ia('domicilio')}</span><b>${da.domicilio || '—'}</b></div>
                <div style=${{ padding: '0 18px' }}><div className="banner w"><b>${t('orient')}</b> ${t('orient2')}</div>
                    ${j.completo ? html`<div className="banner ok">✓ ${t('jg_complet')}</div>` : html`<div className="banner bad">${t('jg_falta')}</div>`}</div>
                <div className="row" style=${{ padding: '6px 18px 18px' }}>
                    <button type="button" className="btn" disabled=${!j.requerimiento} onClick=${() => { S.modal = { type: 'dem', text: j.requerimiento }; up(); }}>${t('demanar')}</button>
                    <button type="button" className="btn pri" disabled=${!!j.sent} onClick=${() => { if (j.completo) sendJg(); else { S.modal = { type: 'jgsend' }; up(); } }}>${t('enviar_tram')}</button>
                </div>
            </div>
        </div>
        <div className="card" style=${{ marginTop: '16px' }}><div className="box-h row">${t('ia_resum')}<span className="sp"></span>
            <button type="button" className="btn" disabled=${j.ia_pendiente} onClick=${() => detectarJg(true)}>${t('jg_recalc')}</button></div>
            <div style=${{ padding: '4px 18px 14px' }}>
                ${j.ia_pendiente ? html`<div className="row doc-s"><span className="spin" aria-hidden="true"></span> ${t('ia_proc')}</div>`
                    : j.resumen ? html`<p style=${{ margin: 0, fontSize: '14px', lineHeight: 1.5 }}>${j.resumen}</p>
                    <div className="doc-s" style=${{ marginTop: '6px' }}>${t('ia_rev')}</div>`
                    : html`<div className="doc-s">${t('jg_sense_resum')}</div>`}
            </div>
        </div>
        <${JgPreview} j=${j} /><//>`}
    <//>`;
}
// Miniatura que solo pide la imagen al entrar en la zona visible: en documentos largos no se
// lanzan decenas de peticiones de golpe (cada una abre transacción y bloquea el pool).
function LazyImg({ src, alt }) {
    const ref = useRef(null), [ver, setVer] = useState(false);
    useEffect(() => {
        if (ver || !ref.current) return;
        const el = ref.current;
        const io = new IntersectionObserver(([e]) => {
            if (e.isIntersecting) { setVer(true); io.disconnect(); }
        }, { root: el.closest('.jgthumbs'), rootMargin: '60px' });
        io.observe(el);
        return () => io.disconnect();
    }, [ver, src]);
    return html`<img ref=${ref} src=${ver ? src : undefined} alt=${alt} />`;
}
// Vista previa: miniaturas de todas las páginas con su tipo detectado; clic en una o en un documento la amplía.
const jgName = x => (t('jgt_' + x.tipo) === 'jgt_' + x.tipo ? x.nombre : t('jgt_' + x.tipo));
function JgPreview({ j }) {
    const tipoDe = {};
    j.documentos.forEach(x => [...x.paginas, ...x.paginas_ilegibles].forEach(p => { tipoDe[p] = jgName(x); }));
    const total = Math.max(0, ...Object.keys(tipoDe).map(Number), ...j.paginas_sin_clasificar,
        (S.docs.find(d => d.id === j.id) || {}).num_paginas || 0);
    const cur = S.jgPage && S.jgPage <= total ? S.jgPage : 1;
    const src = n => `${API}/documents/${j.id}/pages/${n}/image`;
    return html`<div className="card" style=${{ marginTop: '16px' }}><div className="box-h row">${t('jg_prev')}<span className="sp"></span>
            <button type="button" className="btn" onClick=${async () => { try { await loadDoc(j.id); S.cur = cur; S.hl = null; go('#revisio'); } catch (e) { fail(e); } }}>${t('jg_obrir')} →</button></div>
        <div className="jgprev">
            <div className="scan"><div className="pimg"><${PageImg} src=${src(cur)} alt=${`${t('pag')} ${cur}`} /></div></div>
            <div className="jgthumbs">${Array.from({ length: total }, (_, i) => i + 1).map(n => html`<button type="button" key=${n}
                className=${'thumb' + (n === cur ? ' on' : '')} onClick=${() => { S.jgPage = n; up(); }}>
                <${LazyImg} src=${src(n)} alt=${''} /><span><b>${t('pag')} ${n}</b><br />${tipoDe[n] || t('sense_classif')}</span></button>`)}</div>
        </div></div>`;
}

// ---------- anonimitzar ----------
// Modo de la maqueta → modo del endpoint y accion_aplicada (V15).
const MODES = { censurar: ['censurar', 'censurar'], esborrar: ['borrar', 'eliminado'], tatxar: ['tachar', 'tachado'],
    etiqueta: ['etiqueta', 'etiqueta'], pseudonim: ['seudonimo', 'pseudonimizado'], inicials: ['iniciales', 'iniciales'] };
const modeOf = accion => Object.keys(MODES).find(k => MODES[k][1] === accion) || 'esborrar';
const isOn = a => a.decision_revisor !== 'falso_positivo' && a.accion_aplicada !== 'mantenido';
// Igual que anonymize.sustitucion del backend, pero con la tabla de seudónimos de todo el documento.
function pseudo(list) {
    const tab = {}, out = {};
    list.forEach(a => {
        const key = a.categoria + '|' + a.texto_original.toLowerCase().split(/\s+/).join(' ');
        if (!(key in tab)) {
            const n = Object.keys(tab).filter(k => k.startsWith(a.categoria + '|')).length;
            tab[key] = a.categoria === 'NOMBRE_PERSONA' ? `Persona ${String.fromCharCode(65 + (n % 26))}${n < 26 ? '' : Math.floor(n / 26)}` : `[${a.categoria} ${n + 1}]`;
        }
        out[a.id] = tab[key];
    });
    return out;
}
// Flujo del backend: anonimizar (ocr_completado) → abrir revisión → tomarla → decidir anotaciones.
async function loadAn(id) {
    S.an = { loading: true, id }; up();
    try {
        let det = await getJ(`/documents/${id}`);
        if (det.estado === 'ocr_completado') {
            await sendJ(`/documents/${id}/anonymize`, 'POST', { modo: MODES[S.anMode][0] });
            det = await getJ(`/documents/${id}`);
        }
        if (!['en_revision', 'aprobado', 'exportado'].includes(det.estado)) throw new Error(t('an_no') + ' (' + det.estado + ')');
        let rev = null;
        if (det.estado === 'en_revision') {
            const all = (await getJ('/reviews?limit=100')).items.filter(r => r.documento_id === id);
            rev = all.find(r => r.estado === 'en_proceso') || all.find(r => r.estado === 'en_cola');
            if (!rev) rev = await sendJ(`/documents/${id}/reviews`, 'POST');
            if (rev.estado === 'en_cola') rev = await sendJ(`/reviews/${rev.id}/claim`, 'POST');
        }
        const [an, pg, cats] = await Promise.all([getJ(`/documents/${id}/annotations`), getJ(`/documents/${id}/pages`), getJ('/categories?activa=true')]);
        // Una página puede tener varios bloques de OCR; cada anotación vive en uno (offsets suyos).
        const pages = {}, btext = {};
        pg.items.forEach(p => {
            const bloques = p.bloques || [];
            pages[p.numero] = bloques.map(b => ({ id: b.id, texto: b.texto || '',
                vista: bloques.length === 1 ? p.vista : null }));
            pages[p.numero].forEach(b => { btext[b.id] = b.texto; });
        });
        const anns = an.items;
        if (anns.length) S.anMode = modeOf((anns.find(isOn) || anns[0]).accion_aplicada);
        S.an = { id, name: det.nombre_original, estado: det.estado, rev, anns, pages, btext, total: pg.items.length, cats: cats.items };
        S.anSel = null; S.anNota = null;
        if (!cats.items.some(c => c.id === S.anCat)) S.anCat = (cats.items[0] || {}).id || '';
        S.anonPage = Math.min(S.anonPage, S.an.total) || 1;
        S.curDoc = S.curDoc && S.curDoc.id === id ? S.curDoc : null; remember(id);
    } catch (e) { S.an = { error: e.message, id }; }
    up();
}
const anEditable = () => S.an && S.an.estado === 'en_revision' && S.an.rev;
// Aplica la decisión a varias anotaciones (PATCH /annotations/{id}) y guarda lo que devuelve el backend.
async function decide(list, on, mode = S.anMode) {
    if (!anEditable()) return toast(t('an_ro'));
    const ps = mode === 'pseudonim' ? pseudo(S.an.anns) : {};
    try {
        // De 4 en 4: todas a la vez agotan el pool de BD (10 conexiones) y salen 503.
        for (let i = 0; i < list.length; i += 4) {
            await Promise.all(list.slice(i, i + 4).map(async a => {
                const body = on ? { decision_revisor: 'confirmado', accion_aplicada: MODES[mode][1] } : { decision_revisor: 'falso_positivo' };
                if (on && ps[a.id]) body.texto_sustitucion = ps[a.id];
                Object.assign(a, await sendJ(`/annotations/${a.id}`, 'PATCH', body));
            }));
        }
    } catch (e) { fail(e); }
    up();
}
const toggleEnt = (a, all) => decide(all ? S.an.anns.filter(x => x.texto_original === a.texto_original) : [a], !isOn(a));
async function setMode(m) {
    if (!anEditable()) return toast(t('an_ro'));
    S.anMode = m; up();
    await decide(S.an.anns.filter(isOn), true, m);
}
async function confirmExport() {
    const A = S.an;
    try {
        if (A.estado === 'en_revision') {
            const open = A.anns.filter(a => !a.decision_revisor);
            if (open.length) await decide(open, true);
            const rev = (await getJ('/reviews?limit=100')).items.find(r => r.id === A.rev.id);
            await sendJ(`/reviews/${A.rev.id}`, 'PATCH', { estado: 'aprobado' }, { 'If-Match': rev.actualizado_en });
        }
        S.an = null;
        await exportDoc(A.id, A.name);
    } catch (e) { fail(e); }
}
function entTip(el, a) {
    const r = el.getBoundingClientRect();
    S.pop = { type: 'ent', a, left: r.left + scrollX, top: r.bottom + scrollY + 8 }; up();
}
function Ent({ a }) {
    const tagged = ['etiqueta', 'pseudonim', 'inicials'].includes(S.anMode);
    const on = isOn(a), cls = S.original ? 'orig' : !on ? 'off' : tagged ? 'm-tag' : 'm-' + S.anMode;
    const hlt = S.anHl && (S.anHl.c === a.categoria || S.anHl.e === a.id);
    const tip = ev => { if (!S.original) entTip(ev.currentTarget, a); };
    const untip = () => { if (S.pop && S.pop.type === 'ent') { S.pop = null; up(); } };
    return html`<button type="button" className=${'ent ' + cls + (hlt ? ' hlt' : '')} data-e=${a.id} data-o=${a.inicio_offset}
        aria-label=${!S.original && on ? a.categoria : undefined}
        onClick=${ev => toggleEnt(a, ev.shiftKey)} onMouseEnter=${tip} onMouseLeave=${untip} onFocus=${tip} onBlur=${untip}>${!S.original && on && tagged ? a.texto_sustitucion : a.texto_original}</button>`;
}
// Formato del mini Word en el visor de anonimización: el backend ya dejó cada texto en un
// `<span data-o="N">` con su offset, así que aquí solo se cambian por botones las entidades y se
// conservan las etiquetas (negritas, tamaños, tablas) sin recalcular posiciones.
function richParts(b, anns) {
    const doc = new DOMParser().parseFromString(b.vista, 'text/html');
    const segs = anns.filter(a => a.bloque_id === b.id).sort((x, y) => x.inicio_offset - y.inicio_offset);
    const hechos = new Set();
    const trozo = (texto, ini) => {
        const out = []; let i = 0;
        while (i < texto.length) {
            const abs = ini + i;
            const a = segs.find(x => abs >= x.inicio_offset && abs < x.fin_offset);
            if (a) {
                if (!hechos.has(a.id)) { out.push(html`<${Ent} key=${'e' + a.id} a=${a} />`); hechos.add(a.id); }
                i++; continue;
            }
            let fin = texto.length;
            for (const x of segs) if (x.inicio_offset > abs) fin = Math.min(fin, x.inicio_offset - ini);
            out.push(html`<span key=${'t' + abs} data-o=${abs}>${texto.slice(i, fin)}</span>`);
            i = fin;
        }
        return out;
    };
    const estilo = s => Object.fromEntries(s.split(';').map(d => {
        const i = d.indexOf(':');
        return i < 0 ? null : [d.slice(0, i).trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase()), d.slice(i + 1).trim()];
    }).filter(Boolean));
    const attrs = n => {
        const p = {};
        for (const a of n.attributes) {
            if (a.name === 'data-o') continue;
            if (a.name === 'style') p.style = estilo(a.value);
            else if (a.name === 'colspan') p.colSpan = a.value;
            else if (a.name === 'rowspan') p.rowSpan = a.value;
            else p[a.name] = a.value;
        }
        return p;
    };
    const conv = (n, k) => {
        if (n.nodeType === 3) return trozo(n.data, 0); // todo texto va dentro de un span data-o
        if (n.nodeType !== 1) return null;
        if (n.tagName === 'BR') return html`<br key=${k} />`;
        if (n.hasAttribute('data-o') && n.childNodes.length === 1 && n.firstChild.nodeType === 3)
            return trozo(n.firstChild.data, +n.getAttribute('data-o'));
        const hijos = [...n.childNodes].map((c, i) => conv(c, k + '-' + i)).filter(Boolean);
        return React.createElement(n.tagName.toLowerCase(), { key: k, ...attrs(n) }, hijos);
    };
    return [...doc.body.childNodes].map((n, i) => conv(n, 'r' + i)).filter(Boolean);
}
// Cada bloque de la página se pinta aparte, con sus anotaciones (offsets sobre su propio texto).
// Los tramos de texto llevan data-o para traducir luego la selección del navegador a offsets.
function pageParts(n) {
    return (S.an.pages[n] || []).map(b => {
        if (b.vista) return html`<div key=${b.id} className="blk" data-b=${b.id} data-len=${b.texto.length}>${richParts(b, S.an.anns)}</div>`;
        const out = [];
        let pos = 0;
        S.an.anns.filter(a => a.bloque_id === b.id).sort((x, y) => x.inicio_offset - y.inicio_offset).forEach(a => {
            if (a.inicio_offset < pos) return;
            if (a.inicio_offset > pos) out.push(html`<span key=${'t' + pos} data-o=${pos}>${b.texto.slice(pos, a.inicio_offset)}</span>`);
            out.push(html`<${Ent} key=${a.id} a=${a} />`);
            pos = a.fin_offset;
        });
        if (pos < b.texto.length || !out.length) out.push(html`<span key=${'t' + pos} data-o=${pos}>${b.texto.slice(pos)}</span>`);
        return html`<div key=${b.id} className="blk" data-b=${b.id} data-len=${b.texto.length}>${out}</div>`;
    });
}
// Extremo de la selección → { bloque, offset } dentro del texto de ese bloque. Las anotaciones ya
// marcadas no se pueden trocear: null si la selección toca una.
function offsetDeNodo(nodo, offset, fin) {
    if (nodo.nodeType === 3) {
        const el = nodo.parentElement;
        if (!el || el.closest('.ent')) return null;
        const span = el.closest('[data-o]'), blk = el.closest('[data-b]');
        return span && blk ? { b: blk.dataset.b, o: Number(span.dataset.o) + offset } : null;
    }
    if (!nodo.closest || nodo.closest('.ent')) return null;
    if (nodo.dataset && nodo.dataset.b) return { b: nodo.dataset.b, o: fin ? Number(nodo.dataset.len) : 0 };
    if (nodo.dataset && nodo.dataset.o != null) {
        const blk = nodo.closest('[data-b]'), largo = (nodo.textContent || '').length;
        return blk ? { b: blk.dataset.b, o: Number(nodo.dataset.o) + Math.min(offset, largo) } : null;
    }
    if (nodo.classList.contains('doc')) {  // extremo entre dos bloques (no dentro de un texto)
        const hijos = Array.from(nodo.children).filter(h => h.dataset.b);
        if (!hijos.length) return null;
        const ref = hijos[fin ? offset - 1 : offset] || hijos[fin ? hijos.length - 1 : 0];
        return { b: ref.dataset.b, o: fin ? Number(ref.dataset.len) : 0 };
    }
    return null;
}
function capturarSeleccion() {
    if (!anEditable()) return;
    const cont = document.querySelector('.anon .doc'), sel = getSelection();
    if (!cont || !sel || !sel.rangeCount) return;
    const r = sel.getRangeAt(0);
    const a = sel.isCollapsed ? null : offsetDeNodo(r.startContainer, r.startOffset, false);
    const b = sel.isCollapsed ? null : offsetDeNodo(r.endContainer, r.endOffset, true);
    if (!a || !b || a.b !== b.b || a.o === b.o) {
        if (a && b && a.b !== b.b) toast(t('sel_bloc'));
        if (S.anSel) { S.anSel = null; up(); }
        return;
    }
    const inicio = Math.min(a.o, b.o), fin = Math.max(a.o, b.o);
    S.anSel = { bloque: a.b, inicio, fin, pagina: S.anonPage, texto: (S.an.btext[a.b] || '').slice(inicio, fin) };
    up();
}
// Falso negativo: el revisor marca de carácter a carácter un dato que el detector no vio y elige
// qué es. El modo y la sustitución son los del panel de arriba, compartidos con el resto.
async function addManual() {
    const A = S.an, sel = S.anSel;
    if (!anEditable()) return toast(t('an_ro'));
    if (!sel || !S.anCat) return toast(t('sel_falta'));
    if (A.anns.some(a => a.bloque_id === sel.bloque && a.inicio_offset < sel.fin && sel.inicio < a.fin_offset))
        return toast(t('sel_ocupada'));
    try {
        await sendJ(`/documents/${A.id}/annotations`, 'POST', {
            bloque_id: sel.bloque, categoria_id: S.anCat,
            inicio_offset: sel.inicio, fin_offset: sel.fin,
            accion_aplicada: MODES[S.anMode][1] });
        A.anns = (await getJ(`/documents/${A.id}/annotations`)).items;
        S.anSel = null;
        toast('✓ ' + t('manual_ok'));
    } catch (e) { fail(e); }
    up();
}
// Clic en la lista: carga la anotación en el formulario para cambiar motivo o borrarla.
function selectEnt(a) {
    if (S.anNota === a.id) { S.anNota = null; up(); return; }
    S.anNota = a.id;
    S.anCat = a.categoria_id;
    S.anMode = modeOf(a.accion_aplicada);
    S.anOpen = { ...S.anOpen, manual: true };
    up();
}
// El revisor corrige el motivo (un CP detectado como IBAN) o elimina la anotación.
async function saveEnt(a) {
    if (!anEditable()) return toast(t('an_ro'));
    try {
        const body = { decision_revisor: a.decision_revisor || 'modificado',
            categoria_id: S.anCat, accion_aplicada: MODES[S.anMode][1] };
        Object.assign(a, await sendJ(`/annotations/${a.id}`, 'PATCH', body));
        toast('✓ ' + t('edit_ok'));
    } catch (e) { fail(e); }
    up();
}
async function delEnt(a) {
    if (!anEditable()) return toast(t('an_ro'));
    if (!confirm(t('del_conf'))) return;
    try {
        await sendJ(`/annotations/${a.id}`, 'DELETE');
        S.an.anns = S.an.anns.filter(x => x.id !== a.id);
        S.anNota = null;
        toast('✓ ' + t('del_ok'));
    } catch (e) { fail(e); }
    up();
}
function hoverListEnt(a) {
    S.anHl = { e: a.id };
    if (a.pagina_numero !== S.anonPage) S.anonPage = a.pagina_numero;
    up();
}
function Anonimitzar() {
    useEffect(() => {
        const id = (S.curDoc && S.curDoc.id) || (S.an && S.an.id) || S.jgId;
        if (id && (!S.an || S.an.id !== id || S.an.error)) loadAn(id);
    }, []);
    const A = S.an;
    if (!A) return html`<${NoDoc} />`;
    if (A.loading) return html`<${Shell} active="safata"><div className="card" style=${{ padding: '20px' }}><span className="spin" aria-hidden="true"></span> ${t('an_carrega')}</div><//>`;
    if (A.error) return html`<${Shell} active="safata"><div className="banner bad">Error: ${A.error}</div><a className="btn" href="#safata">‹ ${t('safata')}</a><//>`;
    const onN = A.anns.filter(isOn).length, ed = anEditable();
    const edit = S.anNota && A.anns.find(x => x.id === S.anNota);
    const byCat = {};
    A.anns.forEach(a => { (byCat[a.categoria] = byCat[a.categoria] || []).push(a); });
    const catName = c => (A.cats.find(x => x.codigo === c) || {}).nombre || c;
    const page = dd => { S.anonPage = Math.min(A.total, Math.max(1, S.anonPage + dd)); S.anSel = null; up(); };
    // Sección plegable del panel: el estado abierto/cerrado se recuerda por clave.
    const sec = (k, title, body) => html`<details key=${k} open=${!!S.anOpen[k]} onToggle=${e => { S.anOpen[k] = e.currentTarget.open; }}><summary>${title}</summary>${body}</details>`;
    return html`<${Shell} active="safata">
        <div className="card row wrap" style=${{ padding: '10px 14px', marginBottom: '12px' }}>
            <a href="#safata" className="btn">‹ ${t('safata')}</a><b>${t('an_t')} · ${A.name}</b><span>(${t('pag')} ${S.anonPage} ${t('de')} ${A.total})</span>
            <button type="button" className="btn" aria-label="‹" disabled=${S.anonPage === 1} onClick=${() => page(-1)}>‹</button>
            <button type="button" className="btn" aria-label="›" disabled=${S.anonPage === A.total} onClick=${() => page(1)}>›</button>
            <span className="sp"></span>
            <button type="button" className="btn" onClick=${() => { S.original = !S.original; S.anSel = null; up(); }}>${S.original ? t('vista_an') : t('vista')}</button>
            <button type="button" className="btn pri" onClick=${() => { S.modal = { type: 'expan' }; up(); }}>⤓ ${t('exp_an')}</button>
        </div>
        ${!ed && html`<div className="banner w">${t('an_ro')}</div>`}
        <div className="anon">
            <div className="card doc" style=${{ whiteSpace: 'pre-wrap' }} onMouseUp=${capturarSeleccion} onKeyUp=${capturarSeleccion}>${(A.pages[S.anonPage] || []).length ? pageParts(S.anonPage) : html`<span className="doc-s">${t('buit')}</span>`}</div>
            <aside className="card side"><h3>${t('an_panel')}</h3><div className="doc-s">${A.anns.length} ${t('detect')} · ${onN} ${t('anonim')}${A.anns.some(a => !a.decision_revisor) ? ` (${A.anns.filter(a => !a.decision_revisor).length} ${t('sense_dec')})` : ''}</div>
                ${sec('mode', t('com'), html`<${Frag}>
                    <div className="modes">${Object.keys(MODES).map(m => html`<button key=${m} type="button" className=${S.anMode === m ? 'on' : ''} aria-pressed=${S.anMode === m} disabled=${!ed} onClick=${() => setMode(m)}>${t('m_' + m)}</button>`)}</div>
                    ${S.anMode === 'tatxar' && html`<div className="banner w" style=${{ marginTop: '8px' }}>${t('tatxar_av')}</div>`}
                <//>`)}
                ${sec('que', t('que'), html`<${Frag}>
                    ${!A.anns.length && html`<div className="doc-s">${t('cap_dada')}</div>`}
                    ${Object.keys(byCat).map(c => { const all = byCat[c], chk = all.some(isOn); return html`<label key=${c} className="cat" onMouseEnter=${() => { S.anHl = { c }; up(); }} onMouseLeave=${() => { S.anHl = null; up(); }}>
                        <input type="checkbox" checked=${chk} disabled=${!ed}
                            onFocus=${() => { S.anHl = { c }; up(); }} onBlur=${() => { S.anHl = null; up(); }}
                            onChange=${e => decide(all, e.target.checked)} />${catName(c)}<em>${all.length}</em></label>`; })}
                <//>`)}
                ${ed && sec('manual', edit ? t('edit_t') : t('manual_t'), html`<${Frag}>
                    <div className="doc-s">${edit ? t('edit_s') : t('manual_s')}</div>
                    ${edit ? html`<div className="manual-sel">«${edit.texto_original}»</div>`
                        : S.anSel ? html`<div className="manual-sel">«${S.anSel.texto}»</div>` : html`<div className="doc-s">${t('sel_falta')}</div>`}
                    <select className="manual-cat" aria-label=${t('manual_cat')} value=${S.anCat} onChange=${e => { S.anCat = e.target.value; up(); }}>
                        ${A.cats.map(c => html`<option key=${c.id} value=${c.id}>${c.nombre}</option>`)}</select>
                    ${edit
                        ? html`<div className="row"><button type="button" className="btn" disabled=${!S.anCat} onClick=${() => saveEnt(edit)}>${t('nota_g')}</button>
                            <button type="button" className="btn" onClick=${() => delEnt(edit)}>${t('b_del')}</button></div>`
                        : html`<button type="button" className="btn" disabled=${!S.anSel || !S.anCat} onClick=${addManual}>＋ ${t('manual_add')}</button>`}
                <//>`)}
                ${sec('veure', `${t('veure')} (${onN})`, html`<ul>${A.anns.filter(isOn).map(a => html`<li key=${a.id} className=${S.anNota === a.id ? 'on' : ''}
                    onMouseEnter=${() => hoverListEnt(a)} onMouseLeave=${() => { S.anHl = null; up(); }}
                    onClick=${() => selectEnt(a)}>
                    <span>■ ${a.texto_original.length > 24 ? a.texto_original.slice(0, 24) + '…' : a.texto_original}</span><span className="doc-s">${a.categoria}${a.observaciones_revisor ? ' ✎' : ''}</span></li>`)}</ul>`)}
            </aside>
        </div>
    <//>`;
}
// Código de evento → texto: con traducción si existe; si no, el código en minúsculas y sin guiones bajos.
const evName = ev => (t('ev_' + ev) === 'ev_' + ev ? ev.toLowerCase().replace(/_/g, ' ') : t('ev_' + ev));
// Filtro por tipo de consulta: cada tipo agrupa los eventos que lo componen.
const EV_TIPOS = {
    exportar: ['PDF_EXPORTADO', 'PDF_TRANSCRITO_EXPORTADO'],
    anonimitzar: ['ANONIMIZACION_IA'],
    revisio: ['REVISION_ABIERTA', 'REVISION_ASIGNADA', 'REVISION_TOMADA', 'PAGINA_EDITADA',
        'PAGINA_REESCANEADA', 'ENTIDAD_ANADIDA', 'ENTIDAD_ELIMINADA', 'ENTIDAD_REVISADA',
        'DOCUMENTO_VISTO_BUENO', 'ORIGINAL_CONSULTADO'],
    ocr: ['OCR_COMPLETADO', 'OCR_FALLIDO', 'OCR_CANCELADO', 'OCR_REINTENTADO'],
    documents: ['DOCUMENTO_SUBIDO', 'DOCUMENTO_ELIMINADO', 'DOCUMENTO_REABIERTO'],
    jg: ['JG_ENVIADO', 'JG_COMPROBADO', 'JG_EDITADO'],
    ia: ['IA_CONSULTA'],
};
// Consulta de /audit con los filtros activos; 100 eventos por página.
function auditQs(page) {
    const q = new URLSearchParams({ limit: '100', page: String(page) });
    if (S.auditUser) q.set('usuario_id', S.auditUser);
    if (S.auditDesde) q.set('desde', S.auditDesde + 'T00:00:00');
    if (S.auditHasta) q.set('hasta', S.auditHasta + 'T23:59:59');
    (EV_TIPOS[S.auditTipo] || []).forEach(e => q.append('eventos', e));
    return q.toString();
}
let auditSeq = 0; // respuestas viejas de filtros que se cambian rápido no deben pisar la última
async function cargarAudit(primera) {
    const page = primera ? 1 : S.auditPage + 1, seq = ++auditSeq;
    try {
        const r = await getJ('/audit?' + auditQs(page));
        if (seq !== auditSeq) return;
        S.audit = primera ? r.items : S.audit.concat(r.items);
        S.auditPage = r.page; S.auditTotal = r.total;
        up();
    } catch (e) { if (seq === auditSeq) fail(e); }
}
function AuditCard({ style, mas }) {
    const quedan = mas && S.audit.length < S.auditTotal;
    return html`<div className="card" style=${style}><div className="box-h">${t('registre')}</div>
        <div className="audit">${S.audit.length ? S.audit.map(a => html`<button type="button" key=${a.id} className="audit-row" title=${t('audit_veure')}
            onClick=${() => { S.modal = { type: 'audit', a }; up(); }}>
            <span>${hhmm(a.creado_en)}</span><b>${a.usuario_nombre || t('sistema')}</b><span>${evName(a.evento)}</span>
            <span>${a.detalle && a.detalle.pagina ? t('pag') + ' ' + a.detalle.pagina : ''}</span></button>`) : t('cap')}</div>
        ${quedan && html`<div className="audit-mas"><button type="button" className="btn" onClick=${mas}>${t('audit_mes')} (${S.auditTotal - S.audit.length})</button></div>`}</div>`;
}
function Exportat() {
    const E = S.exp;
    useEffect(() => { if (!E && S.curDoc && S.curDoc.estado === 'exportado') exportDoc(S.curDoc.id, S.curDoc.name); }, []);
    if (!E) return html`<${NoDoc} />`;
    return html`<${Shell} active="arxiu">
        <div className="card" style=${{ padding: '28px', maxWidth: '720px', margin: '0 auto' }}>
            <div className="banner ok"><b>✓ ${t('exp_t')}</b> · ${E.name} · ${t('exp_s')}</div>
            <p className="doc-s" style=${{ wordBreak: 'break-all' }}>SHA-256: <code>${E.hash}</code></p>
            <ul style=${{ lineHeight: 2 }}>${['g1', 'g2', 'g3', ...(S.anMode === 'pseudonim' ? ['g4'] : [])].map(g => html`<li key=${g}>${t(g)}</li>`)}</ul>
            <div className="row"><button type="button" className="btn pri" onClick=${() => { download(E.blob, E.name); toast('⤓ ' + E.name); }}>⤓ ${t('descarregar')}</button><a className="btn" href="#safata">${t('tornar_safata')}</a></div>
        </div>
        <${AuditCard} style=${{ maxWidth: '720px', margin: '16px auto 0' }} />
    <//>`;
}
function Informes() {
    const admin = !!(S.user && S.user.roles.includes('admin'));
    useEffect(() => {
        Promise.all([getJ('/reports/summary'),
            admin ? getJ('/admin/users?limit=100') : Promise.resolve(null)])
            .then(([s, u]) => {
                S.summary = s; S.auditUsers = u ? u.items : [];
                S.auditUser = S.auditDesde = S.auditHasta = S.auditTipo = '';
                up(); cargarAudit(true);
            }).catch(fail);
    }, []);
    const filtro = (k, v) => { S[k] = v; cargarAudit(true); };
    const s = S.summary;
    return html`<${Shell} active="informes">
        <h1>${t('inf_t')}</h1><p className="sub">${t('inf_s2')}</p>
        ${!s ? html`<div className="card" style=${{ padding: '20px' }}><span className="spin" aria-hidden="true"></span></div>` : html`<${Frag}>
        <div className="kpis"><div className="card kpi"><b>${s.paginas_mes}</b><span>${t('i1')}</span></div>
            <div className="card kpi"><b>${s.tiempo_medio_revision_seg == null ? '—' : s.tiempo_medio_revision_seg + ' s'}</b><span>${t('i2b')}</span></div>
            <div className="card kpi"><b>${s.paginas_reescaneadas}</b><span>${t('i3b')}</span></div><div className="card kpi"><b>${s.jg_enviados}</b><span>${t('i4')}</span></div></div>
        <div className="kpis">
            <div className="card kpi"><b>${s.documentos_mes}</b><span>${t('s_docs')}</span></div>
            <div className="card kpi"><b>${s.exportados_mes}</b><span>${t('exp_mes')}</span></div>
        </div>
        <div className="card row wrap" style=${{ padding: '12px 18px', marginBottom: '16px' }}>${Object.entries(s.documentos_por_estado || {}).map(([k, v]) => html`<span key=${k}>${chip((EST[k] || ['n'])[0], `${t((EST[k] || [0, k])[1])}: ${v}`)}</span>`)}</div>
        <//>`}
        <div className="row wrap audit-filtros" style=${{ marginBottom: '12px' }}>
            ${admin && html`<select className="search fsel" aria-label=${t('audit_filtre')} value=${S.auditUser} onChange=${e => filtro('auditUser', e.target.value)}>
                <option value="">${t('audit_filtre')}: ${t('tots')}</option>
                ${S.auditUsers.map(u => html`<option key=${u.id} value=${u.id}>${`${u.nombre} ${u.apellidos}`.trim() || u.email}</option>`)}
            </select>`}
            <select className="search fsel" aria-label=${t('audit_tipus')} value=${S.auditTipo} onChange=${e => filtro('auditTipo', e.target.value)}>
                <option value="">${t('audit_tipus')}: ${t('tots')}</option>
                ${Object.keys(EV_TIPOS).map(k => html`<option key=${k} value=${k}>${t('audit_t_' + k)}</option>`)}
            </select>
            <label className="row" style=${{ gap: '6px', fontSize: '13px' }}>${t('audit_desde')}
                <input type="date" className="search fsel" value=${S.auditDesde} onChange=${e => filtro('auditDesde', e.target.value)} /></label>
            <label className="row" style=${{ gap: '6px', fontSize: '13px' }}>${t('audit_fins')}
                <input type="date" className="search fsel" value=${S.auditHasta} onChange=${e => filtro('auditHasta', e.target.value)} /></label>
        </div>
        <${AuditCard} mas=${() => cargarAudit(false)} />
    <//>`;
}

// ---------- popover, modales, guía ----------
function Pop() {
    const P = S.pop, ref = useRef(null);
    // La etiqueta del botón se corta: el texto entero ya está en el cuerpo del aviso.
    const corto = s => (s.length > 80 ? s.slice(0, 80) + '…' : s);
    useEffect(() => { if (P.type === 'warn') { const b = ref.current && ref.current.querySelector('button'); if (b) b.focus(); } }, [P]);
    const style = { left: Math.max(8, Math.min(P.left, innerWidth - 320)) + 'px', top: P.top + 'px' };
    if (P.type === 'ent') {
        const a = P.a, n = S.an ? S.an.anns.filter(x => x.texto_original === a.texto_original).length : 1;
        return html`<div className="pop" role="tooltip" style=${style}><b>${a.categoria}</b>«${a.texto_original}» · ${t('apareix')} ${n} ${n > 1 ? t('vegades') : t('vegada')}
            <div className="doc-s">${isOn(a) ? t('tip_on') : t('tip_off')}</div><div className="doc-s">🔒 ${t('registrada')}</div></div>`;
    }
    const s = pageSegs(P.p).find(x => x.id === P.id);
    if (!s) return null;
    const fix = (v, manual) => applyFix(P.p, s.id, v, manual);
    return html`<div className="pop" role="dialog" aria-label=${s.kind === 'doubt' ? t('dues') : t(s.sub + '_bad')} style=${style} ref=${ref}>
        ${s.kind === 'doubt'
            ? html`<b>${t('dues')}</b>${t('l1')}: «${s.t}» · ${t('l2')}: «${s.alt}»<br />${t('comprova')}
                <div className="row wrap"><button type="button" className="btn pri" onClick=${() => fix(s.alt)}>${t('usar')} «${corto(s.alt)}»</button><button type="button" className="btn" onClick=${() => fix(s.t)}>${t('mantenir')} «${corto(s.t)}»</button><button type="button" className="btn" onClick=${() => fix(s.t, true)}>${t('editar')}</button></div>`
            : html`<b>${t(s.sub + '_bad')}</b>${t(s.sub + '_sug2')}
                <div className="row wrap"><button type="button" className="btn pri" onClick=${() => fix(s.alt)}>${t('corregir')} ${corto(s.alt)}</button><button type="button" className="btn" onClick=${() => fix(s.t, true)}>${t('editar')}</button></div>`}
    </div>`;
}
function Modal() {
    const M = S.modal, ref = useRef(null);
    const [file, setFile] = useState(null);
    const [ok, setOk] = useState(false);
    const [txt, setTxt] = useState(M.text || '');
    const [datos, setDatos] = useState(M.datos || {});
    useEffect(() => { const f = ref.current && ref.current.querySelector('input,textarea,button'); if (f) f.focus(); }, []);
    const close = () => { S.modal = null; up(); };
    let body;
    if (M.type === 'esc') {
        const { d, n } = M, p = d.pages[n];
        body = html`<h2>${t('esc_t')}</h2><p>${t('esc_s')} (${t('pag')} ${n}).</p>
            <input type="file" accept=".pdf,image/*" style=${{ width: '100%' }} onChange=${e => setFile(e.target.files[0] || null)} />
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn" onClick=${() => { p.esc = true; S.modal = null; S.cur = nextAttention(d, n) || n; up(); }}>${t('marcar_esc')}</button>
                <button type="button" className="btn pri" disabled=${!file} onClick=${() => { S.modal = null; reOcr(d, n, file); }}>${t('pujar_pag')}</button></div>`;
    } else if (M.type === 'micarpeta') {
        const c = S.cp && S.cp.carpeta;
        const llista = (k, titol) => html`<h5 style=${{ margin: '12px 0 4px' }}>${titol} · ${c[k].length}</h5>
            ${c[k].length ? html`<ul className="doc-s" style=${{ margin: 0, paddingLeft: '18px', maxHeight: '120px', overflow: 'auto' }}>${c[k].map(f => html`<li key=${f}><a href="#" onClick=${e => { e.preventDefault(); cpVer(k, f); }}>${f}</a></li>`)}</ul>` : html`<div className="doc-s">—</div>`}`;
        body = !c ? html`<p><span className="spin" aria-hidden="true"></span></p>` : html`<h2>${t('cp_t')} · ${c.nombre}</h2>
            <p style=${{ margin: '0 0 4px' }}>${t('cp_on')} <code style=${{ wordBreak: 'break-all' }}>${c.ruta}</code></p>
            <p className="doc-s">${t('cp_activa')}</p>
            ${llista('nuevos', t('cp_nous'))}${llista('en_cola', 'en_cola')}${llista('documentos_transcritos', 'documentos_transcritos')}${llista('finalizados', 'finalizados')}${llista('rechazados', 'rechazados')}
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span>
                <button type="button" className="btn" onClick=${loadCarpeta}>↻ ${t('cp_refresc')}</button>
                ${/* el navegador no puede abrir el Explorador: el diálogo del sistema se abre ya dentro de la carpeta */ ''}
                <button type="button" className="btn pri" onClick=${() => showDirectoryPicker({ startIn: CP.dir, id: 'icat-ver' }).then(loadCarpeta, () => null)}>📂 ${t('cp_veure')}</button>
                <button type="button" className="btn" onClick=${close}>${t('tancar')}</button></div>`;
    } else if (M.type === 'carpeta') {
        const crear = async () => {
            try { const n = await cpCrear(txt.trim()); close(); toast('✓ ' + t('cp_ok') + ' ' + n); } catch (e) { if (e.name !== 'AbortError') fail(e); }
        };
        body = html`<h2>${t('cp_t')}</h2><p>${t('cp_s')}</p>
            <input className="search" aria-label=${t('cp_nom')} placeholder=${t('cp_nom')} maxLength="100" value=${txt} onChange=${e => setTxt(e.target.value)} onKeyDown=${e => e.key === 'Enter' && txt.trim() && crear()} />
            <p className="doc-s">${t('cp_estr')}</p>
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn pri" disabled=${!txt.trim()} onClick=${crear}>${t('cp_crear')}</button></div>`;
    } else if (M.type === 'jgsend') {
        body = html`<h2>${t('enviar_tram')}</h2><p className="banner bad">${t('jg_falta')}</p><p>${t('jg_env_inc')}</p>
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn pri" onClick=${() => { close(); sendJg(); }}>${t('enviar_tram')}</button></div>`;
    } else if (M.type === 'jgedit') {
        const guardar = () => {
            const cambios = {};
            CAMPOS_JG.forEach(([k, , tipo]) => {
                const v = datos[k];
                if (tipo === 'number') { if (v !== '' && v != null && !Number.isNaN(Number(v))) cambios[k] = Number(v); }
                else cambios[k] = v === undefined || v === '' ? null : v;
            });
            close(); patchJg({ datos: cambios });
        };
        body = html`<h2>${t('jg_edit')}</h2><p>${t('jg_edit_s')}</p>
            ${CAMPOS_JG.map(([k, l, tipo]) => html`<label key=${k} style=${{ display: 'block', margin: '10px 0' }}>${t(l)}
                <input className="search" style=${{ width: '100%' }} type=${tipo} step=${tipo === 'number' ? 'any' : undefined}
                    value=${datos[k] ?? ''} onChange=${e => setDatos({ ...datos, [k]: e.target.value })} /></label>`)}
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn pri" onClick=${guardar}>${t('nota_g')}</button></div>`;
    } else if (M.type === 'dem') {
        body = html`<h2>${t('msg_t')}</h2><textarea aria-label=${t('msg_t')} style=${{ width: '100%', height: '190px', font: '14px/1.5 Roboto', border: '1px solid var(--line)', borderRadius: '6px', padding: '10px' }} value=${txt} onChange=${e => setTxt(e.target.value)}></textarea>
            <div className="row" style=${{ marginTop: '14px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn pri" onClick=${() => { close(); navigator.clipboard.writeText(txt).then(() => toast('✓ ' + t('req_copiat')), () => toast(t('req_nocopia'))); }}>${t('copiar')}</button></div>`;
    } else if (M.type === 'audit') {
        const a = M.a, fila = (l, v) => html`<span>${l}</span><b style=${{ wordBreak: 'break-word' }}>${v}</b>`;
        body = html`<div className="row wrap" style=${{ alignItems: 'flex-start' }}><h2 style=${{ margin: 0 }}>${evName(a.evento)}</h2><span className="sp"></span>
                <button type="button" className="btn" onClick=${close}>${t('tancar')}</button></div>
            <div className="kv" style=${{ padding: 0 }}>
                ${fila(t('audit_u'), a.usuario_nombre || a.usuario_id || t('sistema'))}
                ${fila(t('audit_data'), hhmm(a.creado_en))}
                ${fila(t('audit_ent'), [a.entidad_tipo, a.entidad_id].filter(Boolean).join(' · ') || '—')}
                ${a.ip_origen && fila(t('audit_ip'), a.ip_origen)}${fila(t('audit_ua'), a.user_agent || '—')}
            </div>
            <div className="box-h" style=${{ padding: '10px 0 4px' }}>${t('audit_det')}</div>
            <pre style=${{ maxHeight: '40vh', overflow: 'auto', background: 'var(--bg)', padding: '10px', borderRadius: '6px', fontSize: '12px' }}>${a.detalle ? JSON.stringify(a.detalle, null, 2) : '—'}</pre>`;
    } else {
        const pend = S.an ? S.an.anns.filter(a => !a.decision_revisor).length : 0;
        body = html`<h2>${t('conf_t')}</h2><p>${t('conf_1')}</p>
            ${pend > 0 && html`<p className="banner w">${pend} ${t('pend_conf')}</p>`}
            <label className="cat"><input type="checkbox" checked=${ok} onChange=${e => setOk(e.target.checked)} /> ${t('conf_c')}</label>
            <div className="row" style=${{ marginTop: '16px' }}><span className="sp"></span><button type="button" className="btn" onClick=${close}>${t('cancel')}</button>
                <button type="button" className="btn pri" disabled=${!ok} onClick=${() => { S.modal = null; up(); confirmExport(); }}>${t('exportar')}</button></div>`;
    }
    return html`<div className="modal-bg"><div className="modal" role="dialog" aria-modal="true" ref=${ref}>${body}</div></div>`;
}

// ---------- router ----------
const VIEWS = { login: Login, safata: Safata, processant: Processant, revisio: Revisio, jg: JG, anonimitzar: Anonimitzar, exportat: Exportat, arxiu: Arxiu, informes: Informes };
function onKey(ev) {
    if (ev.key === 'Escape' && (S.pop || S.modal)) { S.pop = null; S.modal = null; up(); return; }
    const mod = ev.ctrlKey || ev.metaKey;
    if (mod && !ev.altKey && location.hash === '#revisio' && S.curDoc && !S.modal) {
        const k = (ev.key || '').toLowerCase(), objetivo = ev.target;
        const tag = objetivo && objetivo.tagName ? objetivo.tagName.toUpperCase() : '';
        const escribiendo = ['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || (objetivo && objetivo.isContentEditable && !objetivo.closest('#txt'));
        if ((k === 'z' || k === 'y') && !escribiendo) {
            ev.preventDefault();
            undoRedo(S.curDoc, S.curDoc.pages[S.cur], k === 'y' || ev.shiftKey);
            return;
        }
    }
    if (ev.ctrlKey && ev.key === 'ArrowRight' && location.hash === '#revisio' && S.curDoc) {
        ev.preventDefault();
        const w = document.querySelector('#txt .doubt, #txt .invalid'), p = S.curDoc.pages[S.cur];
        if (w && editable(S.curDoc)) { w.focus(); openWarn(w, p); } else { const n = nextAttention(S.curDoc, S.cur); if (n) setCur(n); }
    }
}
function onDocClick(ev) {
    if (S.pop && !ev.target.closest('.pop,[data-wid],.ent')) { S.pop = null; up(); }
}
// ---------- chat con Qwen (Spark AI) ----------
const iaMsg = code => (t('iae_' + code) === 'iae_' + code ? t('iae_IA_SERVIDOR') : t('iae_' + code));
// Flotante en todas las pantallas con sesión. Si hay un documento abierto se puede preguntar sobre él.
const CHAT_KEY = 'icat_chat_v1_';
function Chat() {
    const [open, setOpen] = useState(false), [txt, setTxt] = useState(''), [busy, setBusy] = useState(false);
    const clave = CHAT_KEY + (S.user?.email || S.user?.id || 'anon');
    const [msgs, setMsgs] = useState(() => {
        try { const x = JSON.parse(localStorage.getItem(clave) || '[]'); return Array.isArray(x) ? x.slice(-40) : []; }
        catch { return []; }
    }), [useDoc, setUseDoc] = useState(true), fin = useRef(null);
    const docId = (S.curDoc && S.curDoc.id) || (S.jg && S.jg.id) || null;
    useEffect(() => {
        try { localStorage.setItem(clave, JSON.stringify(msgs.slice(-40))); } catch { /* modo privado */ }
    }, [msgs]);
    useEffect(() => { if (fin.current) fin.current.scrollIntoView({ block: 'end' }); }, [msgs, busy, open]);
    async function send(e) {
        e.preventDefault();
        const q = txt.trim(); if (!q || busy) return;
        const next = [...msgs, { role: 'user', content: q }];
        setMsgs(next); setTxt(''); setBusy(true);
        try {
            const r = await sendJ('/chat', 'POST', { mensajes: next.filter(m => m.role !== 'aviso').slice(-20), documento_id: useDoc ? docId : null });
            setMsgs([...next, { role: 'assistant', content: r.respuesta }]);
        } catch (err) {
            // Caída de Spark AI: aviso dentro del chat (no es un error de la app) y se puede reenviar.
            if (String(err.code || '').startsWith('IA_')) { setMsgs([...next, { role: 'aviso', content: iaMsg(err.code) }]); setTxt(q); }
            else { fail(err); setMsgs(msgs); setTxt(q); }
        }
        setBusy(false);
    }
    if (!open) return html`<button type="button" className="btn pri chat-fab" onClick=${() => setOpen(true)}>${t('ia_chat')}</button>`;
    return html`<section className="card chat" aria-label=${t('ia_chat')}>
        <div className="box-h row">${t('ia_chat')} · Qwen3 36B<span className="sp"></span>
            <button type="button" className="btn" aria-label=${t('ia_nova')} title=${t('ia_nova')}
                onClick=${() => setMsgs([])}>↺</button>
            <button type="button" className="btn" aria-label=${t('tancar')} onClick=${() => setOpen(false)}>✕</button></div>
        <div className="chat-log" aria-live="polite">
            ${!msgs.length && html`<p className="doc-s">${t('ia_hola')}</p>`}
            ${msgs.map((m, i) => html`<div key=${i} className=${'msg ' + m.role} role=${m.role === 'aviso' ? 'status' : undefined}>${m.content}</div>`)}
            ${busy && html`<div className="msg assistant"><span className="spin" aria-hidden="true"></span> ${t('ia_pensa')}</div>`}
            <div ref=${fin}></div>
        </div>
        ${docId && html`<label className="doc-s chat-doc"><input type="checkbox" checked=${useDoc} onChange=${e => setUseDoc(e.target.checked)} /> ${t('ia_doc')}</label>`}
        <form className="row chat-in" onSubmit=${send}>
            <input className="search" aria-label=${t('ia_preg')} placeholder=${t('ia_preg')} value=${txt} onInput=${e => setTxt(e.target.value)} />
            <button type="submit" className="btn pri" disabled=${busy || !txt.trim()}>${t('enviar')}</button>
        </form>
    </section>`;
}

function App() {
    const [, setTick] = useState(0);
    rerender = () => setTick(x => x + 1);
    useEffect(() => {
        const onHash = () => { S.pop = null; S.modal = null; S.hl = null; S.anHl = null;
            S.sel = new Set(); S.f = { estado: '', per: '', modo: '' }; scrollTo(0, 0); up(); };
        addEventListener('hashchange', onHash);
        document.addEventListener('keydown', onKey);
        document.addEventListener('click', onDocClick);
        boot();
        return () => { removeEventListener('hashchange', onHash); document.removeEventListener('keydown', onKey); document.removeEventListener('click', onDocClick); };
    }, []);
    if (S.booting) return html`<div className="card login"><${Logo} /><p><span className="spin" aria-hidden="true"></span></p></div>`;
    if (S.apiErr) return html`<div className="card login"><${Logo} />
        <p style=${{ margin: '22px 0' }}>${S.apiErr}</p>
        <button className="btn pri wide" onClick=${() => location.reload()}>${t('q_retry')}</button></div>`;
    let r = location.hash.slice(1) || (S.user ? 'safata' : 'login');
    if (r === 'landing') { history.replaceState(null, '', '#safata'); r = 'safata'; } // ruta antigua: la safata es ahora la portada
    if (!VIEWS[r] || !S.user) r = 'login';
    document.documentElement.lang = lang;
    return html`<${Frag}>
        <${VIEWS[r]} key=${r} />
        ${S.user && r !== 'login' && html`<${Chat} />`}
        ${S.pop && html`<${Pop} />`}
        ${S.modal && html`<${Modal} key=${S.modal.type} />`}
        ${S.toast && html`<div className="toast" role="status">${S.toast}</div>`}
    <//>`;
}

ReactDOM.createRoot(document.getElementById('root')).render(html`<${App} />`);
