'use strict';
// Màn hình xác nhận quyền dùng tài liệu. Chỉ hiện cho quản trị viên; máy chủ vẫn tự kiểm tra quyền.

const rights = { items: null, chosen: new Set(), q: '', domain: '', state: '', license: '', shown: 50 };
const policies = {
  internal: ['Được phép dùng', 'Sinh viên và giảng viên tìm và mở được, khi nội dung cũng đã duyệt.'],
  restricted: ['Không mở', 'Đã xem xét và không cho dùng. Chỉ quản trị viên thấy.'],
  unverified: ['Chưa xác nhận', 'Đưa về trạng thái ban đầu. Chỉ quản trị viên thấy.'],
};
const contentNotes = { needs_check: 'chưa ai xác nhận nội dung', needs_ocr_review: 'chưa duyệt xong chữ OCR' };
const states = {
  open: ['Đang mở cho mọi người', x => x.open_to_members],
  waiting: ['Được phép nhưng chưa duyệt nội dung', x => x.access_policy === 'internal' && !x.open_to_members],
  unverified: ['Chưa xác nhận quyền', x => x.access_policy === 'unverified'],
  restricted: ['Không mở', x => x.access_policy === 'restricted'],
  training: ['Được dùng để huấn luyện', x => x.may_train],
};
// Dấu Creative Commons do máy đọc trong tệp: giấy phép của chính bài, hoặc chỉ được nhắc tới. Giá trị khác là mã giấy phép.
const licenses = {
  any: ['Có nhắc Creative Commons', x => x.license],
  own: ['Bài ghi giấy phép của mình', x => x.license?.about_itself],
  mention: ['Chỉ nhắc tới, chưa rõ của bài', x => x.license && !x.license.about_itself],
};
const licensed = (x, value) => !value || (licenses[value] ? licenses[value][1](x) : x.license?.about_itself && x.license.code === value);
function licenseOptions() {
  const codes = [...new Set(rights.items.filter(licenses.own[1]).map(x => x.license.code))].sort();
  const option = (value, label) => `<option value="${esc(value)}"${value === rights.license ? ' selected' : ''}>${esc(label)} (${count(rights.items.filter(x => licensed(x, value)).length)})</option>`;
  return Object.entries(licenses).map(([value, [label]]) => option(value, label)).join('')
    + (codes.length ? `<optgroup label="Theo loại, bài ghi của mình">${codes.map(code => option(code, code)).join('')}</optgroup>` : '');
}
const count = n => n.toLocaleString('vi-VN');
const fold = s => s.normalize('NFC').toLowerCase();

paths.access = '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3M12 14.5v2"/>';
views.access = () => head('Quyền dùng tài liệu', 'Xác nhận tài liệu nào được phép dùng. Chưa xác nhận thì sinh viên và giảng viên không thấy.')
  + '<div id="access"><div class="panel"><div class="empty" role="status">Đang tải…</div></div></div>';

