'use strict';
// Màn hình đối chiếu ảnh trang với chữ OCR. Chỉ hiện cho quản trị viên; máy chủ vẫn tự kiểm tra quyền ở từng địa chỉ.

const ZOOMS = [100, 150, 200, 300];
const review = {
  doc: null, page: null, // tài liệu và trang đang mở
  edits: new Map(), // chữ chưa lưu, theo "mã tài liệu/số trang"; giữ khi chuyển trang
  zoom: read('scan-zoom', 150), turns: 0, watching: false,
};
const pageStatus = { needs_review: 'Chưa duyệt', draft: 'Bản nháp', reviewed: 'Đã duyệt' };
const editKey = () => `${review.doc.document_id}/${review.page.page}`;
const pageUrl = (id, n) => `${ADMIN}/documents/${encodeURIComponent(id)}/ocr/${n}`;

paths.review = '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h5M14 3l4 4v3M14 3v4h4M8.5 11h4M8.5 15h2M14.5 18l2.2 2.2L21 15.5"/>';
views.review = () => head('Duyệt chữ OCR', 'Đối chiếu chữ máy đọc với ảnh trang scan, sửa lỗi rồi duyệt từng trang.')
  + '<div id="review"><div class="panel"><div class="empty" role="status">Đang tải…</div></div></div>';

function openReview() { review.doc ? openPage(review.doc.document_id, review.page?.page) : openList(); }
const onScreen = () => page === 'review' && $('#review');
function showProblem(message, retry) {
  if (!onScreen()) return;
  $('#review').innerHTML = `<div class="panel"><p class="error" role="alert">${esc(message)}</p>
    <div class="row left actions"><button class="link" id="retry">Thử lại</button><button class="quiet" id="toList">Danh sách tài liệu</button></div></div>`;
  $('#retry').onclick = retry;
  $('#toList').onclick = closeDocument;
}
function closeDocument() { review.doc = review.page = null; openList(true); }

// ---------- Danh sách tài liệu ----------
async function openList(focus) {
  let queue;
  try { queue = await api(`${ADMIN}/ocr`); } catch (e) { return showProblem(e.message, () => openList(true)); }
  if (!onScreen() || review.doc) return;
  const waiting = queue.items.filter(x => x.unpublished).length;
  $('#review').innerHTML = `<div class="panel"><h2>Tài liệu có trang scan</h2>
    ${queue.items.map(x => `<button class="item pick" data-doc="${esc(x.document_id)}"><strong>${esc(x.title)}</strong><small>${documentLine(x)}</small></button>`).join('')
      || '<div class="empty">Kho chưa có tài liệu nào được OCR.</div>'}</div>
    <div class="panel"><h2>Đưa vào tìm kiếm</h2>
      <p class="subtitle">${waiting ? `${waiting} tài liệu có thay đổi mà trang hỏi đáp chưa thấy.` : 'Trang hỏi đáp đang dùng bản duyệt mới nhất.'}</p>
      <div class="row left actions"><button class="primary" id="publish"${waiting ? '' : ' disabled'}>Cập nhật kho tìm kiếm</button><span id="publishState" role="status"></span></div></div>`;
  $$('[data-doc]').forEach(b => b.onclick = () => openPage(b.dataset.doc));
  $('#publish').onclick = async () => {
    $('#publish').disabled = true;
    try { showPublish(await api(`${ADMIN}/corpus/publish`, { method: 'POST' })); } catch (e) { showPublish({ state: 'failed', message: e.message }); }
  };
  showPublish(queue.publish);
  if (focus) { window.scrollTo(0, 0); $('.title').focus(); }
}
const documentLine = x => [
  `${x.reviewed_pages}/${x.ocr_pages} trang đã duyệt`,
  x.approved ? 'đã xác nhận cả tài liệu' : '',
  x.unpublished ? 'có thay đổi chưa đưa vào tìm kiếm' : '',
].filter(Boolean).join(' · ');

function showPublish(publish) {
  if (!$('#publishState')) return;
  $('#publishState').textContent = publish.message;
  if (publish.state === 'failed') $('#publish').disabled = false;
  if (publish.state === 'running') { $('#publish').disabled = true; watchPublish(); }
}
async function watchPublish() {
  if (review.watching) return;
  review.watching = true;
  let failures = 0, state = 'running';
  while (state === 'running' && failures < 5) {
    await new Promise(done => setTimeout(done, 1500));
    try { state = (await api(`${ADMIN}/ocr`)).publish.state; failures = 0; } catch { failures++; }
  }
  review.watching = false;
  if (onScreen() && !review.doc) openList();
}

