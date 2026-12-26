"""Passwords and sessions. Passwords are kept as scrypt hashes, session tokens as SHA-256 hashes."""
import os, json, hashlib, hmac, secrets
from . import store

DAYS = 7
VISIT = 12 * 3600  # without "Keep me signed in": until the browser closes, and never longer than this


def make(password):
    salt = secrets.token_bytes(16)
    return salt.hex() + ':' + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def check(password, saved):
    salt, h = saved.split(':')
    return hmac.compare_digest(hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex(), h)


NOBODY = make(secrets.token_hex(8))  # compared against when the email is unknown, so both cases take the same time
sha = lambda t: hashlib.sha256(t.encode()).hexdigest()


def weak(p):
    if len(p) < 10: return 'Use at least 10 characters.'
    if len(set(p)) < 5 or p.lower() in ('password123', 'yogiassociates', '1234567890'): return 'Choose a password that is harder to guess.'


def sign_in(c, email, password, keep=True):
    u = c.execute('SELECT * FROM users WHERE email=?', (email.strip(),)).fetchone()
    ok = check(password, u['pass'] if u else NOBODY)
    return start(c, u['id'], keep) if u and ok and not u['off'] else None


def start(c, uid, keep=True):
    t = secrets.token_urlsafe(32)
    c.execute('INSERT INTO sessions VALUES(?,?,?)', (sha(t), uid, store.now() + (DAYS * 86400 if keep else VISIT)))
    return t


def who(c, token):
    if not token: return None
    r = c.execute('SELECT users.id,name,email,role,areas,cases,fresh,reach_mail FROM sessions JOIN users ON users.id=user_id WHERE token=? AND expires>? AND off=0', (sha(token), store.now())).fetchone()
    return {**dict(r), 'areas': json.loads(r['areas'] or '[]')} if r else None


CODE, TRIES = 600, 5  # a reset code works for 10 minutes and for 5 tries


def _seal(c, uid, code): return hmac.new(store.get(c, 'secret').encode(), f'reset:{uid}:{code}'.encode(), hashlib.sha256).hexdigest()


def reset_code(c, uid):
    """A new 6-digit code. An earlier one stops working. Only its seal is kept."""
    code = f'{secrets.randbelow(10**6):06d}'
    c.execute('INSERT INTO resets VALUES(?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET code=excluded.code,expires=excluded.expires,tries=0', (uid, _seal(c, uid, code), store.now() + CODE)); return code


def reset(c, uid, code, password):
    """True when the code was right: the password is new, every device is signed out, and the code is used up."""
    if not c.execute('UPDATE resets SET tries=tries+1 WHERE user_id=? AND tries<? AND expires>?', (uid, TRIES, store.now())).rowcount: return False
    if not c.execute('DELETE FROM resets WHERE user_id=? AND code=?', (uid, _seal(c, uid, code))).rowcount: return False
    c.execute('UPDATE users SET pass=?,fresh=0 WHERE id=?', (make(password), uid)); c.execute('DELETE FROM sessions WHERE user_id=?', (uid,)); return True


def setup_code():
    """On a public server the first sign-in needs this code, which only someone with access to the files can read."""
    p = os.path.join(store.DATA, 'setup-code.txt')
    if not os.path.exists(p): open(p, 'w').write(secrets.token_hex(4))
    return open(p).read().strip()
