import json, secrets, time, threading, random, re, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
rooms={}; lock=threading.RLock(); questions=json.loads(Path(__file__).with_name('questions.json').read_text())
def norm(s):
 s=re.sub('[\u064b-\u065f\u0670ـ]','',s.strip().lower()); s=s.translate(str.maketrans('أإآىة','ااايه')); return re.sub(r'\s+','',re.sub(r'^ال','',s))
ALIASES = ["اسد ليث ضرغام", "قط بس هر بسه", "سيارة موتر", "هاتف جوال موبايل تلفون", "حاسوب كمبيوتر", "تلفاز تلفزيون", "ماء ماي", "بطاطس بطاطا", "طماطم بندورة", "ذرة ذره", "بنفسجي موف", "برتقالي اورنج", "رمادي رصاصي", "حذاء جزمة", "حافلة باص", "ثلاجة براد", "وسادة مخدة", "أريكة كنبة", "مصباح لمبة", "مقود سكان", "إطار تاير", "معلم مدرس", "طبيب دكتور", "أرز رز عيش", "ماعز عنز", "خروف ضأن", "برتقال برتقالة", "تفاح تفاحة", "موز موزة", "سنجاب سنجاب", "الإمارات امارات UAE", "السعودية سعودية", "مصر egypt", "دبي dubai", "أزرق blue", "أحمر red", "أخضر green", "أبيض white", "أسود black", "أصفر yellow"]
ALIAS = {norm(w):i for i,g in enumerate(ALIASES) for w in g.split()}
def valid_word(s):
 return bool(re.fullmatch(r'[\w\u064b-\u065f\u0670ـ]+',s.strip())) and '_' not in s and bool(norm(s))
def distance(a,b):
 row=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  new=[i]
  for j,y in enumerate(b,1):new.append(min(new[-1]+1,row[j]+1,row[j-1]+(x!=y)))
  row=new
 return row[-1]
def equivalent(a,b):
 a,b=norm(a),norm(b)
 if a==b or (a in ALIAS and b in ALIAS and ALIAS[a]==ALIAS[b]):return True
 if a.isdigit() or b.isdigit():return False
 return min(len(a),len(b))>=4 and distance(a,b)<=1
def deck():
 groups={}
 for q in questions:groups.setdefault(q.get('category','general'),[]).append(q)
 for g in groups.values():random.shuffle(g)
 out=[];last=None
 while groups:
  choices=[k for k in groups if k!=last] or list(groups)
  k=random.choice(choices);out.append(groups[k].pop());last=k
  if not groups[k]:del groups[k]
 return out[::-1]
def advance(r):
 if r['phase']!='play': return
 active=[p for p in r['players'].values() if p['alive']]; a=r['answers']; leader=r['leaderAnswer']
 if time.time()<r['deadline'] and (not leader or any(p['id'] not in a for p in active)): return
 if not leader: leader=random.choice(r['question']['answers']); r['leaderAnswer']=leader
 lost=[p for p in active if not a.get(p['id']) or not valid_word(a[p['id']]) or equivalent(a[p['id']],leader)]
 r['void']=bool(active) and len(lost)==len(active)
 if r['void']:
  lost=[p for p in lost if a.get(p['id']) and not valid_word(a[p['id']])]
  for p in lost:p['alive']=False;p['out']=r['round'];p['reason']='إجابة متعددة الكلمات أو غير صالحة'
  if not any(p['alive'] for p in r['players'].values()):r['phase']='finished';return
 if not r['void']:
  for p in lost: p['alive']=False;p['out']=r['round'];p['reason']='لم يجب' if not a.get(p['id']) else ('إجابة متعددة الكلمات أو غير صالحة' if not valid_word(a[p['id']]) else 'إجابة مطابقة أو متشابهة')
 r['phase']='finished' if sum(p['alive'] for p in r['players'].values())==1 else 'result'