// ---------- Một trang ----------
async function openPage(id, number) {
  let detail, content;
  try {
    detail = await api(`${ADMIN}/documents/${encodeURIComponent(id)}/ocr`);
    number ??= firstToReview(detail.pages);
    content = await api(pageUrl(id, number));
  } catch (e) { return showProblem(e.message, () => openPage(id, number)); }
  if (!onScreen()) return;
  Object.assign(review, { doc: detail, page: content, turns: content.turns });
  drawPage();
  $('#review').scrollIntoView();
  $('#pageTitle').focus({ preventScroll: true });
}
const suspicious = pages => pages.filter(p => p.status !== 'reviewed' && p.doubtful).sort((a, b) => b.doubtful - a.doubtful).slice(0, 5);
// Mở tài liệu là gặp ngay trang chưa duyệt có nhiều từ máy không chắc nhất.
const firstToReview = pages => (suspicious(pages)[0] || pages.find(p => p.status !== 'reviewed') || pages[0]).page;
function nextToReview() {
  const left = review.doc.pages.filter(p => p.status !== 'reviewed' && p.page !== review.page.page);
  return (left.find(p => p.page > review.page.page) || left[0])?.page;
}

function drawPage() {
  const { doc, page: p } = review;
  const pages = doc.pages.map(x => x.page), at = pages.indexOf(p.page);
  const option = x => `<option value="${x.page}">Trang ${x.page} · ${pageStatus[x.status].toLowerCase()}${x.doubtful ? ` · ${x.doubtful} từ cần xem` : ''}</option>`;
  const worst = suspicious(doc.pages);
  const done = p.status === 'reviewed';
  const left = doc.ocr_pages - doc.reviewed_pages;
  $('#review').innerHTML = `
    <div class="panel">
      <div class="row"><button class="quiet" id="toList">← Danh sách tài liệu</button><span class="tag" id="pageState" role="status"></span></div>
      <h2 id="pageTitle" class="after" tabindex="-1">${esc(doc.title)} · trang ${p.page}/${doc.page_count}</h2>
      <div class="row left pager"><button class="quiet" id="before"${at > 0 ? '' : ' disabled'} aria-label="Trang trước">←</button>
        <select class="field jump" id="jump" aria-label="Chọn trang">${worst.length ? `<optgroup label="Nên xem trước">${worst.map(option).join('')}</optgroup>` : ''}<optgroup label="Tất cả trang scan">${doc.pages.map(option).join('')}</optgroup></select>
        <button class="quiet" id="after"${at < pages.length - 1 ? '' : ' disabled'} aria-label="Trang sau">→</button></div>
      <div class="compare">
        <section aria-label="Ảnh trang gốc">
          <div class="row"><strong>Ảnh trang gốc</strong><span class="row"><button class="quiet" id="smaller" aria-label="Thu nhỏ ảnh">−</button><span id="zoom"></span><button class="quiet" id="larger" aria-label="Phóng to ảnh">＋</button><button class="quiet" id="turn">Xoay</button></span></div>
          <div class="scan" tabindex="0" role="region" aria-label="Ảnh trang ${p.page}, cuộn để xem"><div class="sheet"><img id="scan" alt="Ảnh scan trang ${p.page}"><span class="mark" hidden></span></div><p class="empty" id="scanState" role="status"></p></div>
        </section>
        <section aria-label="Chữ của trang">
          <div class="row"><label for="ocrText"><strong>Chữ máy đọc, sửa trực tiếp</strong></label><button class="quiet" id="restore">Lấy lại chữ máy đọc</button></div>
          <textarea class="field ocr" id="ocrText" spellcheck="false" maxlength="20000" aria-describedby="ocrHint"></textarea>
          ${p.doubtful.length ? `<p class="subtitle">Bấm một từ để thấy chỗ của nó trong ảnh và trong ô chữ:</p>
          <div class="words">${p.doubtful.map((w, i) => `<button class="quiet" data-word="${i}">${esc(w.word)}</button>`).join('')}</div>` : ''}
          <p class="notice" id="ocrHint">Đây chỉ là các từ máy tự thấy không chắc. Máy vẫn có thể sai ở chỗ khác, nhất là số và dấu, nên hãy đọc cả trang trước khi duyệt.</p>
        </section>
      </div>
      <p class="error" id="reviewError" role="alert"></p>
      <div class="row left actions"><button class="primary" id="approvePage">${done ? 'Lưu và giữ duyệt' : 'Duyệt trang này'}</button><button class="quiet" id="saveDraft">${done ? 'Bỏ duyệt trang' : 'Lưu nháp'}</button><small>Ctrl + Enter trong ô chữ để duyệt.</small></div>
    </div>
    <div class="panel"><h2>Cả tài liệu: ${doc.reviewed_pages}/${doc.ocr_pages} trang đã duyệt</h2>
      <p class="subtitle">${doc.approved ? 'Bạn đã xác nhận chữ của cả tài liệu.' : left ? `Còn ${left} trang chưa duyệt. Trang nào duyệt xong thì đưa vào tìm kiếm được ngay, không cần chờ cả tài liệu.` : 'Mọi trang đã duyệt. Xác nhận để tài liệu không còn ghi là chưa duyệt.'}
        Xác nhận chữ chưa phải là cấp quyền: tài liệu vẫn chỉ quản trị viên thấy cho đến khi được xác nhận ở mục <a href="#" data-go="access">Quyền tài liệu</a>.</p>
      <div class="row left actions"><button class="${doc.approved ? 'quiet' : 'primary'}" id="approveDoc"${left ? ' disabled' : ''}>${doc.approved ? 'Bỏ xác nhận' : 'Xác nhận cả tài liệu'}</button></div></div>`;

  const box = $('#ocrText');
  box.value = review.edits.get(editKey()) ?? p.text;
  $('#jump').value = p.page;
  $('#toList').onclick = closeDocument;
  $('#before').onclick = () => openPage(doc.document_id, pages[at - 1]);
  $('#after').onclick = () => openPage(doc.document_id, pages[at + 1]);
  $('#jump').onchange = e => openPage(doc.document_id, +e.target.value);
  $('#smaller').onclick = () => setZoom(-1);
  $('#larger').onclick = () => setZoom(1);
  $('#turn').onclick = () => { review.turns = (review.turns + 3) % 4; loadScan(); };
  $('#restore').onclick = () => { box.value = p.ocr_text; box.oninput(); box.focus(); };
  box.oninput = () => {
    box.value === p.text ? review.edits.delete(editKey()) : review.edits.set(editKey(), box.value);
    showState();
  };
  box.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); savePage('reviewed'); } };
  $$('[data-word]').forEach(b => b.onclick = () => pointTo(+b.dataset.word));
  $('#approvePage').onclick = () => savePage('reviewed');
  $('#saveDraft').onclick = () => savePage('draft');
  $('#approveDoc').onclick = () => change(async () => {
    await api(`${ADMIN}/documents/${encodeURIComponent(doc.document_id)}/approve`, sendJson('POST', { approved: !doc.approved }));
    await openPage(doc.document_id, p.page);
  });
  setZoom(0);
  loadScan();
  showState();
}

