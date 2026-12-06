import os,json,urllib.request,urllib.error,threading,time,hmac,base64,re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from decimal import Decimal
SYSTEM='''You are NeonAssist AI by Neon Nexus, a practical business assistant for African small businesses. Support English and Hausa, default to the user's language. Use NGN for Nigerian budgets. Ask for missing facts; never invent market data. Help with marketing, customer reply drafts, business planning and budgeting. Use the calculate_profit tool for supplied revenue and expenses. Give concrete next steps. Never claim to send messages or execute external actions. Do not request sensitive customer information.'''
TOOL={'type':'function','function':{'name':'calculate_profit','description':'Calculate profit and profit margin from revenue and expenses in the same currency','parameters':{'type':'object','properties':{'revenue':{'type':'number'},'expenses':{'type':'number'}},'required':['revenue','expenses'],'additionalProperties':False}}}
def profit(revenue,expenses):
 r,e=Decimal(str(revenue)),Decimal(str(expenses)); return {'profit':str(r-e),'margin_percent':str(round((r-e)/r*100,2)) if r else None}
lock=threading.Lock()
requests=[]
def agent(messages):
 key=os.environ.get('GEMINI_API_KEY')
 if not key: raise ValueError('Gemini is not configured yet.')
 with lock:
  now=time.monotonic(); requests[:]=[t for t in requests if now-t<60]
  if len(requests)>=5: raise ValueError('Please wait a minute before trying again.')
  requests.append(now)
 history=[{'role':'model' if m['role']=='assistant' else 'user','parts':[{'text':m['content']}]} for m in messages[-12:]]
 model=os.environ.get('GEMINI_MODEL','gemini-2.5-flash')
 if not re.fullmatch(r'[a-zA-Z0-9._-]+',model): raise ValueError('Invalid model configuration')
 declaration={k:v for k,v in TOOL['function'].items()}; declaration['parameters']={k:v for k,v in declaration['parameters'].items() if k!='additionalProperties'}
 for _ in range(3):
  payload={'systemInstruction':{'parts':[{'text':SYSTEM}]},'contents':history,'tools':[{'functionDeclarations':[declaration]}],'generationConfig':{'maxOutputTokens':2048}}
  req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',data=json.dumps(payload).encode(),headers={'x-goog-api-key':key,'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req,timeout=45) as response: data=json.load(response)
  except urllib.error.HTTPError as e:
   if e.code==429: raise ValueError('Gemini quota reached. Try again later.')
   raise ValueError('Gemini request failed (HTTP '+str(e.code)+'). Check model and API configuration.')
  content=data.get('candidates',[{}])[0].get('content',{})
  parts=content.get('parts',[]); calls=[p['functionCall'] for p in parts if 'functionCall' in p]
  if not calls: return '\n'.join(p['text'] for p in parts if 'text' in p and not p.get('thought')) or 'No response returned.'
  history.append(content); results=[]
  for call in calls:
   try: result=profit(**call.get('args',{})) if call['name']=='calculate_profit' else {'error':'Unknown tool'}
   except Exception: result={'error':'Invalid numbers'}
   results.append({'functionResponse':{'name':call['name'],'response':result}})
  history.append({'role':'user','parts':results})
 return 'Tool limit reached. Please simplify your request.'
class Handler(BaseHTTPRequestHandler):
 def authorized(self):
  password=os.environ.get('DEMO_PASSWORD','')
  expected='Basic '+base64.b64encode(('demo:'+password).encode()).decode()
  if password and hmac.compare_digest(self.headers.get('Authorization','').encode(),expected.encode()): return True
  self.send_response(401 if password else 503)
  if password: self.send_header('WWW-Authenticate','Basic realm="NeonAssist"')
  self.end_headers(); self.wfile.write(b'Login required' if password else b'Demo password not configured'); return False
 def do_GET(self):
  if not self.authorized(): return
  if self.path!='/': self.send_error(404); return
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(HTML.encode())
 def do_POST(self):
  if not self.authorized(): return
  try:
   if self.path!='/chat': raise ValueError('Unknown endpoint')
   n=int(self.headers.get('Content-Length',0));
   if n<1 or n>24000: raise ValueError('Message too long')
   data=json.loads(self.rfile.read(n)); messages=data['messages'];
   if not isinstance(messages,list) or any(m.get('role') not in ('user','assistant') or not isinstance(m.get('content'),str) for m in messages): raise ValueError('Invalid messages')
   result={'reply':agent(messages)}; status=200
  except ValueError as e: result={'error':str(e)};status=400
  except Exception: result={'error':'AI request failed. Check your API key, model, quota and internet connection.'};status=502
  self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(result).encode())
HTML='''<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>NeonAssist AI</title><style>body{background:#101014;color:#fff;font:16px system-ui;margin:0}main{max-width:760px;margin:auto;padding:24px}h1{font-size:36px;margin:12px 0;color:#ff47ac}small,p{color:#bcbcc5}button,textarea{font:inherit;border-radius:12px;padding:12px;border:1px solid #45454d}button{background:#24242c;color:white;cursor:pointer;margin:4px}#send{background:#ff47ac;color:#111;font-weight:bold}textarea{box-sizing:border-box;width:100%;background:#202027;color:white}article{white-space:pre-wrap;background:#22222a;padding:16px;border-radius:14px;margin:12px 0;line-height:1.6}.user{border-left:3px solid #ff47ac}footer{font-size:12px;color:#aaa}</style><main><small>NEON NEXUS / BUSINESS INTELLIGENCE</small><h1>NeonAssist AI</h1><p>Your business, one smarter step at a time.</p><div id="choices"></div><section id="chat" aria-live="polite"></section><form><textarea id="prompt" required rows="3" placeholder="Ask about your business…"></textarea><button id="send">Send message</button><button type="button" id="reset">New chat</button></form><footer>AI-generated guidance. Verify important decisions. Do not enter sensitive data.</footer></main><script>const messages=[],chat=document.querySelector('#chat'),input=document.querySelector('#prompt'),send=document.querySelector('#send');for(const [label,prompt] of [['Marketing','Create a 7-day marketing plan for a small business in Kano. Ask me about my business first.'],['Customer support','Help me draft a professional customer response.'],['Budget','Calculate my profit from ₦150,000 revenue and ₦95,000 expenses.'],['Business growth','Help me identify three practical growth priorities.'],['Hausa','Ka taimaka min da tsarin tallata kasuwanci.']]){let b=document.createElement('button');b.textContent=label;b.onclick=()=>{input.value=prompt;input.focus()};document.querySelector('#choices').append(b)}function add(role,content){let a=document.createElement('article');a.className=role;a.textContent=(role==='user'?'You':'NeonAssist')+'\\n'+content;chat.append(a);return a}document.querySelector('form').onsubmit=async e=>{e.preventDefault();let content=input.value.trim();if(!content||send.disabled)return;messages.push({role:'user',content});add('user',content);input.value='';send.disabled=true;let a=add('assistant','Thinking…');try{let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({messages})});let d=await r.json();if(!r.ok)throw Error(d.error);a.textContent='NeonAssist\\n'+d.reply;messages.push({role:'assistant',content:d.reply})}catch(e){a.textContent=e.message;messages.pop();input.value=content}finally{send.disabled=false}};document.querySelector('#reset').onclick=()=>{if(!send.disabled){messages.length=0;chat.replaceChildren()}};</script></html>'''
if __name__=='__main__':
 print('Open http://127.0.0.1:8000');ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8000'))),Handler).serve_forever()
