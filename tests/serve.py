"""Test copy: its own data folder, port 8090, and a frame page that scrolls to a place and reports what it finds."""
import os, sys, time, tempfile, urllib.parse as up
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.environ.setdefault('YA_DATA', os.path.join(tempfile.gettempdir(), 'ya-test-data'))
from wsgiref.simple_server import make_server
from server import Server, Quiet
from app.web import application
from app import hindi; hindi.free = lambda L, S: ['हिंदी ' + x for x in L]  # tests never use the real translation service
def app(env, start):
    if env['PATH_INFO'] == '/__wait': time.sleep(8); start('200 OK', []); return [b'']
    if env['PATH_INFO'] == '/__look':
        q = {k: v[0] for k, v in up.parse_qs(env['QUERY_STRING']).items()}; s = q.get('s', '')
        js = f'''const W=f.contentWindow,D=W.document,s="{s}",go=()=>{{const t=D.querySelector('#track');W.scrollTo({{behavior:'instant',top:s[0]=='p'?+s.slice(1)*(t.offsetHeight-W.innerHeight):s[0]=='#'?D.querySelector(s).getBoundingClientRect().top+W.scrollY-70:(+s||0)*W.innerHeight}})}};
        setTimeout(go,2500);setTimeout(go,4500);setTimeout(()=>{{const o=[...D.querySelectorAll('body *')].filter(e=>{{const b=e.getBoundingClientRect();return b.width&&b.right>W.innerWidth+1&&!e.closest('.trap,.quotes,.vh,.skip')}});console.log('PAGE '+W.location.pathname+' wide '+(D.documentElement.scrollWidth-W.innerWidth)+' over '+o.slice(0,4).map(e=>e.tagName+'.'+e.className).join(' ')+' walk '+D.documentElement.classList.contains('walk'))}},6000)'''
        b = f'<body style="margin:0"><iframe id=f src="{q["u"]}" style="border:0;display:block;width:{q["w"]}px;height:{q["h"]}px"></iframe><img src=/__wait hidden><script>f.onload=()=>{{{js}}}</script>'.encode()
        start('200 OK', [('Content-Type', 'text/html')]); return [b]
    return application(env, start)
if __name__ == '__main__': make_server('127.0.0.1', int(os.environ.get('YA_PORT', 8090)), app, Server, Quiet).serve_forever()