async function openAccess() {
  try { rights.items = (await api(`${ADMIN}/access`)).items; } catch (e) {
    if (page !== 'access') return;
    $('#access').innerHTML = `<div class="panel"><p class="error" role="alert">${esc(e.message)}</p><button class="link after" id="retry">Thử lại</button></div>`;
    $('#retry').onclick = openAccess;
    return;
  }
  if (page !== 'access') return;
  const domains = [...new Set(rights.items.map(x => x.domain))].sort((a, b) => a.localeCompare(b, 'vi'));
  $('#access').innerHTML = `
    <div class="panel"><h2 id="accessTotal"></h2>
      <div class="filters"><label class="stack">Tên tài liệu<input class="field" type="search" id="accessSearch" value="${esc(rights.q)}" placeholder="Ví dụ: JSTT"></label>
        <label class="stack">Thư mục<select class="field" id="accessDomain"><option value="">Tất cả</option>${options(domains, rights.domain)}</select></label>
        <label class="stack">Trạng thái<select class="field" id="accessState"><option value="">Tất cả</option>${Object.entries(states).map(([k, [label]]) => `<option value="${k}"${k === rights.state ? ' selected' : ''}>${label}</option>`).join('')}</select></label>
        <label class="stack">Giấy phép ghi trong tệp<select class="field" id="accessLicense" aria-describedby="licenseNote"><option value="">Tất cả</option>${licenseOptions()}</select></label></div>
      <p class="subtitle" id="licenseNote">Dấu CC do máy đọc từ chữ trong tệp, chưa phải xác nhận quyền. NC: không dùng cho mục đích thương mại. ND: không chia sẻ bản đã chỉnh sửa.</p>
      <div class="row"><span id="accessFound" role="status"></span><span class="row"><button class="quiet" id="chooseAll"></button><button class="quiet" id="chooseNone">Bỏ chọn</button></span></div>
      <div class="picklist" id="accessList" tabindex="0" role="region" aria-label="Danh sách tài liệu"></div></div>
    <form class="panel" id="accessForm"><h2 id="accessChosen"></h2>
      <fieldset class="item question"><legend>Quyền xem</legend>
        ${Object.entries(policies).map(([k, [label, note]]) => `<label class="check"><input type="radio" name="policy" value="${k}" required><span>${label}<small>${note}</small></span></label>`).join('')}</fieldset>
      <label class="stack after">Căn cứ<textarea class="field" id="basis" rows="2" maxlength="500" placeholder="Ví dụ: Công văn số… ngày…; giấy phép CC BY 4.0 ghi ở trang 1" aria-describedby="basisNote"></textarea></label>
      <p class="subtitle" id="basisNote">Bắt buộc khi cho phép dùng. Ghi rõ ai cho phép hoặc giấy phép nào, để sau này kiểm tra lại được.</p>
      <label class="check"><input type="checkbox" id="contentChecked"><span>Tôi đã mở xem các tài liệu này và nội dung đúng<small>Cần có thì tài liệu mới hiện với mọi người. Không áp dụng cho bản scan: bản scan phải duyệt ở mục Duyệt chữ OCR.</small></span></label>
      <label class="check"><input type="checkbox" id="mayTrain"><span>Được phép dùng để huấn luyện mô hình<small>Là quyền riêng. Cho phép xem không có nghĩa là cho phép huấn luyện.</small></span></label>
      <p class="error" id="accessError" role="alert"></p>
      <div class="row left actions"><button class="primary" id="saveAccess">Lưu quyết định</button><span id="accessSaved" role="status"></span></div></form>`;
  const filter = (key, value) => { rights[key] = value; rights.shown = 50; keepVisibleChoices(); drawAccess(); };
  $('#accessSearch').oninput = e => filter('q', e.target.value);
  $('#accessDomain').onchange = e => filter('domain', e.target.value);
  $('#accessState').onchange = e => filter('state', e.target.value);
  $('#accessLicense').onchange = e => filter('license', e.target.value);
  $('#chooseAll').onclick = () => { matching().forEach(x => rights.chosen.add(x.document_id)); drawAccess(true); };
  $('#chooseNone').onclick = () => { rights.chosen.clear(); drawAccess(true); };
  $('#accessList').onchange = e => { rights.chosen[e.target.checked ? 'add' : 'delete'](e.target.value); drawChosen(); };
  $('#accessForm').onsubmit = e => { e.preventDefault(); confirmDecision(); };
  $('#accessForm').onchange = e => {
    $('#accessError').textContent = $('#accessSaved').textContent = '';
    if (e.target.name === 'policy') swapBasis();
    allowTraining();
  };
  drawAccess(true);
}

const matching = () => rights.items.filter(x => fold(x.title).includes(fold(rights.q.trim()))
  && (!rights.domain || x.domain === rights.domain) && (!rights.state || states[rights.state][1](x)) && licensed(x, rights.license));
// Tài liệu bị bộ lọc ẩn đi thì bỏ chọn, để không quyết định nhầm cho thứ không nhìn thấy.
function keepVisibleChoices() {
  const visible = new Set(matching().map(x => x.document_id));
  rights.chosen.forEach(id => visible.has(id) || rights.chosen.delete(id));
}
function drawAccess(keepScroll) {
  const found = matching(), list = $('#accessList'), top = list.scrollTop;
  $('#accessTotal').textContent = `${count(rights.items.filter(x => x.open_to_members).length)}/${count(rights.items.length)} tài liệu đang mở cho sinh viên và giảng viên`;
  $('#accessFound').textContent = `${count(found.length)} tài liệu khớp bộ lọc`;
  $('#chooseAll').textContent = `Chọn cả ${count(found.length)}`;
  $('#chooseAll').disabled = !found.length;
  $('#licenseNote').hidden = !rights.license;
  list.innerHTML = found.slice(0, rights.shown).map(accessRow).join('')
    + (found.length > rights.shown ? `<div class="empty"><button class="quiet" id="moreAccess">Hiện thêm (còn ${count(found.length - rights.shown)})</button></div>` : '')
    || '<div class="empty">Không có tài liệu nào khớp bộ lọc.</div>';
  if ($('#moreAccess')) $('#moreAccess').onclick = () => { const from = rights.shown; rights.shown += 200; drawAccess(true); list.querySelectorAll('input')[from]?.focus(); };
  list.scrollTop = keepScroll ? top : 0;
  drawChosen();
}
function accessRow(x) {
  // Đang lọc theo giấy phép thì hiện câu gốc và mở thẳng trang có câu đó.
  const cc = x.license, shown = cc && rights.license;
  const state = x.open_to_members ? 'Đang mở' : policies[x.access_policy][0];
  const notes = [x.domain, contentNotes[x.content_status], x.may_train ? 'được huấn luyện' : '', x.basis && `căn cứ: ${x.basis}`].filter(Boolean);
  return `<div class="check"><label><input type="checkbox" value="${esc(x.document_id)}"${rights.chosen.has(x.document_id) ? ' checked' : ''}><span>${esc(x.title)}<small>${esc(notes.join(' · '))}</small>${shown ? `<small>Trang ${cc.page}: “${esc(cc.text)}”</small>` : ''}</span></label>
    ${cc ? `<span class="tag">${cc.about_itself ? esc(cc.code) : 'Nhắc tới CC'}</span>` : ''}<span class="tag">${state}</span>
    <a href="/api/v1/documents/${encodeURIComponent(x.document_id)}/evidence${shown ? `#page=${cc.page}` : ''}" target="_blank" rel="noopener" aria-label="${shown ? `Xem trang ${cc.page} của` : 'Xem tệp'} ${esc(x.title)}">${shown ? `Xem trang ${cc.page}` : 'Xem tệp'}</a></div>`;
}
const chosenItems = () => rights.items.filter(x => rights.chosen.has(x.document_id));
function drawChosen() {
  const items = chosenItems(), n = items.length;
  $('#accessChosen').textContent = n ? `Quyết định cho ${count(n)} tài liệu đã chọn` : 'Chọn tài liệu ở trên để quyết định';
  $('#chooseNone').disabled = !n;
  $('#accessForm').querySelectorAll('input, textarea, button').forEach(field => field.disabled = !n);
  $('#accessSaved').textContent = $('#accessError').textContent = '';
  // Điền sẵn khi các tài liệu đã chọn đang giống nhau; khác nhau thì để trống cho người duyệt tự quyết.
  const shared = key => n && items.every(x => x[key] === items[0][key]) ? items[0][key] : undefined;
  $$('[name="policy"]').forEach(radio => radio.checked = radio.value === shared('access_policy') && radio.value !== 'unverified');
  rights.filled = { policy: shared('access_policy'), basis: shared('basis') ?? '' };
  $('#basis').value = rights.filled.basis;
  $('#mayTrain').checked = shared('may_train') ?? false;
  $('#contentChecked').checked = shared('content_status') === 'approved';
  allowTraining();
}
const chosenPolicy = () => $('[name="policy"]:checked')?.value;
// Căn cứ điền sẵn chỉ đúng với quyết định cũ: đổi quyết định thì xóa đi, đổi lại thì điền lại.
function swapBasis() {
  const { policy, basis } = rights.filled, same = chosenPolicy() === policy, field = $('#basis');
  if (!same && field.value === basis) field.value = '';
  else if (same && !field.value) field.value = basis;
}
function allowTraining() {
  const allowed = chosenPolicy() === 'internal';
  $('#mayTrain').disabled = !allowed;
  if (!allowed) $('#mayTrain').checked = false;
}

