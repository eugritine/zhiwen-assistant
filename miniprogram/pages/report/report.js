const api = require('../../utils/api');
const membership = require('../../utils/membership-api');

function sectionLabel(value) {
  const section = api.DOCUMENT_TYPES.concat(api.REVIEW_SECTIONS).find(item => item.value === value);
  return section ? section.label : value;
}

Page({
  data: {
    documentId: null, sections: api.DOCUMENT_TYPES, sectionIndex: 0,
    reports: [], loading: false, listError: '',
    confirming: false, running: false, pending: false, actionError: '',
    detail: null, detailLoading: false, detailError: '',
    plan: null, planLoading: false, job: null, jobError: '', checkingJob: false,
    textOffset: 0, textTotal: 0, textLoading: false
  },

  onLoad(options) {
    this._unloaded = false;
    const id = Number(options.document_id);
    this._userId = getApp().globalData.userId;
    if (!Number.isInteger(id) || id <= 0) {
      this.setData({ actionError: '文档编号无效，请从已上传文档列表进入' });
      return;
    }
    this._pendingKey = 'review-pending-' + this._userId + '-' + id;
    this.setData({ documentId: id });
    try {
      this.setData({ pending: !!wx.getStorageSync(this._pendingKey) });
    } catch (error) {
      this.setData({ pending: true, actionError: '无法读取本地改写状态，请先检查历史报告' });
    }
    this.refreshReports();
    this.refreshPlan();
    try {
      this._savedPending = wx.getStorageSync(this._pendingKey);
      if (this._savedPending && this._savedPending.requestKey) this.checkJob();
    } catch (error) { /* 保留待确认状态 */ }
  },

  onShow() {
    this._visible = true;
    if (this._activeJobId) this.checkJob();
  },

  onHide() {
    this._visible = false;
    if (this._pollTimer) clearTimeout(this._pollTimer);
  },

  async refreshPlan() {
    if (!this.data.documentId || this.data.planLoading) return null;
    this.setData({ planLoading: true });
    try {
      this._planTask = membership.getPlan(this.data.documentId, this._userId);
      const plan = await this._planTask.promise;
      if (!this._unloaded) {
        this.setData({ plan });
        if (plan.active_job && !this._activeJobId) {
          this._activeJobId = plan.active_job.id;
          this.setData({ job: plan.active_job, pending: true, running: true });
          this.checkJob();
        }
      }
      return plan;
    } catch (error) {
      if (!this._unloaded) this.setData({ actionError: error.message });
      return null;
    } finally {
      if (!this._unloaded) this.setData({ planLoading: false });
    }
  },

  goMembership() { wx.navigateTo({ url: '/pages/membership/membership' }); },

  changeSection(event) {
    if (this.data.running || this.data.confirming) return;
    const index = Number(event.detail.value);
    if (Number.isInteger(index) && this.data.sections[index]) this.setData({ sectionIndex: index });
  },

  async refreshReports() {
    if (this.data.loading || !this.data.documentId) return;
    this.setData({ loading: true, listError: '' });
    try {
      this._listTask = api.listReviewReports(this._userId);
      const reports = await this._listTask.promise;
      if (!this._unloaded) {
        this.setData({ reports: reports.filter(item => item.document_id === this.data.documentId)
          .map(item => Object.assign({}, item, {
            sectionLabel: item.review_type.indexOf('naturalize_') === 0 ? sectionLabel(item.review_type.replace(/^naturalize_/, '')) : '旧版章节审查',
            statusLabel: item.status === 'completed' ? '处理完成' :
              (item.status === 'partial' ? '已处理一个片段' : item.status),
            timeLabel: item.created_at ? item.created_at.replace('T', ' ') : '时间未知'
          })) });
      }
    } catch (error) {
      if (!this._unloaded) this.setData({ listError: error.message });
    } finally {
      this._listTask = null;
      if (!this._unloaded) this.setData({ loading: false });
    }
  },

  showReport(event) { this.loadReport(Number(event.currentTarget.dataset.id)); },

  async loadReport(id) {
    const version = this._detailVersion = (this._detailVersion || 0) + 1;
    if (this._detailTask) this._detailTask.abort();
    this.setData({ detail: null, detailLoading: true, detailError: '' });
    try {
      this._detailTask = api.getReviewReport(id, this._userId);
      const detail = await this._detailTask.promise;
      if (detail.document_id !== this.data.documentId) throw new Error('报告不属于当前文档');
      if (!this._unloaded && version === this._detailVersion) {
        detail.isNaturalized = detail.report.task_type === 'naturalize';
        detail.sectionLabel = sectionLabel(detail.report.document_type || detail.report.section_name);
        if (detail.isNaturalized) {
          detail.report.changes = detail.report.changes.map((item, index) => Object.assign({}, item, { changeKey: index }));
        }
        detail.reviews = (detail.report.reviews || []).map(item => Object.assign({}, item, {
          blockNumber: item.chunk_index + 1,
          review: Object.assign({}, item.review, {
            issues: item.review.issues.map((issue, index) => Object.assign({}, issue, {
              issueKey: index,
              severityLabel: ({ critical: '严重', major: '重要', minor: '轻微', suggestion: '建议' })[issue.severity] || issue.severity
            }))
          })
        }));
        this.setData({ detail, textOffset: 0,
          textTotal: detail.isNaturalized ? (detail.report.rewritten_total_chars || detail.report.rewritten_text.length) : 0 });
      }
    } catch (error) {
      if (!this._unloaded && version === this._detailVersion) this.setData({ detailError: error.message });
    } finally {
      if (!this._unloaded && version === this._detailVersion) {
        this._detailTask = null;
        this.setData({ detailLoading: false });
      }
    }
  },

  async startReview() {
    if (!this.data.documentId || this.data.confirming || this.data.running || this.data.pending) return;
    this.setData({ confirming: true, actionError: '' });
    const plan = await this.refreshPlan();
    if (this._unloaded) return;
    if (!plan || this.data.running || this.data.pending) {
      this.setData({ confirming: false });
      return;
    }
    const section = this.data.sections[this.data.sectionIndex];
    wx.showModal({
      title: '确认自然化改写',
      content: '类型：' + section.label + '。文稿共 ' + plan.document_chars + ' 字符，本次' +
        (plan.is_member ? '处理整篇 ' : '仅处理前 ') + plan.submitted_chars + ' 字符。' +
        '先参考对应类型的公开写作指南润色，再检查专业质量与自然度。每段最多2轮，质量自评未下降且机械表达分低于10才交付。模型自评不是真实AI率。' +
        '本地内测暂不收款，服务端仍可能产生模型费用；不自动购买或续费。确认开始？',
      confirmText: '确认改写',
      success: result => {
        if (this._unloaded) return;
        this.setData({ confirming: false });
        if (result.confirm) this.runReview(section.value, plan.submitted_chars);
      },
      fail: () => {
        if (!this._unloaded) this.setData({ confirming: false, actionError: '确认窗口未打开，未提交改写' });
      }
    });
  },

  async runReview(kind, chars) {
    if (this.data.running || this.data.pending) return;
    const requestKey = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);
    const saved = { requestKey, kind, confirmedChars: chars };
    try { wx.setStorageSync(this._pendingKey, saved); }
    catch (error) { this.setData({ actionError: '无法保存任务状态，未提交请求' }); return; }
    this._savedPending = saved;
    this.setData({ running: true, pending: true, actionError: '', jobError: '', job: null });
    try {
      this._reviewTask = membership.createJob(this.data.documentId, this._userId, kind, requestKey, chars);
      const job = await this._reviewTask.promise;
      this._activeJobId = job.id;
      saved.jobId = job.id;
      try { wx.setStorageSync(this._pendingKey, saved); } catch (error) { /* requestKey 已保存，可查询 */ }
      if (!this._unloaded) {
        this.setData({ job });
        await this.checkJob();
      }
    } catch (error) {
      if (!this._unloaded) this.setData({ running: false, actionError: error.message + '。请先查询任务状态。' });
    } finally { this._reviewTask = null; }
  },

  async checkJob() {
    if (this._unloaded || this.data.checkingJob) return;
    const saved = this._savedPending;
    if (!this._activeJobId && !(saved && saved.requestKey)) return;
    if (this._pollTimer) clearTimeout(this._pollTimer);
    this.setData({ checkingJob: true, jobError: '' });
    try {
      this._jobTask = this._activeJobId ? membership.getJob(this._activeJobId, this._userId) :
        membership.findJob(saved.requestKey, this._userId);
      const job = await this._jobTask.promise;
      if (this._unloaded) return;
      this._activeJobId = job.id;
      const active = job.status === 'queued' || job.status === 'running';
      this.setData({ job, pending: active, running: active, actionError: job.error_message || '' });
      if (active) {
        if (this._visible !== false) this._pollTimer = setTimeout(() => this.checkJob(), 2500);
      } else {
        this._activeJobId = null;
        try { wx.removeStorageSync(this._pendingKey); } catch (error) { /* 不影响已保存结果 */ }
        this._savedPending = null;
        await this.refreshReports();
        if (job.review_id) await this.loadReport(job.review_id);
        await this.refreshPlan();
      }
    } catch (error) {
      if (!this._unloaded) this.setData({ jobError: error.message });
    } finally {
      this._jobTask = null;
      if (!this._unloaded) this.setData({ checkingJob: false });
    }
  },

  async changeTextPage(event) {
    if (!this.data.detail || this.data.textLoading) return;
    const direction = Number(event.currentTarget.dataset.direction);
    const offset = Math.max(0, this.data.textOffset + direction * 6000);
    if (offset >= this.data.textTotal) return;
    this.setData({ textLoading: true, detailError: '' });
    const id = this.data.detail.id;
    try {
      this._textTask = membership.getText(id, this._userId, offset);
      const result = await this._textTask.promise;
      if (!this._unloaded && this.data.detail && this.data.detail.id === id) {
        this.setData({ 'detail.report.rewritten_text': result.text, textOffset: result.offset, textTotal: result.total_chars });
      }
    } catch (error) { if (!this._unloaded) this.setData({ detailError: error.message }); }
    finally { if (!this._unloaded) this.setData({ textLoading: false }); }
  },

  acknowledgePending() {
    if (this.data.running || this.data.confirming || this.data.loading || this.data.listError) return;
    this.setData({ confirming: true });
    wx.showModal({
      title: '解除待确认状态',
      content: '请先核对历史报告与后端日志，确认上次请求已结束。解除状态不会取消后端任务；再次提交可能重复计费。确定解除？',
      confirmText: '确认解除',
      success: result => {
        if (this._unloaded) return;
        this.setData({ confirming: false });
        if (!result.confirm) return;
        try {
          wx.removeStorageSync(this._pendingKey);
          this.setData({ pending: false, actionError: '' });
        } catch (error) {
          this.setData({ actionError: '无法解除本地待确认状态' });
        }
      },
      fail: () => { if (!this._unloaded) this.setData({ confirming: false }); }
    });
  },

  copyRewrittenText() {
    if (!this.data.detail || !this.data.detail.isNaturalized || this.data.textLoading) return;
    wx.setClipboardData({ data: this.data.detail.report.rewritten_text });
  },

  onUnload() {
    this._unloaded = true;
    if (this._pollTimer) clearTimeout(this._pollTimer);
    this._detailVersion = (this._detailVersion || 0) + 1;
    ['_listTask', '_detailTask', '_reviewTask', '_planTask', '_jobTask', '_textTask'].forEach(key => {
      if (this[key]) this[key].abort();
    });
    // 中止连接无法取消后端执行，pending 保留，回到页面后先核对报告。
  }
});
