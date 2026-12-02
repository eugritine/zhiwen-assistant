const config = require('./config');
function call(path, userId, method = 'GET', data) {
  let task;
  const promise = new Promise((resolve, reject) => {
    task = wx.request({
      url: config.BASE_URL.replace(/\/+$/, '') + '/api/v1/expert' + path + '?user_id=' + encodeURIComponent(userId),
      method, data, timeout: 15000,
      success(response) {
        let body;
        try { body = typeof response.data === 'string' ? JSON.parse(response.data) : response.data; }
        catch (error) { reject(new Error('服务返回异常，请查询申请结果')); return; }
        if (response.statusCode < 200 || response.statusCode >= 300 || !body || body.code !== 0) {
          reject(new Error(body && typeof body.detail === 'string' ? body.detail : '服务请求失败，请重试'));
          return;
        }
        resolve(body.data);
      },
      fail() { reject(new Error(method === 'POST' ? '提交结果未确认，请先查询申请，不要重复登记' : '读取失败，请检查网络后重试')); }
    });
  });
  return { promise, abort() { if (task) task.abort(); } };
}
module.exports = {
  quote: (id, userId) => call('/documents/' + id + '/quote', userId),
  submit: (body, userId) => call('/requests', userId, 'POST', body),
  find: (key, userId) => call('/requests/by-key/' + encodeURIComponent(key), userId)
};
