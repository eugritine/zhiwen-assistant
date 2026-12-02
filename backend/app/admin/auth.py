"""独立的本地管理员身份；小程序 user_id 不授予任何后台权限。"""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlparse
from dotenv import dotenv_values
from fastapi import HTTPException, Request

CONFIG_PATH = Path(__file__).resolve().parents[2] / '.env.admin'
COOKIE_NAME = 'zhiwen_admin_session'
SESSION_SECONDS = 8 * 60 * 60
_sessions = {}
_attempts = defaultdict(deque)
_login_nonces = {}
LOGIN_COOKIE = 'zhiwen_admin_login'


def local_only(request: Request):
    host = urlparse('http://' + request.headers.get('host', '')).hostname
    if request.client is None or request.client.host not in ('127.0.0.1', '::1') or host not in ('127.0.0.1', 'localhost', '::1'):
        raise HTTPException(status_code=403, detail='后台仅允许本机访问')


def same_origin(request: Request, allow_opaque=False):
    origin = request.headers.get('origin')
    expected = request.url.scheme + '://' + request.headers.get('host', '')
    if origin is not None and origin != expected and not (allow_opaque and origin == 'null'):
        raise HTTPException(status_code=403, detail='请求来源校验失败')
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(status_code=403, detail='不接受跨站后台请求')


def new_login_nonce():
    now = time.time()
    for key in list(_login_nonces):
        if _login_nonces[key] <= now:
            _login_nonces.pop(key, None)
    if len(_login_nonces) >= 128:
        _login_nonces.pop(next(iter(_login_nonces)))
    token = secrets.token_urlsafe(32)
    _login_nonces[token] = now + 300
    return token


def verify_login_nonce(request, token):
    cookie = request.cookies.get(LOGIN_COOKIE, '')
    expires = _login_nonces.pop(token, 0)
    if not token or not cookie or not hmac.compare_digest(token, cookie) or expires <= time.time():
        raise HTTPException(status_code=403, detail='登录校验已失效，请重新打开登录页')


def verify_password(password, encoded):
    try:
        name, rounds, salt, expected = encoded.split('$')
        if name != 'pbkdf2_sha256' or not 100000 <= int(rounds) <= 2000000:
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def login(username: str, password: str, client: str):
    now = time.time()
    recent = _attempts[client]
    while recent and recent[0] < now - 300:
        recent.popleft()
    if len(recent) >= 5:
        raise HTTPException(status_code=429, detail='登录尝试过多，请五分钟后再试')
    recent.append(now)
    config = dotenv_values(CONFIG_PATH)
    expected_user = config.get('ADMIN_USERNAME') or ''
    encoded = config.get('ADMIN_PASSWORD_HASH') or ''
    if not expected_user or not encoded:
        raise HTTPException(status_code=503, detail='管理员账号尚未配置')
    valid_password = verify_password(password, encoded)
    if not hmac.compare_digest(username.encode(), expected_user.encode()) or not valid_password:
        raise HTTPException(status_code=401, detail='账号或密码不正确')
    _attempts.pop(client, None)
    for key in list(_sessions):
        if _sessions[key]['expires_at'] <= now:
            _sessions.pop(key, None)
    token = secrets.token_urlsafe(32)
    _sessions[token] = {'expires_at': now + SESSION_SECONDS, 'csrf': secrets.token_urlsafe(24), 'username': expected_user}
    return token


def require_admin(request: Request):
    local_only(request)
    token = request.cookies.get(COOKIE_NAME, '')
    session = _sessions.get(token)
    if session is None or session['expires_at'] <= time.time():
        _sessions.pop(token, None)
        raise HTTPException(status_code=401, detail='请先登录管理员后台')
    return session


def require_write(request: Request):
    session = require_admin(request)
    csrf = request.headers.get('x-admin-csrf', '')
    if not hmac.compare_digest(csrf, session['csrf']):
        raise HTTPException(status_code=403, detail='后台操作校验失败，请刷新页面')
    # 内置浏览器的 opaque origin 仅在会话及 CSRF 均有效时接受。
    same_origin(request, allow_opaque=True)
    return session


def logout(request: Request):
    _sessions.pop(request.cookies.get(COOKIE_NAME, ''), None)