function showState() {
  const { page: p } = review;
  const text = $('#ocrText').value;
  $('#pageState').textContent = pageStatus[p.status] + (review.edits.has(editKey()) ? ' · có sửa đổi chưa lưu' : '');
  $('#restore').disabled = text === p.ocr_text;
  const places = align(p.ocr_text, text);
  $$('[data-word]').forEach((b, i) => {
    const edited = places(p.doubtful[i].start) < 0;
    b.classList.toggle('edited', edited);
    b.setAttribute('aria-label', p.doubtful[i].word + (edited ? ', đã sửa' : ''));
  });
}

async function savePage(status) {
  const { doc, page: p } = review;
  const text = $('#ocrText').value;
  const next = status === 'reviewed' && p.status !== 'reviewed' ? nextToReview() : undefined;
  await change(async () => {
    await api(pageUrl(doc.document_id, p.page), sendJson('PUT', { text, status }));
    const key = `${doc.document_id}/${p.page}`;
    if (review.edits.get(key) === text) review.edits.delete(key); // Gõ thêm trong lúc gửi thì vẫn giữ.
    await openPage(doc.document_id, next ?? p.page);
  });
}
// Khóa các nút trong lúc gửi để không gửi hai lần; lỗi thì chữ đang sửa vẫn còn trong ô.
async function change(action) {
  const buttons = ['#approvePage', '#saveDraft', '#approveDoc'].map($).filter(b => !b.disabled);
  if (!buttons.length) return;
  buttons.forEach(b => b.disabled = true);
  $('#reviewError').textContent = '';
  try { await action(); }
  catch (e) { if ($('#reviewError')) $('#reviewError').textContent = `Chưa lưu được. ${e.message}`; }
  buttons.forEach(b => b.disabled = false);
}

