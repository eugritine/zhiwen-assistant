Page({
  goExpert() { wx.navigateTo({ url: "/pages/expert/expert" }); },
  goMembership() { wx.navigateTo({ url: "/pages/membership/membership" }); },
  goUpload() {
    wx.navigateTo({
      url: "/pages/upload/upload"
    });
  },

  goHistory() {
    wx.navigateTo({
      url: "/pages/history/history"
    });
  }
});
