'use strict';
// Trang hỏi đáp gọi /api/v1/chat/stream, hai trang quản trị ở review.js và access.js. Các trang còn lại là minh họa và luôn được ghi rõ như vậy.

const APP = 'UTT Research AI';
const ASSISTANT = 'Trợ lý UTT';
const USER = { short: 'Phúc', full: 'Phúc Đào', initials: 'PĐ', role: 'Sinh viên' };

const $ = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const read = (k, d) => { try { return JSON.parse(localStorage.getItem('utt-' + k)) ?? d; } catch { return d; } };
const save = (k, v) => { try { localStorage.setItem('utt-' + k, JSON.stringify(v)); return true; } catch { return false; } };

// ---------- Biểu tượng ----------
const paths = {
  home: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>',
  chat: '<rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 8V4M9 13v1.5M15 13v1.5M1.5 12.5v3M22.5 12.5v3"/>',
  library: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
  reading: '<path d="M12 6.5C10 5 7 4.5 3 4.5v14c4 0 7 .5 9 2 2-1.5 5-2 9-2v-14c-4 0-7 .5-9 2zM12 6.5v14"/>',
  regulations: '<rect x="5" y="5" width="14" height="16" rx="2"/><path d="M9 3h6v4H9zM9 12h6M9 16h6"/>',
  topic: '<path d="M9 17c0-2.2-3-3.5-3-7.5a6 6 0 0 1 12 0c0 4-3 5.3-3 7.5zM9.5 20.5h5"/>',
  projects: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 3h8.5A1.5 1.5 0 0 1 21 9.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5zM8 12v4M12 12v2M16 12v5"/>',
  survey: '<path d="M3 6l1.5 1.5L7 4.5M3 12l1.5 1.5L7 10.5M3 18l1.5 1.5L7 16.5M11 6h10M11 12h10M11 18h10"/>',
  history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  settings: '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="3"/><circle cx="8" cy="17" r="3"/>',
};
const icon = id => `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">${paths[id]}</svg>`;

// ---------- Danh mục ----------
// Bảy chức năng CN-01 đến CN-07 trong doc/project.md mục 4: [mã trang, tên, tên trên menu, mô tả ngắn, mô tả đầy đủ]
const features = [
  ['chat', 'Trợ lý nghiên cứu AI', 'Trợ lý nghiên cứu AI', 'Hỏi đáp có trích dẫn nguồn', 'Trả lời ngắn dựa trên tài liệu trong kho, kèm câu nguyên văn và trang nguồn. Mỗi câu hỏi được xử lý riêng.'],
  ['library', 'Tìm kiếm tài liệu khoa học', 'Tìm kiếm tài liệu', 'Theo lĩnh vực, tác giả, năm, ngôn ngữ', 'Tìm kiếm ngữ nghĩa và từ khóa, lọc theo lĩnh vực, tác giả, năm xuất bản, ngôn ngữ; tài liệu tiếng Việt và tiếng Anh.'],
  ['reading', 'Đọc và phân tích tài liệu', 'Đọc & phân tích tài liệu', 'Tóm tắt, so sánh, bảng tổng quan', 'Tóm tắt bài báo, phân tích phương pháp, trích xuất kết quả, so sánh tài liệu và lập bảng tổng quan nghiên cứu.'],
  ['regulations', 'Tra cứu quy định và biểu mẫu UTT', 'Quy định & biểu mẫu UTT', 'Quyết định, quy trình, hồ sơ NCKH', 'Tra cứu quyết định, quy trình NCKH, biểu mẫu, hồ sơ đăng ký, xét duyệt và nghiệm thu đề tài.'],
  ['topic', 'Hỗ trợ xây dựng đề tài', 'Xây dựng đề tài', 'Câu hỏi, mục tiêu, khung đề cương', 'Gợi ý hướng nghiên cứu, câu hỏi nghiên cứu, mục tiêu, phương pháp và khung đề cương có căn cứ.'],
  ['projects', 'Quản lý dự án nghiên cứu', 'Quản lý dự án', 'Nhiệm vụ, tài liệu, tiến độ', 'Quản lý đề tài, nhiệm vụ, checklist, tài liệu và tiến độ nghiên cứu.'],
  ['survey', 'Thiết kế khảo sát', 'Thiết kế khảo sát', 'Bảng hỏi, thang đo, câu hỏi gợi ý', 'Xây dựng bảng hỏi, thiết kế thang đo và hỗ trợ lựa chọn câu hỏi khảo sát.'],
];
const nav = [
  'KHÔNG GIAN LÀM VIỆC', ['home', 'Tổng quan'],
  'CHỨC NĂNG', ...features.map(f => [f[0], f[2]]),
  'HỆ THỐNG', ['history', 'Lịch sử trò chuyện'], ['settings', 'Cài đặt'],
];
const stages = ['Hình thành ý tưởng', 'Tổng quan tài liệu', 'Thiết kế & thu thập dữ liệu', 'Phân tích dữ liệu', 'Viết & phản biện', 'Nghiệm thu & công bố'];

