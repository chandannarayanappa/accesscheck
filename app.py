"""Local browser interface. Run python app.py then open http://127.0.0.1:PORT."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from pathlib import Path
from html import escape
import json
from accesscheck import audit
TITLE='AccessCheck'
DESCRIPTION='Identify potential accessibility barriers in static HTML without uploading content.'
PROMPT='HTML source'
SAMPLE=Path(__file__).with_name('example.html').read_text(encoding='utf-8')
PORT=8766

def table(headers, rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+escape(str(h))+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'

def result_view(result):
    s=result['summary']
    return '<div class="metrics">'+''.join('<div class="metric"><strong>'+str(s[k])+'</strong>'+label+'</div>' for k,label in [('errors','Potential errors'),('review','Manual review flags'),('elements','Elements inspected')])+'</div><h3>Findings</h3>'+table(['Line','Rule','Severity','Element','Remediation'],[[f[k] for k in ('line','rule','severity','element','message')] for f in result['findings']])+'<p>'+escape(result['limitations'])+'</p>'

def page(value=SAMPLE, result=None, error=None):
    output=''
    if error: output='<section role="alert"><h2>Input error</h2><p>'+escape(error)+'</p></section>'
    elif result is not None: output='<section aria-labelledby="results"><h2 id="results">Results</h2>'+result_view(result)+'<details><summary>Full JSON report</summary><pre>'+escape(json.dumps(result,indent=2))+'</pre></details></section>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+TITLE+'</title><style>'
    '*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#15312d;font:16px/1.6 system-ui,sans-serif}header{background:#123c35;color:white;padding:34px max(5vw,20px)}main{max-width:1100px;margin:auto;padding:24px}h1{font-size:clamp(2rem,5vw,3rem);margin:0}header p{max-width:70ch}section,form{background:white;border:1px solid #c8d9d4;border-radius:12px;padding:24px;margin-bottom:20px}label{display:block;font-weight:700;margin-bottom:8px}textarea{width:100%;min-height:300px;font:14px/1.5 monospace;color:#18362f;background:#f9fbfa;border:1px solid #68867e;border-radius:8px;padding:12px}button{background:#155c49;color:white;border:0;border-radius:8px;padding:12px 24px;font-size:1rem;font-weight:700;cursor:pointer;margin-top:12px}a{color:#155c49}a:focus-visible,button:focus-visible,textarea:focus-visible{outline:3px solid #b45a0a;outline-offset:3px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:10px;border-bottom:1px solid #d6e2de;vertical-align:top}th{background:#e4f1eb}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f1;padding:12px}details{margin-top:20px}.metrics{display:flex;flex-wrap:wrap;gap:16px}.metric{flex:1;min-width:135px;background:#e9f3ef;padding:14px;border-radius:8px}.metric strong{display:block;font-size:1.8rem}footer{padding:0 24px 24px;text-align:center;color:#36584f}</style></head><body><header><h1>'+TITLE+'</h1><p>'+DESCRIPTION+'</p></header><main><form method="post" action="/run"><label for="source">'+PROMPT+'</label><p id="help">Edit the bundled synthetic example or replace it with your own input. Processing happens locally.</p><textarea id="source" name="source" aria-describedby="help" required>'+escape(value)+'</textarea><button type="submit">Run analysis</button> <a href="/">Reset example</a></form>'+output+'</main><footer>Open-source-ready prototype • Local processing • Human review required</footer></body></html>').encode('utf-8', errors='backslashreplace')

class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def allowed_request(self):
        port = self.server.server_port
        host = self.headers.get('Host')
        origin = self.headers.get('Origin')
        return host in {f'127.0.0.1:{port}', f'localhost:{port}'} and (
            origin is None or origin == f'http://{host}'
        )

    def reply(self,status,body):
        self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"); self.send_header('Cache-Control','no-store'); self.send_header('Referrer-Policy','no-referrer'); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if not self.allowed_request():
            self.reply(403, b'Forbidden')
            return
        if self.path!='/': self.reply(404,b'Not found'); return
        self.reply(200,page())
    def do_POST(self):
        if not self.allowed_request():
            self.reply(403, b'Forbidden')
            return
        if self.path!='/run': self.reply(404,b'Not found'); return
        if self.headers.get_content_type()!='application/x-www-form-urlencoded': self.reply(415,b'Unsupported media type'); return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=2500000: raise ValueError('Input size out of bounds')
            form=parse_qs(self.rfile.read(length).decode('utf-8'),keep_blank_values=True,max_num_fields=5)
            value=form.get('source',[''])[0]
            if not value.strip(): raise ValueError('Provide an input to analyze')
            if len(value)>200000: raise ValueError('Input is too large')
            result=audit(value)
        except (ValueError,UnicodeError) as e:
            self.reply(400,page(locals().get('value',SAMPLE),error=str(e))); return
        self.reply(200,page(value,result))
    def log_message(self,*args): pass

def main():
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--port',type=int,default=PORT); args=parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        print(f'{TITLE}: http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
