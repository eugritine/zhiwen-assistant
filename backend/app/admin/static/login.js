const value = new URLSearchParams(location.search).get('error');
if (value) {
  const element = document.getElementById('login-error');
  element.hidden = false;
  element.textContent = value === 'rate' ? '登录尝试过多，请五分钟后再试。' : '账号或密码不正确，请重新输入。';
}
