'use strict';
const byId = id => document.getElementById(id);
const labels = { pending_review: '待确认', contacted: '已沟通', in_progress: '处理中', completed: '已完成', cancelled: '已取消' };
const types = { paper: '论文', contract: '合同', proposal: '项目书', general: '通用文稿' };
let csrf = '', page = 1, selected = null, listBusy = false, detailVersion = 0, textOffset = 0, textTotal = 0, textBusy = false;
const money = fen => '¥' + (fen / 100).toFixed(2);
const date = value => new Date(value).toLocaleString('zh-CN', { hour12: false });
function message(id, text) { const element = byId(id); element.textContent = text || ''; element.hidden = !text; }
async function api(path, options = {}) {
  const response = await fetch('/admin/api/' + path, {
    ...options, credentials: 'same-origin', cache: 'no-store',
    headers: { ...options.headers, ...(options.method ? { 'Content-Type': 'application/json', 'X-Admin-CSRF': csrf } : {}) }
  });
  if (response.status === 401) { location.assign('/admin/login'); throw new Error('登录已过期'); }
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : '后台请求失败');
  return body;
}
function element(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined) node.textContent = content;
  return node;
}
async function loadList() {
  if (listBusy) return;
  listBusy = true; byId('refresh').disabled = true;
  message('global-error', '');
  try {
    const query = new URLSearchParams({ page, status: byId('status-filter').value, q: byId('search').value.trim() });
    const result = await api('requests?' + query);
    const counts = result.counts;
    byId('stat-all').textContent = Object.values(counts).reduce((sum, count) => sum + count, 0);
    byId('stat-pending').textContent = counts.pending_review || 0;
    byId('stat-working').textContent = (counts.contacted || 0) + (counts.in_progress || 0);
    byId('stat-completed').textContent = counts.completed || 0;
    byId('list-status').textContent = result.total ? '共 ' + result.total + ' 份申请 · 最新提交优先' : '暂无申请。小程序登记的真人润色需求会自动出现在这里。';
    const list = byId('request-list'); list.replaceChildren();
    result.items.forEach(item => {
      const button = element('button', 'request-item' + (selected && selected.id === item.id ? ' selected' : ''));
      button.type = 'button'; button.dataset.requestId = item.id;
      const top = element('div', 'request-item-top');
      top.append(element('span', 'badge ' + item.status, labels[item.status] || item.status), element('span', 'request-price', money(item.price_fen)));
      button.append(top, element('div', 'request-item-title', item.file_name),
        element('p', 'request-meta', (types[item.document_type] || item.document_type) + ' · ' + item.char_count.toLocaleString() + ' 字符'),
        element('p', 'request-meta', '联系：' + (item.contact || '未填写')),
        element('p', 'request-meta', date(item.created_at)));
      button.addEventListener('click', () => loadDetail(item.id)); list.append(button);
    });
    const max = Math.max(1, Math.ceil(result.total / result.page_size));
    byId('page-label').textContent = '第 ' + page + ' / ' + max + ' 页';
    byId('previous').disabled = page <= 1; byId('next').disabled = page >= max;
  } catch (error) { message('global-error', error.message); }
  finally { listBusy = false; byId('refresh').disabled = false; }
}
async function loadDetail(id) {
  const version = ++detailVersion;
  byId('detail-empty').hidden = true; byId('detail').hidden = true; byId('detail-loading').hidden = false;
  message('detail-error', ''); byId('save-message').textContent = '';
  try {
    const result = await api('requests/' + encodeURIComponent(id));
    if (version !== detailVersion) return;
    selected = result;
    document.querySelectorAll('.request-item').forEach(node => node.classList.toggle('selected', node.dataset.requestId === id));
    byId('detail-type').textContent = (types[result.document_type] || result.document_type) + ' · 真人润色';
    byId('detail-name').textContent = result.file_name;
    byId('detail-status').textContent = labels[result.status] || result.status;
    byId('detail-status').className = 'badge ' + result.status;
    byId('detail-id').textContent = '申请编号 ' + result.id;
    byId('detail-chars').textContent = result.char_count.toLocaleString();
    byId('detail-price').textContent = money(result.price_fen);
    byId('detail-date').textContent = date(result.created_at);
    byId('detail-user').textContent = result.user_id;
    byId('detail-contact').textContent = result.contact || '未填写';
    byId('detail-requirements').textContent = result.requirements || '客户未填写额外要求，可先联系确认具体服务范围。';
    byId('edit-status').value = result.status;
    byId('download-original').hidden = !result.original_available;
    byId('original-note').hidden = result.original_available;
    byId('download-original').href = '/admin/api/requests/' + encodeURIComponent(id) + '/original';
    byId('download-text').href = '/admin/api/requests/' + encodeURIComponent(id) + '/source.txt';
    byId('detail').hidden = false;
    textOffset = 0; textTotal = result.source_chars;
    await loadText(0, version);
  } catch (error) { if (version === detailVersion) message('detail-error', error.message); }
  finally { if (version === detailVersion) byId('detail-loading').hidden = true; }
}
async function loadText(offset, version = detailVersion) {
  if (!selected) return;
  const id = selected.id; textBusy = true;
  byId('text-previous').disabled = true; byId('text-next').disabled = true;
  byId('source-text').textContent = '正在读取原文…';
  try {
    const result = await api('requests/' + encodeURIComponent(id) + '/text?offset=' + offset + '&limit=6000');
    if (version !== detailVersion) return;
    textOffset = result.offset; textTotal = result.total_chars;
    byId('source-text').textContent = result.text || '没有正文';
    byId('source-text').scrollTop = 0;
    byId('text-label').textContent = textTotal ? (textOffset + 1) + '—' + (textOffset + result.text.length) + ' / ' + textTotal + ' 字符' : '0 字符';
  } catch (error) { if (version === detailVersion) { byId('source-text').textContent = '原文读取失败，请重新选择申请重试。'; message('detail-error', error.message); } }
  finally {
    if (version === detailVersion) {
      textBusy = false;
      byId('text-previous').disabled = textOffset <= 0;
      byId('text-next').disabled = textOffset + 6000 >= textTotal;
    }
  }
}
byId('filters').addEventListener('submit', event => { event.preventDefault(); page = 1; loadList(); });
byId('status-filter').addEventListener('change', () => { page = 1; loadList(); });
byId('refresh').addEventListener('click', () => { loadList(); loadStyleJobs(); });
byId('previous').addEventListener('click', () => { if (page > 1) { page--; loadList(); } });
byId('next').addEventListener('click', () => { page++; loadList(); });
byId('text-previous').addEventListener('click', () => { if (!textBusy) loadText(Math.max(0, textOffset - 6000)); });
byId('text-next').addEventListener('click', () => { if (!textBusy && textOffset + 6000 < textTotal) loadText(textOffset + 6000); });
byId('save-status').addEventListener('click', async () => {
  if (!selected) return;
  const id = selected.id, status = byId('edit-status').value, version = detailVersion;
  byId('save-status').disabled = true; message('detail-error', ''); byId('save-message').textContent = '';
  try {
    await api('requests/' + encodeURIComponent(id), { method: 'PATCH', body: JSON.stringify({ status }) });
    if (version === detailVersion) {
      selected.status = status;
      byId('detail-status').textContent = labels[status]; byId('detail-status').className = 'badge ' + status;
      byId('save-message').textContent = '处理状态已保存；不会触发收款或自动派单。';
    }
    await loadList();
  } catch (error) { if (version === detailVersion) message('detail-error', error.message); }
  finally { byId('save-status').disabled = false; }
});
byId('logout').addEventListener('click', async () => {
  try {
    const response = await fetch('/admin/logout', { method: 'POST', headers: { 'X-Admin-CSRF': csrf }, credentials: 'same-origin' });
    if (response.ok || response.status === 401) location.assign('/admin/login');
    else message('global-error', '退出失败，请重试。');
  } catch (error) { message('global-error', '退出失败，请检查本地服务。'); }
});
(async () => {
  try {
    const session = await api('session'); csrf = session.csrf; byId('admin-name').textContent = session.username;
    await loadList();
    await loadStyleJobs();
    setInterval(() => { if (!document.hidden && byId('auto-refresh').checked) loadList(); }, 30000);
  } catch (error) { message('global-error', error.message); }
})();