// Dữ liệu minh họa, không phải tài liệu thật
const papers = [
  { title: 'Computer Vision phát hiện vết nứt mặt đường', field: 'Đường bộ', author: 'Tác giả mẫu A', year: 2024, lang: 'Tiếng Việt' },
  { title: 'Ứng dụng BIM trong quản lý thi công', field: 'Quản lý xây dựng', author: 'Tác giả mẫu B', year: 2023, lang: 'Tiếng Việt' },
  { title: 'Phân tích độ bền vật liệu bê tông', field: 'Vật liệu', author: 'Tác giả mẫu C', year: 2022, lang: 'Tiếng Việt' },
  { title: 'Sample paper: traffic demand forecasting', field: 'Vận tải', author: 'Sample author D', year: 2024, lang: 'Tiếng Anh' },
];
const rules = [
  { title: 'Quy định hoạt động nghiên cứu khoa học', kind: 'Quyết định', stage: 'Quy định chung' },
  { title: 'Đăng ký đề tài NCKH sinh viên', kind: 'Quy trình', stage: 'Đăng ký' },
  { title: 'Thuyết minh đề tài cấp cơ sở', kind: 'Biểu mẫu', stage: 'Đăng ký' },
  { title: 'Xét duyệt đề tài', kind: 'Quy trình', stage: 'Xét duyệt' },
  { title: 'Nghiệm thu đề tài nghiên cứu', kind: 'Quy trình', stage: 'Nghiệm thu' },
];
const catalogs = {
  library: { data: papers, filters: [['field', 'Lĩnh vực'], ['author', 'Tác giả'], ['year', 'Năm'], ['lang', 'Ngôn ngữ']], line: x => `${x.field} · ${x.author} · ${x.year} · ${x.lang}` },
  regulations: { data: rules, filters: [['kind', 'Loại văn bản'], ['stage', 'Giai đoạn']], line: x => `${x.kind} · ${x.stage} · Cần xác minh` },
};
const analyses = {
  'Tóm tắt': ['Nội dung chính', 'Trang nguồn'],
  'Phân tích phương pháp': ['Phương pháp', 'Dữ liệu', 'Trang nguồn'],
  'Trích xuất kết quả': ['Kết quả', 'Điều kiện', 'Trang nguồn'],
  'So sánh tài liệu': ['Vấn đề', 'Phương pháp', 'Kết quả', 'Trang nguồn'],
  'Bảng tổng quan': ['Vấn đề', 'Phương pháp', 'Dữ liệu', 'Kết quả', 'Hạn chế'],
};
const outlineFields = [
  ['idea', 'Hướng nghiên cứu', 'Ví dụ: phát hiện vết nứt mặt đường bằng ảnh'],
  ['problem', 'Vấn đề cần giải quyết', 'Vì sao cần nghiên cứu?'],
  ['question', 'Câu hỏi nghiên cứu', 'Một câu hỏi có thể kiểm chứng được'],
  ['goal', 'Mục tiêu', 'Kết quả cần đạt'],
  ['method', 'Phương pháp và dữ liệu', 'Cách làm, nguồn dữ liệu, cách đánh giá'],
];
const scales = {
  'Mức độ đồng ý': ['Rất không đồng ý', 'Không đồng ý', 'Trung lập', 'Đồng ý', 'Rất đồng ý'],
  'Mức độ hài lòng': ['Rất không hài lòng', 'Không hài lòng', 'Bình thường', 'Hài lòng', 'Rất hài lòng'],
  'Tần suất': ['Không bao giờ', 'Hiếm khi', 'Thỉnh thoảng', 'Thường xuyên', 'Luôn luôn'],
  'Mức độ quan trọng': ['Không quan trọng', 'Ít quan trọng', 'Trung bình', 'Quan trọng', 'Rất quan trọng'],
};
const questionTypes = ['Văn bản', 'Trắc nghiệm', 'Có/Không', ...Object.keys(scales)];
const questionBank = [
  ['Bạn tìm tài liệu nghiên cứu thường xuyên đến mức nào?', 'Tần suất'],
  ['Tôi dễ dàng tìm được tài liệu phù hợp với đề tài của mình.', 'Mức độ đồng ý'],
  ['Bạn hài lòng đến mức nào với công cụ tra cứu đang dùng?', 'Mức độ hài lòng'],
  ['Việc câu trả lời có trích dẫn nguồn quan trọng với bạn đến mức nào?', 'Mức độ quan trọng'],
  ['Khó khăn lớn nhất của bạn khi tìm tài liệu là gì?', 'Văn bản'],
];

// ---------- Trạng thái ----------
let page = 'home';
let messages = [];
let current = null; // phiên đang mở trong lịch sử
let files = [];
const history = read('history', []);
const sampleTasks = ['Xác định câu hỏi nghiên cứu', 'Tìm và đọc tài liệu liên quan', 'Hoàn thiện đề cương nghiên cứu', 'Chuẩn bị dữ liệu thí nghiệm', 'Phân tích và viết báo cáo'].map((t, i) => ({ t, done: i < 2 }));
// Bản trước lưu đề tài là chuỗi và chỉ có một checklist chung cho đề tài đầu tiên
const projects = read('projects', [{ name: 'AI phát hiện vết nứt mặt đường', tasks: sampleTasks, docs: [] }])
  .map((p, i) => typeof p === 'string' ? { name: p, tasks: i === 0 ? read('tasks', sampleTasks) : [], docs: [] } : p);
let open = 0; // đề tài đang mở
const survey = read('survey', { title: '', questions: [] });
const progress = p => p.tasks.length ? Math.round(p.tasks.filter(t => t.done).length / p.tasks.length * 100) : null;
const progressText = p => p.tasks.length ? `${p.tasks.filter(t => t.done).length}/${p.tasks.length} nhiệm vụ · ${progress(p)}%` : 'Chưa có nhiệm vụ';

