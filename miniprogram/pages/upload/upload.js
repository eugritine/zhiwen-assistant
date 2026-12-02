const api = require('../../utils/api');
const config = require('../../utils/config');

function formatSize(bytes) {
  return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
}

Page({
  data: {
    file: null,
    choosing: false,
    uploading: false,
    progress: 0,
    error: '',
    result: null,
    resultSize: ''
  },

  onLoad() {
    this._unloaded = false;
  },

  choosePdf() {
    if (this.data.choosing || this.data.uploading) return;
    this.setData({ choosing: true, error: '' });
    wx.chooseMessageFile({
      count: 1,
      type: 'file',
      extension: ['pdf'],
      success: response => {
        if (this._unloaded) return;
        this.setData({ file: null, result: null, resultSize: '', progress: 0 });
        const file = response.tempFiles && response.tempFiles[0];
        if (!file || !file.path || !/\.pdf$/i.test(file.name || '')) {
          this.setData({ error: '请选择 PDF 文件' });
          return;
        }
        if (!Number.isFinite(file.size) || file.size <= 0) {
          this.setData({ error: '文件为空或无法读取大小，请重新选择' });
          return;
        }
        if (file.size > config.MAX_PDF_BYTES) {
          this.setData({ error: 'PDF 不能超过 30 MB' });
          return;
        }
        this.setData({
          file: { path: file.path, name: file.name, size: file.size,
            displaySize: formatSize(file.size) },
          result: null,
          resultSize: '',
          progress: 0,
          error: ''
        });
      },
      fail: error => {
        if (!this._unloaded && !/cancel/i.test(error.errMsg || '')) {
          this.setData({ error: '文件选择失败，请重试' });
        }
      },
      complete: () => {
        if (!this._unloaded) this.setData({ choosing: false });
      }
    });
  },

  async uploadPdf() {
    if (this.data.uploading || this.data.choosing || this.data.result) return;
    if (!this.data.file) {
      this.setData({ error: '请先选择 PDF' });
      return;
    }
    // 沿用 app.js 的临时内部测试用户，不能作为登录或身份认证。
    const userId = getApp().globalData.userId;
    this.setData({ uploading: true, progress: 0, error: '', result: null });
    try {
      this._upload = api.uploadDocument(this.data.file.path, userId, progress => {
        if (!this._unloaded) this.setData({ progress });
      });
      const result = await this._upload.promise;
      if (!this._unloaded) {
        this.setData({ result, resultSize: formatSize(result.file_size) });
      }
    } catch (error) {
      if (!this._unloaded) this.setData({ error: error.message || '上传失败' });
    } finally {
      this._upload = null;
      if (!this._unloaded) this.setData({ uploading: false });
    }
  },

  goReview() {
    const result = this.data.result;
    if (this.data.uploading || !result || !Number.isInteger(result.document_id)) return;
    wx.navigateTo({ url: '/pages/report/report?document_id=' + result.document_id });
  },

  onUnload() {
    this._unloaded = true;
    if (this._upload) this._upload.abort();
  }
});
