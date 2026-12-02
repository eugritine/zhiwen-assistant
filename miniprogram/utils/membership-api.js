const config = require('./config');

function call(path, userId, method = 'GET', data) {
  let task;
  const promise = new Promise((resolve, reject) => {
    task = wx.request({
      url: config.BASE_URL.replace(/\/+$/, '') + '/api/v1' + path +
        (path.indexOf('?') >= 0 ? '&' : '?') + 'user_id=' + encodeURIComponent(userId),
      method, data, timeout: 15000,
      success(response) {
        let body;
        try { body = typeof response.data === 'string' ? JSON.parse(response.data) : response.data; }
        catch (error) { reject(new Error('服务返回异常，请查询任务状态后再操作')); return; }
        if (response.statusCode < 200 || response.statusCode >= 300 || !body || body.code !== 0) {
          reject(new Error(body && typeof body.detail === 'string' ? body.detail : '请求失败，请稍后重试'));
          return;
        }
        resolve(body.data);
      },
      fail() { reject(new Error(method === 'POST' ? '任务提交结果未确认，请先查询任务状态，勿直接重复提交' : '读取失败，请检查网络和后端服务')); }
    });
  });
  return { promise, abort() { if (task) task.abort(); } };
}

module.exports = {
  getStatus: userId => call('/membership/status', userId),
  getPlan: (id, userId) => call('/rewrite/documents/' + id + '/plan', userId),
  createJob: (id, userId, kind, key, chars) => call('/rewrite/documents/' + id + '/jobs', userId, 'POST', { document_type: kind, request_key: key, confirmed_chars: chars, quality_policy_version: 'reference-quality-v2' }),
  getJob: (id, userId) => call('/rewrite/jobs/' + encodeURIComponent(id), userId),
  findJob: (key, userId) => call('/rewrite/job-requests/' + encodeURIComponent(key), userId),
  getText: (id, userId, offset) => call('/rewrite/results/' + id + '/text?offset=' + offset + '&limit=6000', userId)
};
