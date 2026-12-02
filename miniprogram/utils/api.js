const config = require('./config');

function errorMessage(body, statusCode, action = '上传') {
  if (body && typeof body.detail === 'string') return body.detail;
  if (body && Array.isArray(body.detail)) {
    return body.detail.map(item => item.msg || '参数错误').join('；');
  }
  if (body && typeof body.message === 'string') return body.message;
  return action + '失败（HTTP ' + statusCode + '），请检查后端服务';
}

// 只上传并解析；不执行审查、不调用模型、不自动重试。
// FastAPI: user_id 是查询参数，multipart 文件字段必须叫 file。
function uploadDocument(filePath, userId, onProgress) {
  let task;
  const promise = new Promise((resolve, reject) => {
    if (!filePath || !Number.isInteger(userId) || userId <= 0) {
      reject(new Error('文件路径或内部测试用户编号无效'));
      return;
    }
    task = wx.uploadFile({
      url: config.BASE_URL.replace(/\/+$/, '') +
        '/api/v1/documents/upload?user_id=' + encodeURIComponent(userId),
      filePath,
      name: 'file',
      timeout: config.UPLOAD_TIMEOUT_MS,
      success(response) {
        let body;
        try {
          body = typeof response.data === 'string'
            ? JSON.parse(response.data) : response.data;
        } catch (error) {
          reject(new Error('后端返回非 JSON 数据，请检查服务地址。结果未确认，请勿连续重传'));
          return;
        }
        if (response.statusCode < 200 || response.statusCode >= 300) {
          reject(new Error(errorMessage(body, response.statusCode)));
          return;
        }
        const data = body && body.data;
        if (response.statusCode !== 201 || !body || body.code !== 0 || !data ||
            !Number.isInteger(data.document_id) ||
            typeof data.file_name !== 'string' ||
            data.file_type !== 'pdf' ||
            typeof data.file_size !== 'number' ||
            !(data.page_count === null || Number.isInteger(data.page_count)) ||
            typeof data.word_count !== 'number' ||
            data.parse_status !== 'completed' ||
            typeof data.content_preview !== 'string') {
          reject(new Error('上传返回结构与接口不一致。结果未确认，请先检查后端记录'));
          return;
        }
        // documents.py 的 data 原样返回，编号使用 document_id，而非 id。
        resolve(data);
      },
      fail(error) {
        const timedOut = /timeout/i.test(error.errMsg || '');
        reject(new Error((timedOut ? '上传或解析超时' : '上传连接中断') +
          '，结果未确认。请检查服务、网络和文档记录后再手动重试'));
      }
    });
    if (typeof onProgress === 'function' && task.onProgressUpdate) {
      task.onProgressUpdate(event => onProgress(event.progress));
    }
  });
  return {
    promise,
    abort() {
      if (task) task.abort();
    }
  };
}

// 这里只提供文档查询，不包含模型调用。与上传共用唯一 BASE_URL。
function readDocumentApi(path, userId, validate) {
  let task;
  const promise = new Promise((resolve, reject) => {
    if (!Number.isInteger(userId) || userId <= 0) {
      reject(new Error('内部测试用户编号无效'));
      return;
    }
    task = wx.request({
      url: config.BASE_URL.replace(/\/+$/, '') + '/api/v1/documents' + path +
        '?user_id=' + encodeURIComponent(userId),
      method: 'GET',
      timeout: 15000,
      success(response) {
        let body;
        try {
          body = typeof response.data === 'string' ? JSON.parse(response.data) : response.data;
        } catch (error) {
          reject(new Error('后端返回非 JSON 数据，请检查服务地址'));
          return;
        }
        if (response.statusCode < 200 || response.statusCode >= 300) {
          reject(new Error(errorMessage(body, response.statusCode, '查询')));
          return;
        }
        if (!body || body.code !== 0 || !validate(body.data)) {
          reject(new Error('文档查询返回结构与接口不一致'));
          return;
        }
        resolve(body.data);
      },
      fail(error) {
        reject(new Error(/timeout/i.test(error.errMsg || '')
          ? '文档查询超时，请手动刷新' : '无法读取文档，请检查后端服务与网络'));
      }
    });
  });
  return { promise, abort() { if (task) task.abort(); } };
}

function listDocuments(userId) {
  // 列表接口返回 id；上传和正文接口返回 document_id。
  return readDocumentApi('/', userId, data => Array.isArray(data) && data.every(item =>
    item && Number.isInteger(item.id) && typeof item.file_name === 'string' &&
    typeof item.file_type === 'string' && typeof item.file_size === 'number' &&
    typeof item.parse_status === 'string' &&
    (item.page_count === null || Number.isInteger(item.page_count)) &&
    (item.word_count === null || Number.isInteger(item.word_count))));
}

function getDocumentContent(documentId, userId) {
  if (!Number.isInteger(documentId) || documentId <= 0) {
    return { promise: Promise.reject(new Error('文档编号无效')), abort() {} };
  }
  return readDocumentApi('/' + documentId + '/content', userId, data =>
    data && data.document_id === documentId && typeof data.file_name === 'string' &&
    (data.content === null || typeof data.content === 'string'));
}