function confirmDecision() {
  const items = chosenItems(), policy = chosenPolicy();
  const body = {
    document_ids: items.map(x => x.document_id), access_policy: policy, basis: $('#basis').value.trim(),
    may_train: $('#mayTrain').checked, content_checked: $('#contentChecked').checked,
  };
  if (policy === 'internal' && !body.basis) { $('#accessError').textContent = 'Ghi căn cứ cho phép dùng tài liệu.'; return $('#basis').focus(); }
  const closing = policy === 'internal' ? 0 : items.filter(x => x.open_to_members).length;
  if (policy !== 'internal' && !closing) return saveDecision(body);
  modal(policy === 'internal' ? `Cho phép dùng ${count(items.length)} tài liệu?` : `Ẩn ${count(closing)} tài liệu đang mở?`, `<p>${policy === 'internal'
    ? `Sinh viên và giảng viên sẽ tìm và mở được các tài liệu này ngay khi nội dung đã duyệt. ${body.may_train ? 'Đồng thời cho phép dùng để huấn luyện mô hình.' : 'Không cho phép dùng để huấn luyện.'}`
    : 'Sinh viên và giảng viên sẽ không tìm và không mở được nữa, có hiệu lực ngay.'}</p>${body.basis ? `<p>Căn cứ: ${esc(body.basis)}</p>` : ''}
    <button class="primary" id="confirmAccess">${policy === 'internal' ? 'Cho phép dùng' : 'Ẩn tài liệu'}</button>`);
  $('#confirmAccess').onclick = () => { $('#modal').close(); saveDecision(body); };
}
async function saveDecision(body) {
  $('#saveAccess').disabled = true;
  let changed;
  try { changed = (await api(`${ADMIN}/access`, sendJson('POST', body))).items; } catch (e) {
    if (page === 'access') { $('#accessError').textContent = `Chưa lưu được. ${e.message}`; $('#saveAccess').disabled = false; }
    return;
  }
  const updated = new Map(changed.map(x => [x.document_id, x]));
  rights.items = rights.items.map(x => updated.get(x.document_id) || x);
  if (page !== 'access') return;
  keepVisibleChoices();
  drawAccess(true);
  const open = changed.filter(x => x.open_to_members).length;
  const waiting = status => changed.filter(x => x.access_policy === 'internal' && x.content_status === status).length;
  $('#accessSaved').textContent = [
    `Đã lưu ${count(changed.length)} tài liệu, ${count(open)} đang mở cho mọi người.`,
    waiting('needs_check') ? `${count(waiting('needs_check'))} tài liệu chưa hiện vì chưa ai xác nhận nội dung.` : '',
    waiting('needs_ocr_review') ? `${count(waiting('needs_ocr_review'))} bản scan chưa hiện vì chưa duyệt xong chữ OCR.` : '',
  ].filter(Boolean).join(' ');
}
