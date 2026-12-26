// 真机调试时，将 BASE_URL 改为设备可访问的后端地址。
module.exports = {
  BASE_URL: 'http://127.0.0.1:8000',
  UPLOAD_TIMEOUT_MS: 120000,
  REVIEW_TIMEOUT_MS: 120000,
  MAX_PDF_BYTES: 30 * 1024 * 1024
};