// ---------- Khối dùng chung ----------
const head = (title, desc) => `<div class="crumb"><strong>${APP} / ${esc(title)}</strong><span>Không gian nghiên cứu</span></div>
  <h1 class="title" tabindex="-1">${esc(title)}</h1><p class="subtitle">${esc(desc)}</p>`;
const tile = ([id, title, , short]) => `<button class="tool" data-go="${id}"><span class="tile">${icon(id)}</span><span><strong>${title}</strong><small>${short}</small></span></button>`;
const featureHead = id => { const f = features.find(x => x[0] === id); return head(f[1], f[4]); };
const options = (list, value) => list.map(o => `<option${o === value ? ' selected' : ''}>${esc(o)}</option>`).join('');
const bar = p => `<div class="progress"><span style="width:${progress(p) ?? 0}%"></span></div>`;
const composer = () => `<form class="composer" id="composer">
  <textarea id="prompt" aria-label="Câu hỏi" placeholder="Hỏi về tài liệu, đề tài hoặc quy định nghiên cứu..." required></textarea>
  <div class="row"><div class="row">
    <input type="file" id="attach" class="attach-input" accept=".pdf,.docx,.csv,.txt" multiple><label class="attach" for="attach">＋ Đính kèm</label>
    <span class="attach">Tri thức UTT</span><span id="filelabel" class="files"></span>
  </div><button class="send">Gửi câu hỏi</button></div></form>`;

