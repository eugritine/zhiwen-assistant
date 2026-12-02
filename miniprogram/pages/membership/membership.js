const membership = require('../../utils/membership-api');
Page({
  data: { loading: false, status: null, expires: '', error: '' },
  onLoad() { this._unloaded = false; },
  onShow() { this.refresh(); },
  async refresh() {
    if (this.data.loading) return;
    this.setData({ loading: true, error: '' });
    try {
      this._task = membership.getStatus(getApp().globalData.userId);
      const status = await this._task.promise;
      if (!this._unloaded) this.setData({ status, expires: status.expires_at ?
        new Date(status.expires_at).toLocaleDateString() : '' });
    } catch (error) {
      if (!this._unloaded) this.setData({ error: error.message });
    } finally {
      if (!this._unloaded) this.setData({ loading: false });
    }
  },
  onUnload() { this._unloaded = true; if (this._task) this._task.abort(); }
});
