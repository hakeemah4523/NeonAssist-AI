import os,json,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from decimal import Decimal
SYSTEM='''You are NeonAssist AI by Neon Nexus, a practical business assistant for African small businesses. Support English and Hausa, default to the user's language. Use NGN for Nigerian budgets. Ask for missing facts; never invent market data. Help with marketing, customer reply drafts, business planning and budgeting. Use the calculate_profit tool for supplied revenue and expenses. Give concrete next steps. Never claim to send messages or execute external actions. Do not request sensitive customer information.'''
TOOL={'type':'function','function':{'name':'calculate_profit','description':'Calculate profit and profit margin from revenue and expenses in the same currency','parameters':{'type':'object','properties':{'revenue':{'type':'number'},'expenses':{'type':'number'}},'required':['revenue','expenses'],'additionalProperties':False}}}
def profit(revenue,expenses):
 r,e=Decimal(str(revenue)),Decimal(str(expenses)); return {'profit':str(r-e),'margin_percent':str(round((r-e)/r*100,2)) if r else None}
def agent(messages):
 key=os.environ.get('OPENAI_API_KEY');
 if not key: raise ValueError('Set OPENAI_API_KEY on the server to enable live AI.')
 history=[{'role':'system','content':SYSTEM}]+messages[-20:]
 for _ in range(4):
  req=urllib.request.Request('https://api.openai.com/v1/chat/completions',data=json.dumps({'model':os.environ.get('OPENAI_MODEL','gpt-4.1-mini'),'messages':history,'tools':[TOOL]}).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=60) as response: msg=json.load(response)['choices'][0]['message']
  if not msg.get('tool_calls'): return msg.get('content') or 'No response returned.'
  history.append(msg)
  for call in msg['tool_calls']:
   try: result=profit(**json.loads(call['function']['arguments'])) if call['function']['name']=='calculate_profit' else {'error':'Unknown tool'}
   except Exception: result={'error':'Invalid numbers'}
   history.append({'role':'tool','tool_call_id':call['id'],'content':json.dumps(result)})
 return 'Tool limit reached. Please simplify your request.'
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path!='/': self.send_error(404); return
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(HTML.encode())
 def do_POST(self):
  try:
   if self.path!='/chat': raise ValueError('Unknown endpoint')
   n=int(self.headers.get('Content-Length',0));
   if n>100000: raise ValueError('Message too long')
   data=json.loads(self.rfile.read(n)); messages=data['messages'];
   if not isinstance(messages,list) or any(m.get('role') not in ('user','assistant') or not isinstance(m.get('content'),str) for m in messages): raise ValueError('Invalid messages')
   result={'reply':agent(messages)}; status=200
  except ValueError as e: result={'error':str(e)};status=400
  except Exception: result={'error':'AI request failed. Check your API key, model, billing and internet connection.'};status=502
  self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(result).encode())
HTML='''<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>NeonAssist AI</title><style>body{background:#101014;color:#fff;font:16px system-ui;margin:0}main{max-width:760px;margin:auto;padding:24px}h1{font-size:36px;margin:12px 0;color:#ff47ac}small,p{color:#bcbcc5}button,textarea{font:inherit;border-radius:12px;padding:12px;border:1px solid #45454d}button{background:#24242c;color:white;cursor:pointer;margin:4px}#send{background:#ff47ac;color:#111;font-weight:bold}textarea{box-sizing:border-box;width:100%;background:#202027;color:white}article{white-space:pre-wrap;background:#22222a;padding:16px;border-radius:14px;margin:12px 0;line-height:1.6}.user{border-left:3px solid #ff47ac}footer{font-size:12px;color:#aaa}</style><main><small>NEON NEXUS / BUSINESS INTELLIGENCE</small><h1>NeonAssist AI</h1><p>Your business, one smarter step at a time.</p><div id="choices"></div><section id="chat" aria-live="polite"></section><form><textarea id="prompt" required rows="3" placeholder="Ask about your business…"></textarea><button id="send">Send message</button><button type="button" id="reset">New chat</button></form><footer>AI-generated guidance. Verify important decisions. Do not enter sensitive data.</footer></main><script>const messages=[],chat=document.querySelector('#chat'),input=document.querySelector('#prompt'),send=document.querySelector('#send');for(const [label,prompt] of [['Marketing','Create a 7-day marketing plan for a small business in Kano. Ask me about my business first.'],['Customer support','Help me draft a professional customer response.'],['Budget','Calculate my profit from ₦150,000 revenue and ₦95,000 expenses.'],['Business growth','Help me identify three practical growth priorities.'],['Hausa','Ka taimaka min da tsarin tallata kasuwanci.']]){let b=document.createElement('button');b.textContent=label;b.onclick=()=>{input.value=prompt;input.focus()};document.querySelector('#choices').append(b)}function add(role,content){let a=document.createElement('article');a.className=role;a.textContent=(role==='user'?'You':'NeonAssist')+'\\n'+content;chat.append(a);return a}document.querySelector('form').onsubmit=async e=>{e.preventDefault();let content=input.value.trim();if(!content||send.disabled)return;messages.push({role:'user',content});add('user',content);input.value='';send.disabled=true;let a=add('assistant','Thinking…');try{let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({messages})});let d=await r.json();if(!r.ok)throw Error(d.error);a.textContent='NeonAssist\\n'+d.reply;messages.push({role:'assistant',content:d.reply})}catch(e){a.textContent=e.message;messages.pop();input.value=content}finally{send.disabled=false}};document.querySelector('#reset').onclick=()=>{if(!send.disabled){messages.length=0;chat.replaceChildren()}};</script></html>'''
if __name__=='__main__':
 print('Open http://127.0.0.1:8000');ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8000'))),Handler).serve_forever()