// ---------- Các trang ----------
const views = {
  home: () => head('Không gian nghiên cứu của bạn', `Chào ${USER.short}! Hôm nay bạn muốn nghiên cứu điều gì?`) + `
    <div class="dashboard"><div>
      <section class="hero"><div class="pill">${ASSISTANT} · Demo</div>
        <h2>Biến ý tưởng thành nghiên cứu khoa học.</h2>
        <p>Hỏi đáp tài liệu, khám phá tri thức và tìm bước tiếp theo cho đề tài của bạn.</p>${composer()}
        <div class="chips">
          <button class="chip" data-prompt="Gợi ý đề tài AI trong công trình giao thông">Gợi ý đề tài AI</button>
          <button class="chip" data-prompt="Tìm tài liệu về BIM trong xây dựng">Tìm tài liệu BIM</button>
          <button class="chip" data-prompt="Quy trình đăng ký NCKH sinh viên UTT?">Quy trình NCKH</button>
        </div></section>
      <div class="sectiontitle"><h2>Công cụ nghiên cứu</h2><button class="link" data-go="tools">Xem tất cả</button></div>
      <div class="grid">${features.slice(1).map(tile).join('')}</div></div>
    <div class="rail">
      <section class="railcard"><h2>Dự án đang thực hiện</h2>
        ${projects.length ? `<div class="project"><small>Lưu trên trình duyệt này</small><strong>${esc(projects[0].name)}</strong>
          ${bar(projects[0])}<div class="row"><span>Tiến độ</span><b>${progressText(projects[0])}</b></div></div>
        <div class="next"><b>VIỆC TIẾP THEO</b><p>${esc(projects[0].tasks.find(t => !t.done)?.t || (projects[0].tasks.length ? 'Đã xong mọi nhiệm vụ' : 'Thêm nhiệm vụ đầu tiên'))}</p><button class="link" data-go="projects">Mở dự án</button></div>`
        : '<div class="empty">Chưa có đề tài.</div><button class="link" data-go="projects">Tạo đề tài</button>'}</section>
      <section class="railcard"><h2>Vòng đời nghiên cứu</h2><ul class="timeline">${stages.map((s, i) => `<li class="${i < 2 ? 'done' : i === 2 ? 'current' : ''}"${i === 2 ? ' aria-current="step"' : ''}><i aria-hidden="true">${i < 2 ? '✓' : i === 2 ? '●' : '○'}</i>${s}</li>`).join('')}</ul></section>
    </div></div>
    <p class="footnote">Giao diện thử nghiệm · Trang hỏi đáp tìm nguồn trong kho thử rồi nhờ mô hình AI viết câu trả lời. Các công cụ khác dùng dữ liệu minh họa.</p>`,

  chat: () => featureHead('chat') + `
    <div class="panel"><div class="row"><span class="tag" id="scope">Đang kiểm tra kho…</span><button class="link" data-go="chat" data-new>Trò chuyện mới</button></div>
      <div class="messages" role="log" aria-label="Nội dung trò chuyện" tabindex="0">${messageList()}</div>${composer()}</div>`,

  library: () => catalogView('library'),
  regulations: () => catalogView('regulations'),

  reading: () => featureHead('reading') + `
    <form class="panel" id="readingForm"><h2>Chọn tài liệu</h2><div class="notice">Danh mục minh họa. Khi có backend, bạn chọn từ tài liệu mình được phép xem.</div>
      ${papers.map((p, i) => `<label class="check"><input type="checkbox" name="doc" value="${i}">${esc(p.title)}</label>`).join('')}
      <h2>Chọn việc cần làm</h2><select class="field" id="analysisKind" aria-label="Việc cần làm">${options(Object.keys(analyses))}</select>
      <button class="primary">Xem khung kết quả</button><p id="readingError" class="error" role="alert"></p></form>
    <div id="readingResult" aria-live="polite"></div>`,

  topic: () => featureHead('topic') + `
    <form class="panel" id="topicForm"><h2>Ý tưởng của bạn</h2>
      ${outlineFields.map(([id, label, hint]) => `<label class="stack">${label}<textarea class="field" name="${id}" rows="2" placeholder="${hint}"></textarea></label>`).join('')}
      <div class="row"><button class="primary">Tạo khung đề cương</button><button type="button" class="link" data-prompt="Gợi ý đề tài AI trong công trình giao thông">Hỏi trợ lý gợi ý hướng</button></div></form>
    <div class="panel" id="topicResult" hidden><h2>Khung đề cương</h2><div class="notice">Khung này ghép từ nội dung bạn nhập, chưa có gợi ý của AI và chưa có tài liệu làm căn cứ.</div>
      <pre id="outlineText"></pre><button class="link" id="downloadOutline">Tải TXT</button></div>`,

  projects: () => {
    const p = projects[open];
    return featureHead('projects') + `
    <div class="panel"><div class="row"><h2>Đề tài</h2><button class="primary" id="newProject">＋ Tạo đề tài</button></div>
      ${projects.map((x, i) => `<button class="item pick" data-project="${i}" aria-pressed="${i === open}"><strong>${esc(x.name)}</strong><small>${progressText(x)}</small></button>`).join('') || '<div class="empty">Chưa có đề tài. Tạo đề tài đầu tiên để thêm nhiệm vụ và tài liệu.</div>'}</div>
    ${p ? `<div class="panel"><div class="row"><h2>${esc(p.name)}</h2><button class="quiet" id="deleteProject">Xóa đề tài</button></div>${bar(p)}<p class="subtitle">${progressText(p)}</p>
      <h2>Nhiệm vụ</h2>
      ${p.tasks.map((t, i) => `<div class="check ${t.done ? 'done' : ''}"><label><input type="checkbox" data-task="${i}" ${t.done ? 'checked' : ''}><span>${esc(t.t)}</span></label><button class="quiet" data-drop="tasks" data-i="${i}" aria-label="Xóa nhiệm vụ ${esc(t.t)}">Xóa</button></div>`).join('')}
      <form id="taskForm" class="row grow"><input class="field" id="taskName" aria-label="Nhiệm vụ mới" placeholder="Thêm nhiệm vụ..." required><button class="primary">Thêm</button></form>
      <h2>Tài liệu</h2>
      ${p.docs.map((d, i) => `<div class="check"><span>${esc(d)}</span><button class="quiet" data-drop="docs" data-i="${i}" aria-label="Gỡ tài liệu ${esc(d)}">Gỡ</button></div>`).join('')}
      ${papers.some(d => !p.docs.includes(d.title)) ? `<form id="docForm" class="row grow"><select class="field" id="docName" aria-label="Tài liệu mẫu">${options(papers.map(d => d.title).filter(d => !p.docs.includes(d)))}</select><button class="primary">Gắn tài liệu</button></form>` : ''}
      <p class="subtitle">Danh sách tài liệu là dữ liệu minh họa.</p></div>` : ''}`;
  },

  survey: () => featureHead('survey') + `
    <div class="panel"><h2>Bảng hỏi</h2><input id="surveyTitle" class="field" aria-label="Tên khảo sát" placeholder="Tên khảo sát" value="${esc(survey.title)}">
      <div id="questions">${survey.questions.map(questionView).join('') || '<div class="empty">Chưa có câu hỏi. Thêm câu mới hoặc chọn từ danh sách câu hỏi mẫu bên dưới.</div>'}</div>
      <div class="row actions"><button class="primary" id="addQuestion">＋ Thêm câu hỏi</button><button class="link" id="exportSurvey"${survey.questions.length ? '' : ' disabled'}>Tải bảng hỏi (JSON)</button></div></div>
    <div class="panel"><h2>Câu hỏi mẫu</h2><p class="subtitle">Bộ câu hỏi soạn sẵn về nhu cầu tra cứu tài liệu, chưa phải gợi ý của AI.</p>
      ${questionBank.map(([q, type], i) => `<div class="check"><span>${q}<small>${type}</small></span><button class="link" data-bank="${i}">Thêm</button></div>`).join('')}</div>`,

  tools: () => head('Công cụ nghiên cứu', 'Bảy chức năng hỗ trợ nghiên cứu khoa học.') + `
    <div class="grid after">${features.map(tile).join('')}</div>`,

  history: () => head('Lịch sử trò chuyện', 'Các phiên được lưu trên trình duyệt này.') + `
    <div class="panel">${history.length
      ? history.map((x, i) => `<div class="item"><h3>${esc(x.q)}</h3><p>${esc(x.date)}</p><button class="link" data-history="${i}">Tiếp tục</button></div>`).join('')
      : '<div class="empty">Chưa có cuộc trò chuyện.</div>'}</div>`,

  settings: () => head('Cài đặt', 'Tùy chọn giao diện và môi trường demo.') + `
    <div class="panel"><h2>Giao diện</h2><button class="primary" id="switchTheme">Đổi sáng/tối</button>
      <h2>Mô hình AI</h2><p>Qwen3-4B-Instruct-2507 chạy cục bộ · Tìm kiếm kết hợp BM25 và FAISS</p>
      <div class="notice">Câu hỏi và tài liệu không gửi ra ngoài máy chủ. Mô hình chưa bật thì trang hỏi đáp vẫn chỉ ra nguồn.</div></div>`,
};

