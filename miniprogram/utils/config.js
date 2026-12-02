// 唯一的后端地址配置。仅用于本地开发，不是线上服务地址。
// DevTools 与后端同机：127.0.0.1；跨机器或真机调试：Ubuntu 的局域网 IP。
module.exports = {
  BASE_URL: 'http://127.0.0.1:8000',
  UPLOAD_TIMEOUT_MS: 120000,
  REVIEW_TIMEOUT_MS: 120000,
  MAX_PDF_BYTES: 30 * 1024 * 1024
};