def view(r,t):
 advance(r); public={k:r[k] for k in ['phase','round','mode','deadline','void','seconds']}; public.update(players=list(r['players'].values()),host=t==r['host'],me=t,question=r.get('question',{}).get('text',''),submitted=t in r['answers'] or (t==r['host'] and r['mode']=='human' and bool(r['leaderAnswer'])),count=len(r['answers']))
 if r['phase'] in ('result','finished'):public.update(answers=r['answers'],leaderAnswer=r['leaderAnswer'])
 return public
class H(BaseHTTPRequestHandler):
 def reply(self,x,status=200):
  b=json.dumps(x,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path.split('?')[0]=='/':
   b=Path(__file__).with_name('index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(b)
  else:self.reply({'error':'غير موجود'},404)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert n<=8192
   d=json.loads(self.rfile.read(n)); action=d['action']; name=str(d.get('name','')).strip()[:40]; t=d.get('token',''); code=d.get('room','').upper()
   with lock:
    if action=='create':
     assert name,'اكتب اسمك'; code=secrets.token_hex(3).upper();t=secrets.token_urlsafe(24);mode=d.get('mode');assert mode in ('human','auto');r=dict(host=t,mode=mode,players={},phase='lobby',round=0,deadline=0,void=False,seconds=max(10,min(60,int(d.get('seconds',30)))),answers={},leaderAnswer='',deck=deck());rooms[code]=r
     if mode=='auto':r['players'][t]=dict(id=t,name=name,alive=True,out=0)
    else:
     r=rooms.get(code);assert r,'الغرفة غير موجودة';advance(r)
     if action=='join':
      assert r['phase']=='lobby','اللعبة بدأت';assert name,'اكتب اسمك';assert len(r['players'])<100,'الغرفة ممتلئة';t=secrets.token_urlsafe(24);r['players'][t]=dict(id=t,name=name,alive=True,out=0)
     else:
      assert t==r['host'] or t in r['players'],'غير مصرح'
      if action=='next':
       assert t==r['host'] and r['phase'] in ('lobby','result'),'لا يمكن بدء الجولة';assert sum(p['alive'] for p in r['players'].values())>=2,'تحتاج لاعبين على الأقل';
       if not r['deck']:r['deck']=deck()
       r['question']=r['deck'].pop();r['round']+=1;r['phase']='play';r['deadline']=time.time()+r['seconds'];r['answers']={};r['leaderAnswer']=random.choice(r['question']['answers']) if r['mode']=='auto' else '';r['void']=False
      elif action=='answer':
       assert r['phase']=='play','انتهت الجولة';a=str(d.get('answer','')).strip()[:100];assert a,'اكتب إجابة'
       if t==r['host'] and r['mode']=='human':assert valid_word(a),'إجابة القائد يجب أن تكون كلمة واحدة';assert not r['leaderAnswer'],'تم الإرسال';r['leaderAnswer']=a
       else:assert r['players'][t]['alive'] and t not in r['answers'],'لا يمكن الإرسال';r['answers'][t]=a
      elif action=='kick':
       assert t==r['host'],'غير مصرح';assert r['phase']!='finished','انتهت اللعبة';idx=int(d.get('player',-1));players=list(r['players'].values());assert 0<=idx<len(players),'لاعب غير موجود';p=players[idx];assert p['id']!=t and p['alive'],'لا يمكن طرد اللاعب';p['alive']=False;p['out']=r['round'];p['reason']='استبعاد بقرار القائد';
       if r['phase']!='lobby' and sum(x['alive'] for x in players)<=1:r['phase']='finished'
      elif action!='state':raise ValueError('طلب غير معروف')
    v=view(r,t); # never expose authentication tokens of other players
    ids={p['id']:str(i) for i,p in enumerate(v['players'])};v['players']=[dict(p,id=ids[p['id']]) for p in v['players']];v['me']=ids.get(t,'host');
    if 'answers' in v:v['answers']={ids[k]:a for k,a in v['answers'].items()}
    self.reply(dict(room=code,token=t,state=v))
  except Exception as e:self.reply({'error':str(e) or 'طلب غير صالح'},400)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),H).serve_forever()