let styleJobId = null, styleSegment = 0, styleCount = 0, styleLoading = false, styleVersion = 0;
async function loadStyleJobs() {
  try {
    const result = await api('style-jobs');
    const list = byId('style-job-list'); list.replaceChildren();
    if (!result.items.length) list.append(element('p', 'muted', '暂无需人工处理的改写任务。'));
    result.items.forEach(item => {
      const row = element('div', 'style-job-row');
      const info = element('div'); info.append(element('div', '', item.file_name), element('p', 'muted', item.error || '任务需人工核对'));
      const button = element('button', 'secondary', '查看未交付草稿'); button.type = 'button';
      button.addEventListener('click', () => loadStyleDraft(item.id, 0)); row.append(info, button); list.append(row);
    });
  } catch (error) { message('global-error', error.message); }
}
async function loadStyleDraft(id, segment) {
  const version = ++styleVersion; styleLoading = true;
  try {
    const result = await api('style-jobs/' + encodeURIComponent(id) + '?segment=' + segment);
    if (version !== styleVersion) return;
    styleJobId = id; styleSegment = result.segment; styleCount = result.segment_count;
    byId('style-draft-panel').hidden = false;
    byId('style-draft-name').textContent = result.file_name;
    byId('style-draft-message').textContent = result.error || '仅供管理员人工核对，未作为达标结果交付。';
    byId('style-original').textContent = result.original;
    byId('style-draft').textContent = result.draft || '未保存候选稿';
    byId('style-evaluation').textContent = result.evaluation ? JSON.stringify(result.evaluation.history || result.evaluation, null, 2) : '本任务未完成有效自评。';
    byId('style-segment-label').textContent = styleCount ? (styleSegment + 1) + ' / ' + styleCount : '未完成有效片段';
    byId('style-previous').disabled = styleSegment <= 0;
    byId('style-next').disabled = styleSegment + 1 >= styleCount;
  } catch (error) { message('global-error', error.message); }
  finally { if (version === styleVersion) styleLoading = false; }
}
byId('style-refresh').addEventListener('click', loadStyleJobs);
byId('style-previous').addEventListener('click', () => { if (!styleLoading && styleJobId && styleSegment > 0) loadStyleDraft(styleJobId, styleSegment - 1); });
byId('style-next').addEventListener('click', () => { if (!styleLoading && styleJobId && styleSegment + 1 < styleCount) loadStyleDraft(styleJobId, styleSegment + 1); });