// ---------- Ảnh trang ----------
function setZoom(step) {
  const at = Math.max(0, ZOOMS.indexOf(review.zoom)) + step;
  review.zoom = ZOOMS[Math.min(ZOOMS.length - 1, Math.max(0, at))];
  save('scan-zoom', review.zoom);
  $('.sheet').style.width = review.zoom + '%';
  $('#zoom').textContent = review.zoom + '%';
  $('#smaller').disabled = review.zoom === ZOOMS[0];
  $('#larger').disabled = review.zoom === ZOOMS.at(-1);
}
function loadScan() {
  const url = `${pageUrl(review.doc.document_id, review.page.page)}/image?turns=${review.turns}`;
  const image = $('#scan');
  $('.mark').hidden = true;
  $('.sheet').hidden = true;
  $('#scanState').textContent = 'Đang tải ảnh trang…';
  image.onload = () => { $('.sheet').hidden = false; $('#scanState').textContent = ''; };
  // Thẻ img không cho biết lý do hỏng, nên hỏi lại máy chủ để lấy thông báo.
  image.onerror = () => api(url).catch(e => { if (image.isConnected) $('#scanState').textContent = e.message; });
  image.src = url;
}

// ---------- Từ máy không chắc ----------
function pointTo(i) {
  const { word, start, box } = review.page.doubtful[i];
  const mark = $('.mark'), scan = $('.scan');
  mark.hidden = review.turns !== review.page.turns; // Tọa độ chỉ đúng ở góc xoay lúc OCR.
  if (!mark.hidden) {
    const [left, top, width, height] = box.map(v => v * 100);
    mark.style.cssText = `left:${left}%;top:${top}%;width:${width}%;height:${height}%`;
    scan.scrollTo(mark.offsetLeft - scan.clientWidth / 2, mark.offsetTop - scan.clientHeight / 2);
  }
  const text = $('#ocrText');
  const at = align(review.page.ocr_text, text.value)(start);
  if (at < 0) return;
  text.focus({ preventScroll: true });
  text.setSelectionRange(at, at + word.length);
  text.scrollTop = heightBefore(text, at) - text.clientHeight / 2;
}
// Trình duyệt không cho biết vị trí con trỏ trong textarea, nên đo bằng một bản sao chỉ chứa phần chữ phía trước.
function heightBefore(text, at) {
  const copy = text.cloneNode();
  copy.removeAttribute('id');
  copy.value = text.value.slice(0, at);
  copy.style.cssText = 'position:absolute;visibility:hidden;min-height:0;height:0';
  copy.style.width = text.offsetWidth + 'px';
  text.after(copy);
  const height = copy.scrollHeight;
  copy.remove();
  return height;
}
// Đổi vị trí trong chữ máy đọc thành vị trí trong chữ đang sửa, bằng dãy từ chung dài nhất; -1 nếu từ đó đã bị sửa.
function align(before, after) {
  const a = [...before.matchAll(/\S+/g)], b = [...after.matchAll(/\S+/g)];
  const width = b.length + 1, common = new Uint16Array((a.length + 1) * width);
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--)
    common[i * width + j] = a[i][0] === b[j][0] ? common[(i + 1) * width + j + 1] + 1 : Math.max(common[(i + 1) * width + j], common[i * width + j + 1]);
  const moved = a.map(() => -1);
  for (let i = 0, j = 0; i < a.length && j < b.length;) {
    if (a[i][0] === b[j][0]) moved[i++] = b[j++].index;
    else if (common[(i + 1) * width + j] >= common[i * width + j + 1]) i++;
    else j++;
  }
  return start => {
    const i = a.findLastIndex(word => word.index <= start);
    return i < 0 || moved[i] < 0 ? -1 : moved[i] + start - a[i].index;
  };
}

window.addEventListener('beforeunload', e => { if (review.edits.size) e.preventDefault(); });
