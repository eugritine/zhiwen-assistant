const api = require('../../utils/api');

Page({
  data: {
    documents: [], loading: false, error: '',
    previewId: null, previewName: '', preview: '',
    previewLoading: false, previewError: '', previewTruncated: false
  },

  onLoad() { this._unloaded = false; },
  onShow() { this.refreshDocuments(); },

  async refreshDocuments() {
    if (this.data.loading) return;
    this.closePreview();
    this.setData({ loading: true, error: '' });
    try {
      this._listTask = api.listDocuments(getApp().globalData.userId);
      const documents = await this._listTask.promise;
      if (!this._unloaded) {
        this.setData({ documents: documents.map(item => Object.assign({}, item, {
          displaySize: (item.file_size / (1024 * 1024)).toFixed(2) + ' MB',
          displayStatus: item.parse_status === 'completed' ? '解析完成' : item.parse_status
        })) });
      }
    } catch (error) {
      if (!this._unloaded) this.setData({ error: error.message || '文档列表读取失败' });
    } finally {
      this._listTask = null;
      if (!this._unloaded) this.setData({ loading: false });
    }
  },

  async showPreview(event) {
    if (this.data.loading) return;
    const id = Number(event.currentTarget.dataset.id);
    const document = this.data.documents.find(item => item.id === id);
    if (!document) return;
    this.closePreview();
    const version = this._previewVersion;
    this.setData({ previewId: id, previewName: document.file_name,
      previewLoading: true, previewError: '', preview: '', previewTruncated: false });
    try {
      this._contentTask = api.getDocumentContent(id, getApp().globalData.userId);
      const result = await this._contentTask.promise;
      if (!this._unloaded && version === this._previewVersion) {
        const content = result.content || '';
        this.setData({ preview: content.slice(0, 3000), previewTruncated: content.length > 3000 });
      }
    } catch (error) {
      if (!this._unloaded && version === this._previewVersion) {
        this.setData({ previewError: error.message || '正文读取失败' });
      }
    } finally {
      if (!this._unloaded && version === this._previewVersion) {
        this._contentTask = null;
        this.setData({ previewLoading: false });
      }
    }
  },

  closePreview() {
    this._previewVersion = (this._previewVersion || 0) + 1;
    if (this._contentTask) this._contentTask.abort();
    this._contentTask = null;
    if (!this._unloaded) this.setData({ previewId: null, preview: '', previewError: '', previewLoading: false });
  },

  goReview(event) {
    const id = Number(event.currentTarget.dataset.id);
    if (!this.data.documents.some(item => item.id === id)) return;
    wx.navigateTo({ url: '/pages/report/report?document_id=' + id });
  },

  goUpload() { wx.navigateTo({ url: '/pages/upload/upload' }); },

  onUnload() {
    this._unloaded = true;
    this.closePreview();
    if (this._listTask) this._listTask.abort();
  }
});