const REVIEW_SECTIONS = [
  { value: 'abstract', label: '摘要' },
  { value: 'introduction', label: '引言' },
  { value: 'related_work', label: '相关工作' },
  { value: 'method', label: '方法' },
  { value: 'experiments', label: '实验' },
  { value: 'discussion', label: '讨论' },
  { value: 'conclusion', label: '结论' }
];

function reviewRequest(path, userId, validate, paid = false, prefix = '/reviews') {
  let task;
  const promise = new Promise((resolve, reject) => {
    if (!Number.isInteger(userId) || userId <= 0) {
      reject(new Error('内部测试用户编号无效'));
      return;
    }
    task = wx.request({
      url: config.BASE_URL.replace(/\/+$/, '') + '/api/v1' + prefix + path +
        (path.indexOf('?') >= 0 ? '&' : '?') + 'user_id=' + encodeURIComponent(userId),
      method: paid ? 'POST' : 'GET',
      timeout: paid ? config.REVIEW_TIMEOUT_MS : 15000,
      success(response) {
        let body;
        try {
          body = typeof response.data === 'string' ? JSON.parse(response.data) : response.data;
        } catch (error) {
          reject(new Error(paid ? '审查结果未确认，请先刷新历史报告，勿直接重复提交' : '报告返回非 JSON 数据'));
          return;
        }
        if (response.statusCode < 200 || response.statusCode >= 300) {
          const message = errorMessage(body, response.statusCode, '审查/报告查询');
          reject(new Error(message + (paid ? '。请先检查历史报告；失败也可能已产生模型费用' : '')));
          return;
        }
        if (!body || body.code !== 0 || !validate(body.data)) {
          reject(new Error(paid ? '审查返回结构异常，结果未确认，请刷新历史报告' : '报告返回结构与接口不一致'));
          return;
        }
        resolve(body.data);
      },
      fail() {
        reject(new Error(paid ? '审查连接中断或超时，后端可能仍在执行。请刷新历史报告，不要直接重复提交'
          : '报告读取失败，请检查后端服务和网络后刷新'));
      }
    });
  });
  return { promise, abort() { if (task) task.abort(); } };
}

function listReviewReports(userId) {
  return reviewRequest('/', userId, data => Array.isArray(data) && data.every(item =>
    item && Number.isInteger(item.id) && Number.isInteger(item.document_id) &&
    typeof item.review_type === 'string' && typeof item.status === 'string'));
}

function getReviewReport(reviewId, userId) {
  if (!Number.isInteger(reviewId) || reviewId <= 0) {
    return { promise: Promise.reject(new Error('报告编号无效')), abort() {} };
  }
  return reviewRequest('/' + reviewId + '?preview_chars=6000', userId, data => {
    if (!data || data.id !== reviewId || !Number.isInteger(data.document_id) || !data.report) return false;
    if (data.report.task_type === 'naturalize') {
      return typeof data.report.rewritten_text === 'string' &&
        typeof data.report.original_text === 'string' &&
        Array.isArray(data.report.changes) && data.report.changes.every(item => item &&
          typeof item.original === 'string' && typeof item.revised === 'string' && typeof item.reason === 'string') &&
        Array.isArray(data.report.notes);
    }
    return Array.isArray(data.report.reviews) && data.report.reviews.every(item => item && item.review &&
      typeof item.review.overall_assessment === 'string' &&
      Array.isArray(item.review.strengths) && Array.isArray(item.review.issues) &&
      Array.isArray(item.review.limitations) && typeof item.review.conclusion === 'string');
  });
}

// 仅供页面在用户明确确认后调用；固定首个块，不自动续审，不自动重试。
function startPaperReview(documentId, userId, sectionName) {
  if (!Number.isInteger(documentId) || documentId <= 0 ||
      !REVIEW_SECTIONS.some(item => item.value === sectionName)) {
    return { promise: Promise.reject(new Error('文档或章节无效')), abort() {} };
  }
  return reviewRequest('/paper/' + documentId + '?section_name=' + encodeURIComponent(sectionName) +
    '&max_chunks=1&chunk_offset=0', userId, data => data && Number.isInteger(data.review_id) &&
    data.document_id === documentId && data.section_name === sectionName &&
    ['completed', 'partial'].indexOf(data.status) >= 0 && data.report, true);
}

const DOCUMENT_TYPES = [
  { value: 'general', label: '通用文稿' },
  { value: 'paper', label: '论文' },
  { value: 'contract', label: '合同' },
  { value: 'proposal', label: '项目书' }
];

function startNaturalization(documentId, userId, documentType) {
  if (!Number.isInteger(documentId) || documentId <= 0 ||
      !DOCUMENT_TYPES.some(item => item.value === documentType)) {
    return { promise: Promise.reject(new Error('文档编号或文稿类型无效')), abort() {} };
  }
  return reviewRequest('/documents/' + documentId + '?document_type=' + documentType + '&chunk_offset=0&quality_policy_version=reference-quality-v2',
    userId, data => data && Number.isInteger(data.review_id) && data.document_id === documentId &&
      data.document_type === documentType && data.report && data.report.task_type === 'naturalize' &&
      typeof data.report.rewritten_text === 'string', true, '/rewrite');
}

module.exports = { DOCUMENT_TYPES, startNaturalization, uploadDocument, listDocuments, getDocumentContent,
  REVIEW_SECTIONS, listReviewReports, getReviewReport, startPaperReview };