// Nhãn theo doc/requirements.md mục 3
const statusLabels = {
  SUFFICIENT: 'Đủ căn cứ', PARTIAL: 'Căn cứ một phần', NEEDS_CLARIFICATION: 'Cần làm rõ',
  INSUFFICIENT: 'Không đủ căn cứ', CONFLICTING: 'Nguồn mâu thuẫn',
};
const messageList = () => messages.length ? messages.map(messageView).join('')
  : `<div class="bubble bot"><b>${ASSISTANT}</b>Xin chào! Hãy hỏi về nội dung tài liệu trong kho. Tôi tìm các đoạn liên quan, viết câu trả lời ngắn và dẫn tới đúng trang nguồn. Mỗi câu có thể mất hơn một phút. Hãy hỏi đủ ý trong một câu, vì tôi chưa nhớ được các câu trước.</div>`;
function messageView(m) {
  if (m.role !== 'bot') return `<div class="bubble user">${esc(m.text)}</div>`;
  const sources = m.sources || [];
  const list = sources.length ? `<ol class="sources">${sources.map(sourceView).join('')}</ol>` : '';
  const claims = `<ul class="claims">${(m.claims || []).map(c => claimView(c, sources)).join('')}</ul>`;
  const missing = m.missing ? `<p class="missing">Chưa có trong nguồn: ${esc(m.missing)}</p>` : '';
  // Có câu trả lời thì lời nhắc đứng sau; không có thì lời nhắc chính là nội dung.
  const text = (m.claims || []).length ? `${claims}${missing}<p class="caution">${esc(m.text)}</p>` : esc(m.text);
  const body = {
    loading: `${claims}<span class="step">${esc(m.text)}</span>${list}<div class="source"><button class="quiet" data-cancel>Dừng</button></div>`,
    done: `<span class="tag">${statusLabels[m.status] || 'Chỉ tìm nguồn'}</span><br>${text}${list}`,
    stopped: text + list,
    error: esc(m.text),
  }[m.state] ?? `${esc(m.text)}<div class="source">Câu trả lời mẫu của bản demo cũ, không có nguồn.</div>`;
  return `<div class="bubble bot"${m.state === 'error' ? ' role="alert"' : ''}><b>${ASSISTANT}</b>${body}</div>`;
}
// Số trong ngoặc là số thứ tự của nguồn trong danh sách bên dưới, bấm vào thì mở trang nguồn.
function claimView(claim, sources) {
  const i = sources.findIndex(s => s.chunk_id === claim.chunk_id);
  const where = i < 0 ? '' : `${sources[i].source_name}, trang ${sources[i].page}`;
  return `<li>${esc(claim.text)}`
    + (i < 0 ? '' : ` <a class="cite" href="${esc(sources[i].url)}" target="_blank" rel="noopener" title="${esc(where)}" aria-label="Nguồn ${i + 1}: ${esc(where)}">[${i + 1}]</a>`)
    + (claim.quote ? `<small class="quote">Trong nguồn: “${esc(claim.quote)}”</small>` : '') + '</li>';
}
const ocrNotes = {
  needs_review: ' <small>(chữ đọc từ ảnh scan, có thể sai dấu và số; hãy xem trang gốc)</small>',
  reviewed: ' <small>(chữ đọc từ ảnh scan, đã có người đối chiếu)</small>',
};
const sourceView = s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.source_name)}, trang ${esc(s.page)}</a>`
  + (s.verification_status === 'approved' ? '' : ' <small>(tài liệu chưa duyệt)</small>')
  + (ocrNotes[s.quality_status] || '')
  + (s.excerpt ? `<details><summary>Xem đoạn trích</summary><p>${esc(s.excerpt)}</p></details>` : '') + '</li>';
function catalogView(id) {
  const { data, filters } = catalogs[id];
  return featureHead(id) + `<div class="panel"><div class="notice">Danh mục minh họa; chưa phải tài liệu hoặc văn bản chính thức.</div>
    <input class="field" id="search" type="search" aria-label="Tìm theo từ khóa" placeholder="Tìm theo từ khóa...">
    <div class="filters">${filters.map(([key, label]) => `<label class="stack">${label}<select class="field" data-filter="${key}"><option value="">Tất cả</option>${options([...new Set(data.map(x => x[key]))].sort())}</select></label>`).join('')}</div>
    <div id="results" aria-live="polite">${listing(id, data)}</div></div>`;
}
function listing(id, data) {
  return `<p class="subtitle">${data.length} kết quả</p>` + data.map(x => `<div class="item"><h3>${esc(x.title)}</h3><p>${esc(catalogs[id].line(x))}</p><button class="link" data-prompt="${esc('Tìm hiểu ' + x.title)}">Hỏi trợ lý</button></div>`).join('');
}
function questionView(q, i) {
  const n = survey.questions.length;
  return `<fieldset class="item question" data-q="${i}"><legend>Câu ${i + 1}</legend>
    <input class="field" data-key="text" aria-label="Nội dung câu ${i + 1}" placeholder="Nội dung câu hỏi" value="${esc(q.text)}">
    <select class="field" data-key="type" aria-label="Loại câu ${i + 1}">${options(questionTypes, q.type)}</select>
    ${q.type === 'Trắc nghiệm' ? `<input class="field" data-key="choices" aria-label="Các lựa chọn của câu ${i + 1}" placeholder="Các lựa chọn, cách nhau bằng dấu chấm phẩy" value="${esc(q.choices || '')}">` : ''}
    ${scales[q.type] ? `<ol class="scale">${scales[q.type].map(s => `<li>${s}</li>`).join('')}</ol>` : ''}
    <div class="row left"><button class="quiet" data-move="-1"${i === 0 ? ' disabled' : ''} aria-label="Đưa câu ${i + 1} lên">↑ Lên</button><button class="quiet" data-move="1"${i === n - 1 ? ' disabled' : ''} aria-label="Đưa câu ${i + 1} xuống">↓ Xuống</button><button class="quiet" data-move="0" aria-label="Xóa câu ${i + 1}">Xóa</button></div></fieldset>`;
}
const surveyExport = () => ({
  title: survey.title,
  questions: survey.questions.map(q => ({
    question: q.text, type: q.type,
    options: scales[q.type] || (q.type === 'Có/Không' ? ['Có', 'Không'] : q.type === 'Trắc nghiệm' ? (q.choices || '').split(';').map(s => s.trim()).filter(Boolean) : []),
  })),
});
const outline = data => outlineFields.map(([id, label], i) => `${i + 1}. ${label}\n${data.get(id).trim() || '[cần bổ sung]'}`).join('\n\n')
  + '\n\n6. Tổng quan tài liệu\n[cần bổ sung nguồn đã đọc]\n\n7. Kế hoạch thực hiện\n[cần bổ sung]';

// ---------- Hỏi đáp qua API ----------
let pending = null; // yêu cầu đang chạy, để hủy được

async function call(path, options) {
  if (location.protocol === 'file:') throw new Error('Trang đang mở trực tiếp từ tệp nên không gọi được máy chủ. Hãy chạy máy chủ rồi mở http://127.0.0.1:8000.');
  let response;
  try { response = await fetch(path, options); }
  catch (e) { if (e.name === 'AbortError') throw e; throw new Error('Không kết nối được máy chủ. Hãy kiểm tra máy chủ còn chạy không rồi gửi lại.'); }
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.error?.message || SERVER_ERROR);
  return response;
}
const SERVER_ERROR = 'Máy chủ gặp lỗi. Hãy thử lại sau.';
async function api(path, options) {
  const response = await call(path, options);
  try { return await response.json(); } catch (e) { if (e.name === 'AbortError') throw e; throw new Error(SERVER_ERROR); }
}
// Máy chủ trả dần, mỗi dòng một JSON.
async function stream(path, options, onEvent) {
  const reader = (await call(path, options)).body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      const lines = (rest + value).split('\n');
      rest = lines.pop();
      lines.filter(Boolean).forEach(line => onEvent(JSON.parse(line)));
    }
  } catch (e) { if (e.name === 'AbortError') throw e; throw new Error('Mất kết nối khi đang nhận câu trả lời. Hãy gửi lại câu hỏi.'); }
}
const ADMIN = '/api/v1/admin';
const sendJson = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
async function showAdminPages() {
  // Chưa có máy chủ thì chỉ thiếu các mục này; trang hỏi đáp tự báo lỗi kết nối.
  const { role } = await api('/api/v1/me').catch(() => ({}));
  if (role !== 'admin') return;
  USER.role = 'Quản trị viên';
  nav.push('QUẢN TRỊ KHO', ['review', 'Duyệt chữ OCR'], ['access', 'Quyền tài liệu']);
  showNav();
}
async function showScope() {
  let text;
  try { text = `Kho thử: ${(await api('/api/v1/documents')).total} tài liệu bạn được xem`; } catch { text = 'Chưa kết nối được kho'; }
  if ($('#scope')) $('#scope').textContent = text;
}
// Không lưu chữ của tài liệu: quyền xem có thể bị thu hồi sau này.
const without = (key, items) => (items || []).map(({ [key]: _, ...rest }) => rest);
const saveHistory = () => save('history', history.map(h => ({ ...h, messages: h.messages.map(m => m.sources ? { ...m, sources: without('excerpt', m.sources), claims: without('quote', m.claims) } : m) })));

function stop() { pending?.abort(); pending = null; }
function newChat() { stop(); messages = []; current = null; files = []; }
async function send(q) {
  q = q.trim();
  if (!q || pending) return;
  const request = pending = new AbortController();
  const list = messages;
  const reply = { role: 'bot', state: 'loading', text: 'Đang tìm trong kho tài liệu…' };
  list.push({ role: 'user', text: q + (files.length ? '\nTệp đính kèm (chưa xử lý): ' + files.join(', ') : '') }, reply);
  files = [];
  if (!current) { current = { q, date: new Date().toLocaleDateString('vi-VN') }; history.unshift(current); history.splice(30); }
  current.messages = list;
  go('chat');
  $('#prompt').focus();
  // Chỉ vẽ lại phần tin nhắn, để không mất chữ người dùng đang gõ.
  const shown = () => page === 'chat' && messages === list;
  const redraw = () => { if (shown()) { $('.messages').innerHTML = messageList(); $('.messages').lastElementChild.scrollIntoView({ block: 'nearest' }); } };
  const step = text => { reply.text = text; if (shown()) $('.messages').lastElementChild.querySelector('.step').textContent = text; };
  const handlers = {
    sources: ({ response }) => {
      Object.assign(reply, { sources: response.evidence, claims: [], text: `Đã tìm thấy ${response.evidence.length} đoạn. Mô hình AI đang đọc nguồn…` });
      redraw();
    },
    reading: ({ done, total }) => step(done < total ? `Mô hình AI đang đọc nguồn (${Math.floor(100 * done / total)}%)…` : 'Mô hình AI đang viết câu trả lời…'),
    claim: ({ claim }) => {
      reply.claims.push(claim);
      if (shown()) $('.messages').lastElementChild.querySelector('.claims').insertAdjacentHTML('beforeend', claimView(claim, reply.sources));
      step('Đang viết tiếp…');
    },
    done: ({ response: r }) => Object.assign(reply, { state: 'done', status: r.status, claims: r.answer || [], missing: r.missing, text: r.notice, sources: r.evidence }),
  };
  try {
    await stream('/api/v1/chat/stream', { ...sendJson('POST', { question: q }), signal: request.signal }, event => handlers[event.type]?.(event));
    if (reply.state === 'loading') throw new Error('Máy chủ dừng trước khi trả lời xong. Hãy gửi lại câu hỏi.');
  } catch (e) {
    Object.assign(reply, e.name === 'AbortError' ? { state: 'stopped', text: 'Đã dừng.' } : { state: 'error', text: e.message });
  }
  if (pending === request) pending = null;
  saveHistory();
  redraw();
}

// ---------- Điều hướng ----------
function setMenu(open) {
  $('#sidebar').classList.toggle('open', open);
  $('#scrim').hidden = !open;
  $('#menu').setAttribute('aria-expanded', open);
}
function markNav() {
  $$('.nav').forEach(b => {
    const on = b.dataset.go === page;
    b.classList.toggle('active', on);
    on ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
  });
}
function showNav() {
  $('#nav').innerHTML = nav.map(n => typeof n === 'string' ? `<div class="group">${n}</div>` : `<button class="nav" data-go="${n[0]}">${icon(n[0])}${n[1]}</button>`).join('');
  markNav();
}
function go(p, focus = true) {
  const stay = p === page && !focus;
  page = p;
  setMenu(false);
  markNav();
  $('#main').innerHTML = views[p]();
  bind();
  if (!stay) window.scrollTo(0, 0);
  const h1 = $('.title');
  document.title = p === 'home' ? APP : `${h1.textContent} · ${APP}`;
  if (focus) h1.focus({ preventScroll: true });
  if (p === 'chat') { $('.messages').scrollTop = $('.messages').scrollHeight; showScope(); }
}
function download(name, data, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function modal(title, content) {
  $('#modal').innerHTML = `<h2 id="modal-title">${title}</h2>${content}<div><button class="link" id="closeModal">Đóng</button></div>`;
  $('#modal').showModal();
  $('#closeModal').onclick = () => $('#modal').close();
}
function setTheme(dark) {
  document.body.classList.toggle('dark', dark);
  $('#theme').setAttribute('aria-pressed', dark);
  save('dark', dark);
}
const toggleTheme = () => setTheme(!document.body.classList.contains('dark'));

// ---------- Gắn sự kiện cho từng trang ----------
function bind() {
  if ($('#composer')) {
    $('#composer').onsubmit = e => { e.preventDefault(); send($('#prompt').value); };
    $('#attach').onchange = e => { files = [...e.target.files].map(f => f.name); $('#filelabel').textContent = files.join(', '); };
    // isComposing: không gửi khi bộ gõ tiếng Việt còn đang ghép chữ
    $('#prompt').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(e.target.value); } };
  }
  if ($('#search')) {
    const run = () => {
      const q = $('#search').value.trim().toLowerCase();
      const { data, line } = catalogs[page];
      $('#results').innerHTML = listing(page, data.filter(x => (x.title + ' ' + line(x)).toLowerCase().includes(q) && [...$$('[data-filter]')].every(s => !s.value || String(x[s.dataset.filter]) === s.value)));
    };
    $('#search').oninput = run;
    $$('[data-filter]').forEach(s => s.onchange = run);
  }
  if ($('#readingForm')) $('#readingForm').onsubmit = e => {
    e.preventDefault();
    const docs = new FormData(e.target).getAll('doc').map(i => papers[i].title);
    const kind = $('#analysisKind').value;
    const need = kind === 'So sánh tài liệu' ? 2 : 1;
    $('#readingError').textContent = docs.length < need ? `Chọn ít nhất ${need} tài liệu.` : '';
    $('#readingResult').innerHTML = docs.length < need ? '' : `<div class="panel"><h2>${kind}</h2><div class="notice">Đây là khung bảng. Nội dung chỉ có khi đã kết nối kho tài liệu và mô hình.</div>
      <div class="table" tabindex="0" role="region" aria-label="${kind}"><table><thead><tr><th scope="col">Tài liệu</th>${analyses[kind].map(c => `<th scope="col">${c}</th>`).join('')}</tr></thead>
      <tbody>${docs.map(d => `<tr><th scope="row">${esc(d)}</th>${analyses[kind].map(() => '<td>Chưa có dữ liệu</td>').join('')}</tr>`).join('')}</tbody></table></div></div>`;
  };
  if ($('#topicForm')) {
    $('#topicForm').onsubmit = e => { e.preventDefault(); $('#outlineText').textContent = outline(new FormData(e.target)); $('#topicResult').hidden = false; $('#topicResult').scrollIntoView({ block: 'nearest' }); };
    $('#downloadOutline').onclick = () => download('utt-de-cuong.txt', $('#outlineText').textContent, 'text/plain');
  }
  if (page === 'projects') bindProjects();
  if (page === 'survey') bindSurvey();
  if (page === 'review') openReview();
  if (page === 'access') openAccess();
  if ($('#switchTheme')) $('#switchTheme').onclick = toggleTheme;
}

function bindProjects() {
  const p = projects[open];
  const update = selector => { save('projects', projects); go('projects', !selector); if (selector) $(selector)?.focus(); };
  $$('[data-project]').forEach(b => b.onclick = () => { open = +b.dataset.project; update(`[data-project="${open}"]`); });
  $('#newProject').onclick = () => {
    modal('Tạo đề tài', '<form id="projectForm"><input id="projectName" class="field" aria-label="Tên đề tài" placeholder="Tên đề tài" required><button class="primary">Tạo</button></form>');
    $('#projectForm').onsubmit = e => {
      e.preventDefault();
      const name = $('#projectName').value.trim();
      if (!name) return;
      open = projects.push({ name, tasks: [], docs: [] }) - 1;
      $('#modal').close();
      update('#taskName');
    };
  };
  if (!p) return;
  $('#deleteProject').onclick = () => {
    modal('Xóa đề tài?', `<p>Xóa “${esc(p.name)}” cùng toàn bộ nhiệm vụ của đề tài. Không khôi phục được.</p><button class="primary" id="confirmDelete">Xóa đề tài</button>`);
    $('#confirmDelete').onclick = () => { projects.splice(open, 1); open = 0; $('#modal').close(); update(); };
  };
  $$('[data-task]').forEach(b => b.onchange = () => { p.tasks[+b.dataset.task].done = b.checked; update(`[data-task="${b.dataset.task}"]`); });
  $$('[data-drop]').forEach(b => b.onclick = () => { p[b.dataset.drop].splice(+b.dataset.i, 1); update(b.dataset.drop === 'tasks' ? '#taskName' : '#docName'); });
  $('#taskForm').onsubmit = e => { e.preventDefault(); const t = $('#taskName').value.trim(); if (!t) return; p.tasks.push({ t, done: false }); update('#taskName'); };
  if ($('#docForm')) $('#docForm').onsubmit = e => { e.preventDefault(); p.docs.push($('#docName').value); update('#docName'); };
}
function bindSurvey() {
  const update = selector => { save('survey', survey); go('survey', false); $(selector)?.focus(); };
  const last = () => `[data-q="${survey.questions.length - 1}"] [data-key="text"]`;
  $('#surveyTitle').oninput = e => { survey.title = e.target.value; save('survey', survey); };
  $('#addQuestion').onclick = () => { survey.questions.push({ text: '', type: 'Văn bản' }); update(last()); };
  $$('[data-bank]').forEach(b => b.onclick = () => { const [text, type] = questionBank[+b.dataset.bank]; survey.questions.push({ text, type }); update(`[data-bank="${b.dataset.bank}"]`); });
  $('#exportSurvey').onclick = () => download('utt-khao-sat.json', JSON.stringify(surveyExport(), null, 2), 'application/json');
  $$('[data-q]').forEach(box => {
    const i = +box.dataset.q;
    box.querySelectorAll('[data-key]').forEach(f => f.oninput = () => {
      survey.questions[i][f.dataset.key] = f.value;
      save('survey', survey);
      if (f.dataset.key === 'type') update(`[data-q="${i}"] [data-key="type"]`);
    });
    box.querySelectorAll('[data-move]').forEach(b => b.onclick = () => {
      const [q] = survey.questions.splice(i, 1);
      const to = i + Number(b.dataset.move);
      if (b.dataset.move !== '0') survey.questions.splice(to, 0, q);
      update(b.dataset.move === '0' ? '#addQuestion' : `[data-q="${to}"] [data-key="text"]`);
    });
  });
}

document.addEventListener('click', e => {
  const b = e.target.closest('[data-go],[data-prompt],[data-history],[data-cancel]');
  if (!b) return;
  if ('cancel' in b.dataset) return stop();
  if (b.dataset.go) { e.preventDefault(); if ('new' in b.dataset) newChat(); go(b.dataset.go); }
  else if (b.dataset.prompt) { newChat(); send(b.dataset.prompt); }
  else { stop(); current = history[+b.dataset.history]; messages = current.messages; go('chat'); }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('#sidebar').classList.contains('open')) { setMenu(false); $('#menu').focus(); } });

showNav();
$('#profile').textContent = USER.initials;
$('#menu').onclick = () => setMenu(!$('#sidebar').classList.contains('open'));
$('#scrim').onclick = () => setMenu(false);
$('#theme').onclick = toggleTheme;
$('#help').onclick = () => modal('Hướng dẫn demo', '<p>Bạn có thể quản lý đề tài, soạn bảng hỏi và tạo khung đề cương ngay trên trình duyệt. Trang hỏi đáp tìm đoạn gần với câu hỏi trong kho thử và chỉ ra trang nguồn. Phần tìm kiếm, phân tích tài liệu còn là minh họa.</p><p>Lịch sử trò chuyện chỉ lưu trong trình duyệt này. Câu hỏi được gửi tới máy chủ chạy trên máy này.</p>');
$('#profile').onclick = () => modal('Hồ sơ minh họa', `<p><strong>${USER.full}</strong><br>${USER.role}</p><p>Tài khoản mẫu, chưa xác thực.</p>`);
setTheme(read('dark', false));
go('home', false);
// Chờ review.js và access.js khai báo xong trang của mình.
document.addEventListener('DOMContentLoaded', showAdminPages);
