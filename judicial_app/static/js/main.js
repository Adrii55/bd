// =====================================================
// SIGJUD - Main JavaScript
// =====================================================

// --- DATE ---
function updateDate() {
  const el = document.getElementById('topbar-date');
  if (!el) return;
  const now = new Date();
  el.textContent = now.toLocaleDateString('es-BO', {
    weekday:'short', year:'numeric', month:'short', day:'numeric'
  });
}
updateDate();

// --- SIDEBAR TOGGLE ---
function toggleSidebar() {
  document.body.classList.toggle('sidebar-collapsed');
}

// --- TOAST NOTIFICATIONS ---
function toast(type, title, msg, duration=4000) {
  const icons = { success:'fa-check-circle', error:'fa-exclamation-circle',
                  info:'fa-info-circle', warning:'fa-exclamation-triangle' };
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.innerHTML = `
    <i class="toast-icon fas ${icons[type]||icons.info}"></i>
    <div class="toast-content">
      <div class="toast-title">${title}</div>
      ${msg?`<div class="toast-msg">${msg}</div>`:''}
    </div>`;
  const container = document.getElementById('toast-container');
  container.appendChild(t);
  setTimeout(() => { t.style.opacity='0'; t.style.transform='translateX(20px)';
    setTimeout(()=>t.remove(), 300); }, duration);
}

// --- MODAL ---
function openModal(title, bodyHTML, footerHTML='') {
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = bodyHTML;
  document.getElementById('modal-footer').innerHTML = footerHTML;
  document.getElementById('modal-overlay').classList.add('show');
  document.getElementById('modal-container').classList.add('show');
}

function closeModal() {
  document.getElementById('modal-overlay').classList.remove('show');
  document.getElementById('modal-container').classList.remove('show');
}

// --- API HELPERS ---
async function api(url, method='GET', body=null) {
  const opts = { method, headers: {'Content-Type':'application/json'} };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(url, opts);
  return res.json();
}

// --- BADGE HTML ---
function badgeEstado(estado) {
  const map = {
    'En proceso': 'badge-blue',
    'Resuelto': 'badge-green',
    'Archivado': 'badge-yellow'
  };
  return `<span class="badge ${map[estado]||'badge-gold'}">${estado}</span>`;
}

function badgeTipo(tipo) {
  if (!tipo) return '';
  const color = tipo.includes('Penal') ? 'badge-red' :
                tipo.includes('Civil') ? 'badge-blue' :
                tipo.includes('Laboral') ? 'badge-green' :
                tipo.includes('Familia') ? 'badge-gold' : 'badge-yellow';
  return `<span class="badge ${color}">${tipo}</span>`;
}

function badgePersona(tipo) {
  const map = { 'Juez':'badge-gold', 'Abogado':'badge-blue', 'Parte':'badge-green' };
  return `<span class="badge ${map[tipo]||''}">${tipo}</span>`;
}

// --- FORMAT DATE ---
function fmtDate(s) {
  if (!s) return '—';
  return new Date(s+'T12:00:00').toLocaleDateString('es-BO', {day:'2-digit',month:'short',year:'numeric'});
}

function fmtDateTime(s) {
  if (!s) return '—';
  return new Date(s).toLocaleString('es-BO', {day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
}

// --- LOAD CATALOGS ---
async function loadCatalog(nombre, selectId, valueField='id', labelField='descripcion') {
  try {
    const data = await api(`/api/catalogos/${nombre}`);
    const sel = document.getElementById(selectId);
    if (!sel) return;
    sel.innerHTML = '<option value="">— Seleccionar —</option>';
    data.forEach(item => {
      const opt = document.createElement('option');
      opt.value = item[valueField];
      opt.textContent = item[labelField];
      sel.appendChild(opt);
    });
  } catch(e) { console.error('loadCatalog error', nombre, e); }
}

// --- TABS ---
function initTabs(containerSelector) {
  const container = document.querySelector(containerSelector);
  if (!container) return;
  const btns = container.querySelectorAll('.tab-btn');
  const panels = container.querySelectorAll('.tab-panel');
  btns.forEach(btn => {
    btn.addEventListener('click', () => {
      btns.forEach(b=>b.classList.remove('active'));
      panels.forEach(p=>p.classList.remove('active'));
      btn.classList.add('active');
      const target = btn.dataset.tab;
      const panel = container.querySelector(`#${target}`);
      if (panel) panel.classList.add('active');
    });
  });
}

// --- NOTICES PANEL ---
function renderNotices(notices, container) {
  if (!notices || notices.length === 0) return;
  const clean = notices.map(n => n.replace(/^NOTICE:\s*/,'').trim()).filter(Boolean);
  if (clean.length === 0) return;
  const html = `
    <div class="notices-panel">
      <div class="notice-header"><i class="fas fa-bolt"></i> Triggers / PL/pgSQL NOTICES</div>
      ${clean.map(n=>`<div class="notice-line">» ${n}</div>`).join('')}
    </div>`;
  if (typeof container === 'string') {
    document.getElementById(container).innerHTML += html;
  } else if (container) {
    container.innerHTML += html;
  }
}

// --- CONFIRM DELETE ---
function confirmDelete(msg, onConfirm) {
  openModal('Confirmar eliminación',
    `<div style="text-align:center;padding:1rem">
      <i class="fas fa-exclamation-triangle" style="font-size:2.5rem;color:var(--red);margin-bottom:1rem;display:block"></i>
      <p style="color:var(--text-secondary)">${msg}</p>
    </div>`,
    `<button class="btn btn-secondary" onclick="closeModal()">Cancelar</button>
     <button class="btn btn-danger" id="confirm-del-btn"><i class="fas fa-trash"></i> Eliminar</button>`
  );
  document.getElementById('confirm-del-btn').onclick = () => { closeModal(); onConfirm(); };
}

// --- LOADING STATE ---
function setLoading(containerId, loading=true) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (loading) {
    el.innerHTML = '<div class="loading-spinner"><div class="spinner"></div></div>';
  }
}

// --- PROGRESS BAR ---
function progressBar(value, max, colorClass='var(--accent)') {
  const pct = max > 0 ? Math.round((value/max)*100) : 0;
  return `<div class="progress-bar"><div class="progress-fill" style="width:${pct}%;background:${colorClass}"></div></div>`;
}
