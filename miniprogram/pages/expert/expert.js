const api = require('../../utils/api');
const expert = require('../../utils/expert-api');
Page({
  data: {
    documents: [], documentIndex: -1, types: api.DOCUMENT_TYPES, typeIndex: 0,
    loading: false, quoting: false, confirming: false, submitting: false,
    checking: false, pending: false, quote: null, price: '',
    requirements: '', contact: '', error: '', request: null
  },
  onLoad() {
    this._unloaded = false;
    this._userId = getApp().globalData.userId;
    this._pendingKey = 'expert-request-pending-' + this._userId;
    this.loadDocuments();
    try {
      this._requestKey = wx.getStorageSync(this._pendingKey);
      if (this._requestKey) { this.setData({ pending: true }); this.checkPending(); }
    } catch (error) { this.setData({ error: '无法读取申请状态，请检查本地存储后再登记', pending: true }); }
  },
  async loadDocuments() {
    if (this.data.loading) return;
    this.setData({ loading: true, error: '' });
    try {
      this._listTask = api.listDocuments(this._userId);
      const documents = await this._listTask.promise;
      if (!this._unloaded) this.setData({ documents });
    } catch (error) { if (!this._unloaded) this.setData({ error: error.message }); }
    finally { if (!this._unloaded) this.setData({ loading: false }); }
  },
  async chooseDocument(event) {
    if (this.data.pending || this.data.submitting || this.data.confirming) return;
    const index = Number(event.detail.value);
    const document = this.data.documents[index];
    if (!document) return;
    const version = this._quoteVersion = (this._quoteVersion || 0) + 1;
    if (this._quoteTask) this._quoteTask.abort();
    this.setData({ documentIndex: index, quote: null, price: '', error: '', quoting: true });
    try {
      this._quoteTask = expert.quote(document.id, this._userId);
      const quote = await this._quoteTask.promise;
      if (!this._unloaded && version === this._quoteVersion) this.setData({ quote, price: (quote.price_fen / 100).toFixed(2) });
    } catch (error) { if (!this._unloaded && version === this._quoteVersion) this.setData({ error: error.message }); }
    finally { if (!this._unloaded && version === this._quoteVersion) this.setData({ quoting: false }); }
  },
  chooseType(event) {
    const index = Number(event.detail.value);
    if (!this.data.pending && !this.data.confirming && this.data.types[index]) this.setData({ typeIndex: index });
  },
  changeRequirements(event) { if (!this.data.pending && !this.data.confirming) this.setData({ requirements: event.detail.value }); },
  changeContact(event) { if (!this.data.pending && !this.data.confirming) this.setData({ contact: event.detail.value }); },
  goUpload() { wx.navigateTo({ url: '/pages/upload/upload' }); },
  submitRequest() {
    if (!this.data.quote || this.data.confirming || this.data.pending || this.data.submitting || this.data.quoting) return;
    const quote = this.data.quote;
    const body = { document_id: quote.document_id, document_type: this.data.types[this.data.typeIndex].value,
      requirements: this.data.requirements, contact: this.data.contact,
      confirmed_chars: quote.char_count, confirmed_price_fen: quote.price_fen,
      request_key: Date.now().toString(36) + '-' + Math.random().toString(36).slice(2) };
    this.setData({ confirming: true, error: '' });
    wx.showModal({
      title: '登记真人润色需求',
      content: '共 ' + quote.char_count + ' 字符，预估费用 ¥' + this.data.price +
        '。将保存所选文稿、润色要求与填写的联系方式。当前仅登记需求，待人工确认，不扣款、不自动派单。',
      confirmText: '确认登记',
      success: result => {
        if (this._unloaded) return;
        this.setData({ confirming: false });
        if (result.confirm) this.sendRequest(body);
      },
      fail: () => { if (!this._unloaded) this.setData({ confirming: false, error: '确认窗口未打开，未登记需求' }); }
    });
  },
  async sendRequest(body) {
    if (this.data.submitting || this.data.pending) return;
    try { wx.setStorageSync(this._pendingKey, body.request_key); }
    catch (error) { this.setData({ error: '无法保存申请状态，未提交需求' }); return; }
    this._requestKey = body.request_key;
    this.setData({ submitting: true, pending: true, error: '' });
    try {
      this._submitTask = expert.submit(body, this._userId);
      const request = await this._submitTask.promise;
      this.applyRequest(request);
    } catch (error) { if (!this._unloaded) this.setData({ error: error.message }); }
    finally { if (!this._unloaded) this.setData({ submitting: false }); }
  },
  applyRequest(request) {
    request.statusLabel = ({ pending_review: '等待人工确认', contacted: '已沟通需求', in_progress: '人工处理中', completed: '已完成', cancelled: '已取消' })[request.status] || '等待人工确认';
    try { wx.removeStorageSync(this._pendingKey); } catch (error) { /* 下次可按同一编号查询 */ }
    if (!this._unloaded) this.setData({ request, price: (request.price_fen / 100).toFixed(2), pending: false, error: '' });
  },
  async checkPending() {
    if (!this._requestKey || this.data.checking) return;
    this.setData({ checking: true, error: '' });
    try {
      this._findTask = expert.find(this._requestKey, this._userId);
      this.applyRequest(await this._findTask.promise);
    } catch (error) { if (!this._unloaded) this.setData({ error: error.message }); }
    finally { if (!this._unloaded) this.setData({ checking: false }); }
  },
  resetPending() {
    if (this.data.submitting || this.data.checking || this.data.confirming) return;
    this.setData({ confirming: true });
    wx.showModal({ title: '确认申请状态', content: '请先查询申请并核对后台记录。清除本地状态不会删除已登记的需求，再次登记可能产生重复申请。', confirmText: '确认清除',
      success: result => {
        if (this._unloaded) return;
        this.setData({ confirming: false });
        if (result.confirm) {
          try { wx.removeStorageSync(this._pendingKey); this._requestKey = null; this.setData({ pending: false, error: '' }); }
          catch (error) { this.setData({ error: '无法清除本地状态' }); }
        }
      }, fail: () => { if (!this._unloaded) this.setData({ confirming: false }); }
    });
  },
  onUnload() {
    this._unloaded = true;
    ['_listTask','_quoteTask','_submitTask','_findTask'].forEach(key => { if (this[key]) this[key].abort(); });
  }
});
