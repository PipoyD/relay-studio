import os, sys, json, glob, shutil, subprocess, threading, queue, uuid, datetime, base64, io, re, time
from pathlib import Path
from collections import deque
import tkinter as tk
from tkinter import ttk
import urllib.request, urllib.parse, urllib.error, mimetypes
from tkinter import filedialog, messagebox
# Windowed PyInstaller and pythonw provide no standard streams.
if sys.stdout is None: sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None: sys.stderr = open(os.devnull, "w", encoding="utf-8")
import customtkinter as ctk
from PIL import Image, ImageTk

APP = 'Relay — Claude API Workspace'
ROOT = Path(os.environ.get('CLAUDE_CONFIG_DIR', str(Path.home()/'.claude')))/'projects'
COL = {'bg':'#10151d','side':'#171e29','panel':'#1c2633','line':'#29384a','ink':'#edf2f7','muted':'#9aafc4','accent':'#54c8ab','blue':'#8cb8f7','danger':'#e87983'}
ctk.set_appearance_mode('dark'); ctk.set_default_color_theme('blue')

def records(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                rec=json.loads(line)
                if isinstance(rec, dict): yield rec
            except (ValueError,TypeError): continue

def contents(obj):
    if isinstance(obj,str):
        if obj: yield ('text',obj)
    elif isinstance(obj,list):
        for item in obj: yield from contents(item)
    elif isinstance(obj,dict):
        typ=obj.get('type')
        if typ in ('text','input_text','output_text') and isinstance(obj.get('text'),str): yield ('text',obj['text'])
        elif typ in ('image','input_image'):
            src=obj.get('source') or obj
            if isinstance(src,dict) and isinstance(src.get('data'),str): yield ('image',src['data'])
        elif typ=='tool_result': yield from contents(obj.get('content'))
        elif typ=='tool_use': yield ('tool',obj.get('name','Outil'))
        elif typ=='image_url':
            v=obj.get('image_url'); v=v.get('url') if isinstance(v,dict) else v
            if isinstance(v,str) and v.startswith('data:image/'): yield ('image',v.split(',',1)[-1])

def clean_title(s):
    s=re.sub(r'<[^>]+>',' ',s).strip(); return ' '.join(s.split())[:130]

def get_meta(path):
    title=''; cwd=''; sid=path.stem; custom=''; first=''; parent=None; branch=''; latest=False
    try:
        for i,r in enumerate(records(path)):
            if r.get('isSidechain'): continue
            cwd=cwd or r.get('cwd',''); sid=r.get('sessionId') or sid; branch=branch or r.get('gitBranch','')
            if r.get('type')=='derived-from':
                links=[x for x in r.get('sessions',[]) if isinstance(x,dict) and x.get('type')=='claude_code_session' and x.get('id')!=sid]
                if links: parent=links[0].get('id')
            if r.get('type') in ('custom-title','title'): custom=r.get('customTitle') or r.get('title') or custom
            if r.get('type')=='user' and not r.get('isMeta'):
                for kind,t in contents(r.get('message',{}).get('content')):
                    if kind=='text' and not t.startswith(('<local-command','<command-name','<system-reminder')):
                        first=first or clean_title(t); break
            if i>=75 or (cwd and first): break
        # Titles are often appended at the end of transcripts.
        with open(path,'rb') as f:
            f.seek(max(0,path.stat().st_size-262144)); tail=f.read().decode('utf-8','replace')
        initial_cwd=cwd
        for l in tail.splitlines():
            try:
                r=json.loads(l)
                if r.get('type') in ('custom-title','title'): custom=r.get('customTitle') or r.get('title') or custom
                if r.get('type')=='summary': title=r.get('summary') or title
                if r.get('sessionId')==sid and not r.get('isSidechain') and not r.get('isMeta') and r.get('type') in ('user','assistant') and r.get('cwd'):
                    cwd=r['cwd']; branch=r.get('gitBranch',''); latest=True
            except Exception: pass
        if not latest:
            for r in reverse_records(path):
                if r.get('sessionId')==sid and not r.get('isSidechain') and not r.get('isMeta') and r.get('type') in ('user','assistant') and r.get('cwd'):
                    cwd=r['cwd']; branch=r.get('gitBranch',''); break
        return {'id':sid,'file':str(path),'cwd':cwd,'initial_cwd':initial_cwd,'branch':branch,'title':custom or title or first or 'Conversation sans titre','mtime':path.stat().st_mtime,'parent':parent}
    except (OSError,ValueError): return None

_META_CACHE={}
_META_CACHE_ROOT=None
_META_LOCK=threading.RLock()
_INDEX_VERSION=2

def scan_sessions(index_path=None):
    """Cache metadata only; transcripts remain the source of truth."""
    global _META_CACHE_ROOT
    index_path=Path(index_path) if index_path else None
    root_key=(str(ROOT.resolve()),str(index_path) if index_path else '')
    with _META_LOCK:
        changed=False
        if _META_CACHE_ROOT!=root_key:
            _META_CACHE.clear(); _META_CACHE_ROOT=root_key
            if index_path:
                try:
                    obj=json.loads(index_path.read_text(encoding='utf-8'))
                    if obj.get('version')==_INDEX_VERSION and obj.get('root')==root_key[0]:
                        for k,v in obj.get('entries',{}).items():
                            if isinstance(v,list) and len(v)==2 and isinstance(v[0],list) and isinstance(v[1],dict) and {'id','file','cwd','mtime','title'}<=v[1].keys() and v[1]['file']==k:
                                _META_CACHE[k]=(tuple(v[0]),v[1])
                except (OSError,ValueError,TypeError,AttributeError):pass
        found=[];seen=set()
        for p in ROOT.glob('*/*.jsonl'):
            if p.name.startswith('agent-'): continue
            try:
                st=p.stat();stamp=(st.st_mtime_ns,st.st_size);key=str(p);seen.add(key)
                cached=_META_CACHE.get(key)
                if cached and cached[0]==stamp:m=cached[1]
                else:
                    m=get_meta(p);changed=True
                    if m:_META_CACHE[key]=(stamp,m)
                    else:_META_CACHE.pop(key,None)
                if m:found.append(m)
            except OSError:continue
        for key in set(_META_CACHE)-seen:_META_CACHE.pop(key,None);changed=True
        if changed and index_path:
            tmp=index_path.with_name(index_path.name+'-'+uuid.uuid4().hex+'.tmp')
            try:
                index_path.parent.mkdir(parents=True,exist_ok=True)
                tmp.write_text(json.dumps({'version':_INDEX_VERSION,'root':root_key[0],'entries':_META_CACHE},ensure_ascii=False),encoding='utf-8');os.replace(tmp,index_path)
            except OSError:pass
            finally:
                try:tmp.unlink(missing_ok=True)
                except OSError:pass
        return sorted(found,key=lambda r:r['mtime'],reverse=True)

def reverse_records(path,chunk=1024*1024):
    """Read JSONL from newest backwards, without scanning the entire transcript."""
    try:
        with open(path,'rb') as f:
            pos=f.seek(0,2);carry=b''
            while pos:
                length=min(chunk,pos);pos-=length;f.seek(pos)
                buf=f.read(length)+carry;lines=buf.split(b'\n');carry=lines.pop(0)
                for line in reversed(lines):
                    if line.strip():
                        try:
                            rec=json.loads(line)
                            if isinstance(rec,dict):yield rec
                        except (ValueError,UnicodeDecodeError):pass
            if carry.strip():
                try:
                    rec=json.loads(carry)
                    if isinstance(rec,dict):yield rec
                except (ValueError,UnicodeDecodeError):pass
    except OSError:return

def transcript(path):
    out=deque(maxlen=1500)
    for r in records(path):
        if r.get('isSidechain') or r.get('isMeta'): continue
        typ=r.get('type'); msg=r.get('message',{})
        if typ not in ('user','assistant') or not isinstance(msg,dict): continue
        c=msg.get('content'); role=typ
        if isinstance(c,list) and any(isinstance(i,dict) and i.get('type')=='tool_result' for i in c):
            # Keep screenshots from tool outputs, not huge raw command dumps.
            blocks=[(k,v) for k,v in contents(c) if k=='image']; role='capture'
        else: blocks=list(contents(c))
        if blocks: out.append((role,blocks))
    return list(out)

def exe_path():
    found=shutil.which('claude.exe') or shutil.which('claude')
    if found:return found
    local=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'AppData/Local')))
    candidates=(Path.home()/'.local/bin/claude.exe',Path.home()/'.local/bin/claude',local/'Microsoft/WinGet/Links/claude.exe',local/'Programs/claude/claude.exe',Path.home()/'scoop/shims/claude.exe')
    return next((str(p) for p in candidates if p.is_file()),None)

class RelayLegacy(ctk.CTk):
    def __init__(self):
        super().__init__(); self.title(APP); self.geometry('1320x840'); self.minsize(1000,650); self.configure(fg_color=COL['bg'])
        self.sessions=[]; self.selected=None; self.history=[]; self.shown=0; self.session_id=None; self.proc=None; self.running=False; self.q=queue.Queue(); self.render_token=0; self.imgrefs=[]; self.current_cost=0.; self.pending=[]; self.write_lock=threading.Lock(); self.partial=False; self.current_role=''; self.settings_summary=''; self.run_images=set(); self.cancelled=False
        self.key=tk.StringVar(); self.project=tk.StringVar(value=str(Path.home())); self.search=tk.StringVar(); self.model=tk.StringVar(value='opus'); self.budget=tk.StringVar(value='5'); self.mode=tk.StringVar(value='Demander'); self.search.trace_add('write',lambda *_: self.render_sessions())
        self.build(); self.protocol('WM_DELETE_WINDOW',self.on_close); self.after(80,self.poll); self.refresh()
    def button(self,parent,text,command,**kw): return ctk.CTkButton(parent,text=text,command=command,height=kw.pop('height',34),corner_radius=9,fg_color=kw.pop('fg_color',COL['panel']),hover_color=COL['line'],text_color=kw.pop('text_color',COL['ink']),**kw)
    def label(self,parent,text,**kw): return ctk.CTkLabel(parent,text=text,text_color=kw.pop('text_color',COL['muted']),**kw)
    def build(self):
        self.grid_columnconfigure(1,weight=1); self.grid_rowconfigure(0,weight=1)
        side=ctk.CTkFrame(self,fg_color=COL['side'],corner_radius=0,width=330); side.grid(row=0,column=0,sticky='nsew'); side.grid_propagate(False); side.grid_columnconfigure(0,weight=1); side.grid_rowconfigure(5,weight=1)
        self.label(side,'R E L A Y',font=('Segoe UI',26,'bold'),text_color=COL['accent']).grid(row=0,column=0,padx=20,pady=(20,0),sticky='w')
        self.label(side,'ESPACE DE TRAVAIL • API ANTHROPIC',font=('Segoe UI',10,'bold')).grid(row=1,column=0,padx=20,pady=(0,13),sticky='w')
        self.button(side,'+  Nouvelle conversation',self.new_session,fg_color='#285d53').grid(row=2,column=0,padx=16,pady=4,sticky='ew')
        ctk.CTkEntry(side,textvariable=self.search,placeholder_text='Rechercher une conversation...',height=36,fg_color=COL['bg'],border_color=COL['line']).grid(row=3,column=0,padx=16,pady=7,sticky='ew')
        row=ctk.CTkFrame(side,fg_color='transparent'); row.grid(row=4,column=0,padx=16,sticky='ew'); row.grid_columnconfigure(0,weight=1)
        self.session_count=self.label(row,'Sessions locales'); self.session_count.grid(row=0,column=0,sticky='w'); self.button(row,'↻',self.refresh,width=36).grid(row=0,column=1)
        self.slist=tk.Listbox(side,bg=COL['side'],fg=COL['ink'],selectbackground='#294f5b',selectforeground='white',borderwidth=0,highlightthickness=0,activestyle='none',font=('Segoe UI',11),exportselection=False); self.slist.grid(row=5,column=0,padx=(12,5),pady=(8,10),sticky='nsew'); self.slist.bind('<<ListboxSelect>>',self.choose)
        self.visible=[]; self.label(side,'Historique local • Aucun envoi automatique',font=('Segoe UI',10)).grid(row=6,column=0,padx=10,pady=(0,15))
        main=ctk.CTkFrame(self,fg_color=COL['bg'],corner_radius=0); main.grid(row=0,column=1,sticky='nsew'); main.grid_columnconfigure(0,weight=1); main.grid_rowconfigure(3,weight=1)
        header=ctk.CTkFrame(main,fg_color=COL['bg']); header.grid(row=0,column=0,padx=22,pady=(16,8),sticky='ew'); header.grid_columnconfigure(0,weight=1)
        self.title_label=self.label(header,'Nouvelle conversation',font=('Segoe UI',22,'bold'),text_color=COL['ink'],anchor='w'); self.title_label.grid(row=0,column=0,sticky='ew'); self.button(header,'Intégrations',self.show_integrations,width=105).grid(row=0,column=1,padx=5); self.button(header,'Console API',lambda: __import__('webbrowser').open('https://platform.claude.com/settings/billing'),width=105).grid(row=0,column=2)
        settings=ctk.CTkFrame(main,fg_color=COL['side'],corner_radius=12); settings.grid(row=1,column=0,padx=22,pady=(0,8),sticky='ew'); settings.grid_columnconfigure(1,weight=1)
        self.label(settings,'Dossier').grid(row=0,column=0,padx=12,pady=6); ctk.CTkEntry(settings,textvariable=self.project,height=30,fg_color=COL['bg'],border_color=COL['line']).grid(row=0,column=1,padx=3,pady=6,sticky='ew'); self.button(settings,'Parcourir',self.pick_dir,width=84).grid(row=0,column=2,padx=8,pady=5)
        self.label(settings,'Clé API').grid(row=1,column=0,padx=12,pady=6); self.key_entry=ctk.CTkEntry(settings,textvariable=self.key,show='•',placeholder_text='Clé Anthropic (gardée uniquement en mémoire)',height=30,fg_color=COL['bg'],border_color=COL['line']); self.key_entry.grid(row=1,column=1,padx=3,pady=6,sticky='ew'); self.button(settings,'Effacer',lambda:self.key.set(''),width=84).grid(row=1,column=2,padx=8,pady=5)
        opts=ctk.CTkFrame(main,fg_color='transparent'); opts.grid(row=2,column=0,padx=22,pady=(0,8),sticky='ew'); opts.grid_columnconfigure(6,weight=1)
        self.label(opts,'Modèle').grid(row=0,column=0,padx=(0,6)); ctk.CTkComboBox(opts,variable=self.model,values=['opus','sonnet','haiku'],width=116,height=30).grid(row=0,column=1,padx=(0,14)); self.label(opts,'Permissions').grid(row=0,column=2,padx=(0,6)); ctk.CTkOptionMenu(opts,variable=self.mode,values=['Demander','Édition','Lecture seule'],width=128,fg_color=COL['panel'],button_color=COL['line']).grid(row=0,column=3,padx=(0,14)); self.label(opts,'Budget / requête ($)').grid(row=0,column=4,padx=(0,6)); ctk.CTkEntry(opts,textvariable=self.budget,width=55,height=30).grid(row=0,column=5); self.cost_label=self.label(opts,'Total Relay : $0,00',text_color=COL['accent']); self.cost_label.grid(row=0,column=6,sticky='e')
        view=ctk.CTkFrame(main,fg_color=COL['side'],corner_radius=12); view.grid(row=3,column=0,padx=22,pady=0,sticky='nsew'); view.grid_rowconfigure(1,weight=1); view.grid_columnconfigure(0,weight=1)
        self.more=self.button(view,'Afficher les messages précédents',self.show_more,height=25); self.more.grid(row=0,column=0,padx=12,pady=(6,0),sticky='ew'); self.more.grid_remove()
        self.chat=tk.Text(view,bg=COL['side'],fg=COL['ink'],font=('Segoe UI',12),wrap='word',borderwidth=0,highlightthickness=0,padx=20,pady=16,state='disabled',insertbackground='white'); self.chat.grid(row=1,column=0,padx=(4,0),pady=4,sticky='nsew'); scroll=ctk.CTkScrollbar(view,command=self.chat.yview); scroll.grid(row=1,column=1,pady=8,sticky='ns'); self.chat.configure(yscrollcommand=scroll.set); self.chat.tag_config('user',foreground=COL['blue'],font=('Segoe UI',11,'bold'),spacing1=18,spacing3=5); self.chat.tag_config('assistant',foreground=COL['accent'],font=('Segoe UI',11,'bold'),spacing1=15,spacing3=5); self.chat.tag_config('tool',foreground=COL['muted'],font=('Consolas',10),spacing1=5,spacing3=5); self.chat.tag_config('error',foreground=COL['danger']); self.chat.tag_config('body',foreground=COL['ink'],spacing3=3); self.chat.tag_config('heading',foreground=COL['ink'],font=('Segoe UI',13,'bold')); self.chat.tag_config('code',foreground='#c7dcf3',background='#121b26',font=('Consolas',11)); self.chat.tag_config('bold',font=('Segoe UI',12,'bold'))
        compose=ctk.CTkFrame(main,fg_color=COL['side'],corner_radius=12); compose.grid(row=4,column=0,padx=22,pady=12,sticky='ew'); compose.grid_columnconfigure(0,weight=1)
        self.prompt=ctk.CTkTextbox(compose,height=95,fg_color=COL['panel'],font=('Segoe UI',13),border_width=0); self.prompt.grid(row=0,column=0,columnspan=3,padx=9,pady=9,sticky='ew'); self.prompt.bind('<Control-Return>',lambda e:(self.send(),'break')[1]); self.status=self.label(compose,'Prêt • Ctrl+Entrée pour envoyer',anchor='w'); self.status.grid(row=1,column=0,padx=12,pady=(0,8),sticky='w'); self.stop=self.button(compose,'Arrêter',self.stop_run,width=85,state='disabled'); self.stop.grid(row=1,column=1,padx=5,pady=(0,8)); self.sendbtn=self.button(compose,'Envoyer  ↑',self.send,width=105,fg_color='#286e5f'); self.sendbtn.grid(row=1,column=2,padx=(0,10),pady=(0,8))
        self.intro()
    def intro(self): self.add('assistant','Bienvenue dans Relay. Sélectionne une conversation locale ou commence un nouveau travail. Aucun appel API n’est effectué avant ton premier envoi.')
    def refresh(self):
        if self.running: return
        self.session_count.configure(text='Indexation…'); threading.Thread(target=lambda:self.q.put(('sessions',scan_sessions())),daemon=True).start()
    def render_sessions(self):
        if not hasattr(self,'slist'): return
        term=self.search.get().strip().casefold(); norm=lambda x:re.sub(r'[^a-z0-9]','',x.casefold()); self.visible=[s for s in self.sessions if not term or term in (s['title']+' '+s['cwd']+' '+s['id']).casefold() or (norm(term) and norm(term) in norm(s['title']+' '+s['cwd']+' '+s['id']))]; self.slist.delete(0,'end')
        for s in self.visible:
            date=datetime.datetime.fromtimestamp(s['mtime']).strftime('%d/%m'); proj=Path(s['cwd']).name if s['cwd'] else '?'; title=s['title'][:45]; self.slist.insert('end',f'{date}  {title}  ·  {proj}')
        self.session_count.configure(text=f'{len(self.visible)} conversations');
        if self.session_id:
            for i,s in enumerate(self.visible):
                if s['id']==self.session_id: self.slist.selection_set(i); break
    def choose(self,event=None):
        if self.running or not self.slist.curselection(): return
        s=self.visible[self.slist.curselection()[0]]; self.selected=s; self.session_id=s['id']; self.project.set(s['cwd'] or str(Path.home())); self.title_label.configure(text=s['title'][:90]); self.render_token+=1; t=self.render_token; self.clear_chat(); self.status.configure(text='Chargement de la conversation…'); threading.Thread(target=lambda:self.load_history(s,t),daemon=True).start()
    def load_history(self,s,t):
        try: self.q.put(('history',t,transcript(s['file'])))
        except Exception as e: self.q.put(('history_error',t,str(e)))
    def new_session(self):
        if self.running: return
        self.selected=None; self.session_id=None; self.render_token+=1; self.history=[]; self.shown=0; self.slist.selection_clear(0,'end'); self.title_label.configure(text='Nouvelle conversation'); self.clear_chat(); self.intro(); self.status.configure(text='Prêt')
    def pick_dir(self):
        p=filedialog.askdirectory(initialdir=self.project.get() if Path(self.project.get()).is_dir() else str(Path.home()));
        if p: self.project.set(p)
    def clear_chat(self): self.chat.configure(state='normal'); self.chat.delete('1.0','end'); self.chat.configure(state='disabled'); self.imgrefs=[]; self.more.grid_remove(); self.current_role=''
    def insert(self,text,tag='body',end=True):
        self.chat.configure(state='normal'); self.chat.insert('end',str(text),tag); self.chat.configure(state='disabled');
        if end: self.chat.see('end')
    def add(self,role,text=''):
        names={'user':'VOUS','assistant':'CLAUDE','tool':'OUTIL','capture':'CAPTURE','error':'ERREUR'}; self.insert('\n'+names.get(role,role.upper())+'\n', role if role in ('user','assistant','error') else 'tool'); self.current_role=role
        if text: self.insert(text+'\n','error' if role=='error' else 'body')
    def add_image(self,data):
        try:
            if len(data)>30_000_000: self.insert('[Capture trop volumineuse]\n','tool'); return
            raw=base64.b64decode(data); im=Image.open(io.BytesIO(raw)); im.load(); im.thumbnail((680,420)); img=ImageTk.PhotoImage(im); self.imgrefs.append(img); self.chat.configure(state='normal'); self.chat.insert('end','\n'); start=self.chat.index('end-1c'); self.chat.image_create('end',image=img); iid='photo'+str(len(self.imgrefs)); self.chat.tag_add(iid,start,'end-1c'); self.chat.tag_bind(iid,'<Button-1>',lambda e,d=raw:self.open_image(d)); self.chat.insert('end','\n'); self.chat.configure(state='disabled'); self.chat.see('end')
        except Exception: self.insert('[Image non disponible]\n','tool')
    def open_image(self,raw):
        win=ctk.CTkToplevel(self); win.title('Capture — Relay'); win.geometry('1050x780'); win.lift()
        im=Image.open(io.BytesIO(raw)); im.thumbnail((1020,730)); img=ImageTk.PhotoImage(im); label=tk.Label(win,image=img,bg=COL['bg']); label.image=img; label.pack(expand=True,fill='both'); self.button(win,'Enregistrer la capture',lambda:self.save_image(raw)).pack(pady=8)
    def save_image(self,raw):
        path=filedialog.asksaveasfilename(defaultextension='.png',filetypes=[('PNG','*.png'),('JPEG','*.jpg')]);
        if path: Image.open(io.BytesIO(raw)).save(path)
    def render_history(self):
        self.clear_chat(); self.shown=max(0,min(self.shown,len(self.history))); self.more.grid() if self.shown>0 else self.more.grid_remove()
        for role,blocks in self.history[self.shown:]:
            self.add(role)
            for k,v in blocks:
                if k=='image': self.add_image(v)
                elif k=='tool': self.insert('↳ '+v+'\n','tool')
                else: self.insert(v+'\n')
        self.chat.see('end')
    def show_more(self): self.shown=max(0,self.shown-30); self.render_history()
    def show_integrations(self):
        msg=self.settings_summary or 'Les configurations Claude Code (utilisateur, projet et locale), plugins actifs, skills et serveurs MCP sont chargés par le CLI. Leur état sera affiché après le premier envoi.'; messagebox.showinfo('Intégrations Claude Code',msg,parent=self)
    def send(self):
        if self.running:return
        prompt=self.prompt.get('1.0','end-1c').strip(); key=self.key.get().strip() or os.environ.get('ANTHROPIC_API_KEY','').strip(); cwd=self.project.get().strip(); exe=exe_path()
        if not prompt:return
        if not key: messagebox.showwarning('Clé API requise','Colle ta clé API Anthropic dans le champ masqué. Elle ne sera pas enregistrée.',parent=self); return
        if not exe: messagebox.showerror('Claude Code introuvable','Installe Claude Code puis relance Relay.',parent=self); return
        if not Path(cwd).is_dir(): messagebox.showwarning('Dossier introuvable','Sélectionne le dossier actuel du projet (le worktree historique a peut-être été supprimé).',parent=self); return
        try:
            budget=float(self.budget.get().replace(',','.')); assert 0<budget<=1000
        except Exception: messagebox.showwarning('Budget','Saisis un montant positif en dollars (par exemple 5).',parent=self); return
        mode={'Demander':'manual','Édition':'acceptEdits','Lecture seule':'plan'}[self.mode.get()]
        if mode=='acceptEdits' and not messagebox.askyesno('Autoriser les modifications','Claude pourra modifier les fichiers selon les permissions du projet. Continuer ?',parent=self): return
        self.prompt.delete('1.0','end'); self.add('user',prompt); self.running=True; self.cancelled=False; self.partial=False; self.run_images=set(); self.sendbtn.configure(state='disabled'); self.stop.configure(state='normal'); self.status.configure(text='Connexion API…'); self.slist.configure(state='disabled'); self.more.configure(state='disabled'); self.render_token+=1
        args=[exe,'-p','--input-format','stream-json','--output-format','stream-json','--verbose','--include-partial-messages','--permission-mode',mode,'--permission-prompts','host','--permission-prompt-tool','stdio','--setting-sources','user,project,local','--max-budget-usd',str(budget),'--model',self.resolve_model()]
        effort=self.resolve_effort()
        if effort: args+=['--effort',effort]
        if self.session_id: args+=['--resume',self.session_id]
        else: args+=['--session-id',str(uuid.uuid4())]
        env=os.environ.copy(); env['ANTHROPIC_API_KEY']=key; env.pop('CLAUDE_CODE_OAUTH_TOKEN',None); env.pop('CLAUDECODE',None); env.pop('ANTHROPIC_AUTH_TOKEN',None)
        # Do not redirect credits to another provider/configured gateway by accident.
        env.pop('ANTHROPIC_BASE_URL',None); env.pop('CLAUDE_CODE_USE_BEDROCK',None); env.pop('CLAUDE_CODE_USE_VERTEX',None); env.pop('CLAUDE_CODE_USE_FOUNDRY',None)
        payload=self.make_payload(prompt)
        threading.Thread(target=self.worker,args=(args,cwd,env,payload),daemon=True).start()
    def write_json(self,obj):
        with self.write_lock:
            if self.proc and self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.write(json.dumps(obj,ensure_ascii=False)+'\n'); self.proc.stdin.flush()
    def worker(self,args,cwd,env,prompt):
        err=[]
        try:
            self.proc=subprocess.Popen(args,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8',errors='replace',bufsize=1,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if self.cancelled: self.proc.terminate()
            threading.Thread(target=lambda:err.extend(x.strip() for x in self.proc.stderr if x.strip()),daemon=True).start()
            self.write_json({'type':'user','message':{'role':'user','content':prompt if isinstance(prompt,list) else [{'type':'text','text':prompt}]},'parent_tool_use_id':None,'session_id':''})
            for line in self.proc.stdout:
                try: o=json.loads(line)
                except ValueError: continue
                if not isinstance(o,dict):continue
                self.q.put(('stream',o))
                if o.get('type')=='result':
                    # A stream has completed its turn; close input, allowing exit.
                    with self.write_lock:
                        if self.proc.stdin and not self.proc.stdin.closed: self.proc.stdin.close()
            code=self.proc.wait(); self.q.put(('finished',code,'\n'.join(err[-15:])))
        except Exception as e: self.q.put(('finished',-1,str(e)))
    def on_stream(self,o):
        t=o.get('type'); sub=o.get('subtype'); sid=o.get('session_id');
        if sid: self.session_id=sid
        if t=='system' and sub=='init':
            self.settings_summary='Modèle : '+str(o.get('model','?'))+'\n\n'+ '\n\n'.join(f'{k}: '+', '.join(str(x.get('name',x)) if isinstance(x,dict) else str(x) for x in o.get(k,[])) for k in ('plugins','skills','mcp_servers','tools') if isinstance(o.get(k),list)); self.status.configure(text='Claude travaille…')
        elif t=='stream_event':
            ev=o.get('event',{}); delta=ev.get('delta',{})
            if ev.get('type')=='content_block_delta' and delta.get('type')=='text_delta':
                if self.current_role!='assistant':
                    self.add('assistant')
                    if hasattr(self,'begin_stream'): self.begin_stream()
                self.partial=True; self.insert(delta.get('text',''))
        elif t=='assistant':
            blocks=list(contents(o.get('message',{}).get('content')))
            for k,v in blocks:
                if k=='text':
                    if not self.partial: self.add('assistant',v)
                    else:
                        if hasattr(self,'finalize_stream'):self.finalize_stream(v)
                        else:self.insert('\n')
                elif k=='tool':self.add('tool',v); self.status.configure(text='Outil : '+v)
                elif k=='image':self.add_image(v)
            self.partial=False
        elif t=='user':
            for k,v in contents(o.get('message',{}).get('content')):
                if k=='image':
                    fingerprint=hash(v)
                    if fingerprint not in self.run_images: self.run_images.add(fingerprint); self.add('capture'); self.add_image(v)
        elif t=='control_request': self.permission_request(o)
        elif t=='result':
            cost=o.get('total_cost_usd');
            if isinstance(cost,(int,float)):self.current_cost+=cost; self.cost_label.configure(text=f'$ {self.current_cost:.3f}  ·  session Relay')
            if hasattr(self,'update_usage'): self.update_usage(o)
            if o.get('is_error'):self.add('error',str(o.get('result') or o.get('errors') or sub))
            elif not self.partial and self.current_role not in ('assistant','tool','capture') and o.get('result'):self.add('assistant',o['result'])
            denied=o.get('permission_denials') or []
            if denied:self.add('tool',f'{len(denied)} demande(s) d’autorisation refusée(s).')
    def permission_request(self,o):
        req=o.get('request',{}); rid=o.get('request_id'); name=req.get('tool_name','Outil'); inp=req.get('input',{});
        if req.get('subtype')!='can_use_tool': response={'type':'control_response','response':{'subtype':'error','request_id':rid,'error':'Demande non gérée par Relay'}}
        else:
            display=json.dumps(inp,ensure_ascii=False,indent=2); self.status.configure(text='Autorisation requise : '+name)
            approve=self.ask_permission(name,display)
            body={'behavior':'allow','updatedInput':inp} if approve else {'behavior':'deny','message':'Action refusée par l’utilisateur.'}; response={'type':'control_response','response':{'subtype':'success','request_id':rid,'response':body}}
        try:self.write_json(response)
        except Exception as e:self.add('error',str(e))
    def ask_permission(self,name,display):
        win=ctk.CTkToplevel(self); win.title('Demande d’autorisation'); win.geometry('750x520'); win.transient(self); win.grab_set(); win.lift(); choice=[False]
        self.label(win,name,font=('Segoe UI',18,'bold'),text_color=COL['ink']).pack(anchor='w',padx=20,pady=(15,5)); self.label(win,'Vérifie les arguments complets avant d’autoriser cette action.').pack(anchor='w',padx=20)
        details=ctk.CTkTextbox(win,fg_color=COL['panel'],font=('Consolas',12)); details.pack(fill='both',expand=True,padx=16,pady=12); details.insert('1.0',display); details.configure(state='disabled')
        buttons=ctk.CTkFrame(win,fg_color='transparent'); buttons.pack(fill='x',padx=16,pady=(0,12)); self.button(buttons,'Refuser',win.destroy).pack(side='right',padx=8)
        def allow(): choice[0]=True; win.destroy()
        self.button(buttons,'Autoriser cette action',allow,fg_color='#286e5f').pack(side='right'); win.protocol('WM_DELETE_WINDOW',win.destroy); self.wait_window(win); return choice[0]
    def stop_run(self):
        self.cancelled=True
        if self.proc and self.proc.poll() is None:
            try:self.proc.terminate()
            except OSError:pass
        self.status.configure(text='Arrêt demandé…')
    def poll(self):
        try:
            for _ in range(120):
                e=self.q.get_nowait(); typ=e[0]
                if typ=='sessions': self.sessions=e[1]; self.render_sessions()
                elif typ=='history' and e[1]==self.render_token: self.history=e[2]; self.shown=max(0,len(self.history)-45); self.render_history(); self.status.configure(text='Conversation chargée • Prête à reprendre')
                elif typ=='history_error' and e[1]==self.render_token:self.add('error',e[2]); self.status.configure(text='Erreur de chargement')
                elif typ=='stream':self.on_stream(e[1])
                elif typ=='model_catalog':self.apply_catalog(e[1])
                elif typ=='model_error':self.model_status.configure(text=e[1]); self.status.configure(text=e[1])
                elif typ=='finished':
                    self.running=False; self.proc=None; self.sendbtn.configure(state='normal'); self.stop.configure(state='disabled'); self.slist.configure(state='normal'); self.more.configure(state='normal'); self.more.grid_remove(); self.status.configure(text='Arrêté' if self.cancelled else 'Terminé' if e[1]==0 else 'Échec — vérifie le message');
                    if e[1]!=0 and not self.cancelled:self.add('error',e[2] or f'Claude Code a quitté avec le code {e[1]}.')
                    self.refresh()
        except queue.Empty: pass
        finally:self.after(55,self.poll)
    def on_close(self):
        if self.running and not messagebox.askyesno('Fermer','Arrêter la requête en cours et quitter ?',parent=self):return
        self.stop_run(); self.destroy()

# Relay 2: project hierarchy, model catalogue and focused chat workspace.
CATALOG = {
 'Claude Opus 5.5':'claude-opus-5-5','Claude Fable 5.2':'claude-fable-5-2','Claude Sonnet 5.5':'claude-sonnet-5-5','Claude Haiku 5.5':'claude-haiku-5-5',
 'Claude Fable 5.1':'claude-fable-5-1','Claude Fable 5':'claude-fable-5','Claude Opus 5':'claude-opus-5','Claude Opus 4.8':'claude-opus-4-8','Claude Opus 4.7':'claude-opus-4-7','Claude Opus 4.6':'claude-opus-4-6','Claude Sonnet 5':'claude-sonnet-5','Claude Sonnet 4.6':'claude-sonnet-4-6',
 'Dernier Opus (alias)':'opus','Dernier Fable (alias)':'fable','Dernier Sonnet (alias)':'sonnet','Dernier Haiku (alias)':'haiku'}
EFFORT={'Auto · défaut':None,'Faible':'low','Moyen':'medium','Élevé':'high','Très élevé':'xhigh','Maximum':'max'}
COL.update(bg='#141719',side='#1b1e20',panel='#222729',line='#343b3e',ink='#efeeea',muted='#a1aaa8',accent='#86d1b4',blue='#aac9dc',danger='#f09b9a')
PREF=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Relay'/'preferences.json'

from functools import lru_cache

@lru_cache(maxsize=2048)
def project_key(cwd):
    p=Path(cwd) if cwd else Path.home()
    try:
        p=p.resolve()
    except OSError:pass
    # Git's common directory identifies ordinary clones, nested directories,
    # and linked worktrees even when their working directories differ.
    for folder in (p,*p.parents):
        marker=folder/'.git'
        try:
            if marker.is_dir():return str(folder)
            if marker.is_file():
                line=marker.read_text(encoding='utf-8').strip()
                if line.lower().startswith('gitdir:'):
                    gitdir=Path(line.split(':',1)[1].strip())
                    if not gitdir.is_absolute():gitdir=folder/gitdir
                    common=gitdir/'commondir'
                    if common.is_file():
                        directory=Path(common.read_text(encoding='utf-8').strip())
                        if not directory.is_absolute():directory=gitdir/directory
                        directory=directory.resolve()
                        if directory.name.lower()=='.git':return str(directory.parent)
                        return str(directory)
                    return str(folder)
        except (OSError,ValueError):continue
    parts=p.parts
    for i,part in enumerate(parts):
        if part.casefold()=='.claude' and i+1<len(parts) and parts[i+1].casefold()=='worktrees': return str(Path(*parts[:i]))
    if 'scratch-workspaces' in str(p).casefold(): return str(p)
    return str(p)

def project_title(p):
    name=Path(p).name or p
    return name.replace('_',' ') if name else 'Sans projet'

def build_hierarchy(sessions):
    by={m['id']:m for m in reversed(sessions)}; parent={}; children={k:[] for k in by}; groups={}
    for key,m in by.items():
        x=m.get('parent'); seen={key}; valid=x in by
        while valid and x in by:
            if x in seen: valid=False;break
            seen.add(x);x=by[x].get('parent')
        par=m.get('parent') if valid else None; parent[key]=par
        if par: children[par].append(key)
        else: groups.setdefault(project_key(m['cwd']),[]).append(key)
    return by,parent,children,groups

class SessionTree(ttk.Treeview):
    def configure(self,cnf=None,**kw):
        if 'state' in kw: kw.pop('state')
        return super().configure(cnf,**kw)
    config=configure

class Relay(RelayLegacy):
    def __init__(self):
        self.catalog=CATALOG.copy(); self.capabilities={}; self.attachments=[]; self.open_nodes=set(); self.initial_tree=True; self.favorites=set(); self.usage_total={'input_tokens':0,'output_tokens':0,'cache_read_input_tokens':0,'cache_creation_input_tokens':0}; self.pref={}; self.stream_start=None
        try:self.pref=json.loads(PREF.read_text(encoding='utf-8')); self.favorites=set(self.pref.get('favorites',[]))
        except Exception:pass
        super().__init__(); self.geometry('1500x900'); self.minsize(1080,680); self.title('Relay Studio · Claude API'); self.model.set(self.pref.get('model','Claude Opus 5.5')); self.effort.set(self.pref.get('effort','Moyen')); self.budget.set(str(self.pref.get('budget','5'))); self.mode.set(self.pref.get('mode','Demander'))
    def button(self,parent,text,command,**kw):
        return ctk.CTkButton(parent,text=text,command=command,height=kw.pop('height',34),corner_radius=kw.pop('corner_radius',7),fg_color=kw.pop('fg_color',COL['panel']),hover_color=COL['line'],text_color=kw.pop('text_color',COL['ink']),font=kw.pop('font',('Segoe UI',12)),**kw)
    def build(self):
        self.grid_columnconfigure(1,weight=1); self.grid_rowconfigure(0,weight=1)
        self.effort=tk.StringVar(value='Moyen'); self.viewmode=tk.StringVar(value='Projets')
        sidebar=ctk.CTkFrame(self,fg_color=COL['side'],corner_radius=0,width=365); sidebar.grid(row=0,column=0,sticky='nsew'); sidebar.grid_propagate(False); sidebar.grid_columnconfigure(0,weight=1); sidebar.grid_rowconfigure(5,weight=1)
        brand=ctk.CTkFrame(sidebar,fg_color='transparent'); brand.grid(row=0,column=0,padx=19,pady=(21,19),sticky='ew'); brand.grid_columnconfigure(1,weight=1)
        logo=ctk.CTkLabel(brand,text='R',font=('Segoe UI',24,'bold'),width=42,height=42,corner_radius=11,fg_color='#285d50',text_color='#d3f5e5'); logo.grid(row=0,column=0,rowspan=2,padx=(0,12)); self.label(brand,'Relay Studio',font=('Segoe UI',21,'bold'),text_color=COL['ink']).grid(row=0,column=1,sticky='w'); self.label(brand,'CLAUDE  /  API WORKSPACE',font=('Segoe UI',10,'bold')).grid(row=1,column=1,sticky='w')
        self.button(sidebar,'+  Nouvelle session',self.new_session,fg_color='#285d50',height=39).grid(row=1,column=0,padx=18,pady=(0,10),sticky='ew')
        ctk.CTkEntry(sidebar,textvariable=self.search,placeholder_text='Rechercher…',height=36,fg_color=COL['bg'],border_color=COL['line'],font=('Segoe UI',12)).grid(row=2,column=0,padx=18,pady=(0,10),sticky='ew')
        tabs=ctk.CTkSegmentedButton(sidebar,values=['Projets','Récents','Favoris'],variable=self.viewmode,command=lambda _:self.render_sessions(),selected_color='#345b51',selected_hover_color='#3f6b60',unselected_color=COL['panel'],unselected_hover_color=COL['line'],fg_color=COL['panel'],font=('Segoe UI',11)); tabs.grid(row=3,column=0,padx=18,pady=(0,10),sticky='ew')
        info=ctk.CTkFrame(sidebar,fg_color='transparent'); info.grid(row=4,column=0,padx=18,sticky='ew'); info.grid_columnconfigure(0,weight=1); self.session_count=self.label(info,'HISTORIQUE LOCAL',font=('Segoe UI',10,'bold')); self.session_count.grid(row=0,column=0,sticky='w'); self.button(info,'↻',self.refresh,width=30,height=26).grid(row=0,column=1)
        tw=ctk.CTkFrame(sidebar,fg_color='transparent'); tw.grid(row=5,column=0,padx=(8,9),pady=(5,4),sticky='nsew'); tw.grid_columnconfigure(0,weight=1); tw.grid_rowconfigure(0,weight=1)
        sty=ttk.Style(self); sty.theme_use('clam'); sty.configure('Relay.Treeview',background=COL['side'],fieldbackground=COL['side'],foreground=COL['ink'],borderwidth=0,font=('Segoe UI',11),rowheight=31,relief='flat'); sty.map('Relay.Treeview',background=[('selected','#324b44')],foreground=[('selected','#e4f9ef')]);
        self.slist=SessionTree(tw,style='Relay.Treeview',show='tree',selectmode='browse'); self.slist.grid(row=0,column=0,sticky='nsew'); self.slist.column('#0',width=330,stretch=True); self.slist.tag_configure('project',foreground=COL['accent'],font=('Segoe UI',11,'bold')); self.slist.tag_configure('parent',foreground=COL['ink'],font=('Segoe UI',11,'bold')); self.slist.tag_configure('child',foreground='#c5ccca'); self.slist.tag_configure('favorite',foreground='#e5c27a'); self.slist.bind('<<TreeviewSelect>>',self.choose); self.slist.bind('<Button-3>',self.context_menu); self.slist.bind('<<TreeviewOpen>>',self.remember_tree); self.slist.bind('<<TreeviewClose>>',self.remember_tree)
        sc=ctk.CTkScrollbar(tw,command=self.slist.yview,width=8); sc.grid(row=0,column=1,sticky='ns'); self.slist.configure(yscrollcommand=sc.set)
        foot=ctk.CTkFrame(sidebar,fg_color=COL['panel'],corner_radius=10); foot.grid(row=6,column=0,padx=14,pady=14,sticky='ew'); foot.grid_columnconfigure(0,weight=1); self.label(foot,'LOCAL  •  API',font=('Segoe UI',10,'bold'),text_color=COL['accent']).grid(row=0,column=0,padx=14,pady=(8,0),sticky='w'); self.label(foot,'Sessions privées sur cet appareil',font=('Segoe UI',10)).grid(row=1,column=0,padx=14,pady=(0,8),sticky='w'); self.button(foot,'⚙',self.settings,width=44,height=36).grid(row=0,column=1,rowspan=2,padx=7)
        main=ctk.CTkFrame(self,fg_color=COL['bg'],corner_radius=0); main.grid(row=0,column=1,sticky='nsew'); main.grid_columnconfigure(0,weight=1); main.grid_rowconfigure(2,weight=1)
        bar=ctk.CTkFrame(main,fg_color=COL['bg']); bar.grid(row=0,column=0,padx=25,pady=(17,7),sticky='ew'); bar.grid_columnconfigure(0,weight=1)
        self.title_label=self.label(bar,'Nouvelle session',font=('Segoe UI',22,'bold'),text_color=COL['ink'],anchor='w'); self.title_label.grid(row=0,column=0,sticky='ew'); self.where_label=self.label(bar,project_title(project_key(self.project.get())),font=('Segoe UI',11),anchor='w'); self.where_label.grid(row=1,column=0,sticky='ew'); self.favorite_btn=self.button(bar,'☆',self.toggle_favorite,width=37); self.favorite_btn.grid(row=0,column=1,rowspan=2,padx=4); self.button(bar,'Outils & intégrations',self.show_integrations,width=150).grid(row=0,column=2,rowspan=2,padx=4); self.button(bar,'Paramètres',self.settings,width=105).grid(row=0,column=3,rowspan=2)
        sep=ctk.CTkFrame(main,fg_color=COL['line'],height=1); sep.grid(row=1,column=0,sticky='ew',padx=20,pady=(0,1))
        center=ctk.CTkFrame(main,fg_color=COL['bg'],corner_radius=0); center.grid(row=2,column=0,sticky='nsew',padx=26); center.grid_columnconfigure(0,weight=1); center.grid_rowconfigure(1,weight=1)
        self.more=self.button(center,'↑  Afficher les messages précédents',self.show_more,height=28); self.more.grid(row=0,column=0,padx=90,pady=(7,0),sticky='ew'); self.more.grid_remove()
        self.chat=tk.Text(center,bg=COL['bg'],fg=COL['ink'],font=('Segoe UI',13),wrap='word',borderwidth=0,highlightthickness=0,padx=55,pady=15,state='disabled',insertbackground='white',spacing1=2,spacing3=5); self.chat.grid(row=1,column=0,sticky='nsew'); cs=ctk.CTkScrollbar(center,command=self.chat.yview,width=8); cs.grid(row=1,column=1,sticky='ns'); self.chat.configure(yscrollcommand=cs.set)
        self.chat.tag_config('user',foreground=COL['blue'],font=('Segoe UI',11,'bold'),spacing1=20,spacing3=8,lmargin1=23,lmargin2=23); self.chat.tag_config('assistant',foreground=COL['accent'],font=('Segoe UI',11,'bold'),spacing1=20,spacing3=7); self.chat.tag_config('tool',foreground=COL['muted'],font=('Consolas',10),spacing1=4,spacing3=5,lmargin1=10,lmargin2=10); self.chat.tag_config('error',foreground=COL['danger']); self.chat.tag_config('body',foreground=COL['ink'],spacing3=5); self.chat.tag_config('heading',foreground=COL['ink'],font=('Segoe UI',16,'bold'),spacing1=8,spacing3=6); self.chat.tag_config('code',foreground='#d5dad6',background='#202527',font=('Consolas',11),lmargin1=14,lmargin2=14); self.chat.tag_config('bold',font=('Segoe UI',13,'bold')); self.chat.tag_config('italic',font=('Segoe UI',13,'italic')); self.chat.tag_config('userbody',background='#202729',lmargin1=23,lmargin2=23,rmargin=15,spacing1=8,spacing3=8); self.chat.tag_config('welcome',font=('Segoe UI',26,'bold'),foreground=COL['ink'],spacing1=40,spacing3=10,justify='center'); self.chat.tag_config('welcome_sub',justify='center',foreground=COL['muted'],font=('Segoe UI',13),spacing3=10)
        lower=ctk.CTkFrame(main,fg_color=COL['bg'],corner_radius=0); lower.grid(row=3,column=0,padx=42,pady=(7,14),sticky='ew'); lower.grid_columnconfigure(0,weight=1)
        self.attach_label=self.label(lower,'',font=('Segoe UI',10),anchor='w'); self.attach_label.grid(row=0,column=0,sticky='ew'); self.attach_label.grid_remove()
        composer=ctk.CTkFrame(lower,fg_color=COL['side'],border_width=1,border_color=COL['line'],corner_radius=15); composer.grid(row=1,column=0,sticky='ew'); composer.grid_columnconfigure(0,weight=1)
        self.prompt=ctk.CTkTextbox(composer,height=116,fg_color=COL['side'],font=('Segoe UI',13),border_width=0,corner_radius=11); self.prompt.grid(row=0,column=0,columnspan=3,padx=10,pady=(10,3),sticky='ew'); self.prompt.bind('<Control-Return>',lambda e:(self.send(),'break')[1]); self.button(composer,'＋',self.add_attachments,width=38,height=35).grid(row=1,column=0,padx=10,pady=(3,10),sticky='w'); self.stop=self.button(composer,'Arrêter',self.stop_run,width=79,state='disabled'); self.stop.grid(row=1,column=1,padx=5,pady=(3,10)); self.sendbtn=self.button(composer,'Envoyer  ↑',self.send,width=108,fg_color='#285d50',height=35); self.sendbtn.grid(row=1,column=2,padx=(0,10),pady=(3,10))
        controls=ctk.CTkFrame(lower,fg_color='transparent'); controls.grid(row=2,column=0,pady=(8,2),sticky='ew'); controls.grid_columnconfigure(6,weight=1)
        self.model_picker=ctk.CTkComboBox(controls,variable=self.model,values=list(self.catalog),width=210,height=32,fg_color=COL['panel'],border_color=COL['line'],button_color=COL['line'],dropdown_fg_color=COL['panel'],command=lambda _:self.update_effort_options()); self.model_picker.grid(row=0,column=0,padx=(0,8)); self.effort_picker=ctk.CTkOptionMenu(controls,variable=self.effort,values=list(EFFORT),width=132,height=32,fg_color=COL['panel'],button_color=COL['line']); self.effort_picker.grid(row=0,column=1,padx=(0,8)); self.button(controls,'↻ Modèles',self.fetch_models,width=91,height=32).grid(row=0,column=2); self.label(controls,'  •  ',font=('Segoe UI',11)).grid(row=0,column=3); self.permission_label=self.button(controls,'Permissions',self.settings,width=100,height=32); self.permission_label.grid(row=0,column=4); self.cost_label=self.label(controls,'$ 0.000  ·  session Relay',text_color=COL['accent'],font=('Segoe UI',11,'bold')); self.cost_label.grid(row=0,column=6,sticky='e'); self.status=self.label(lower,'Prêt · Ctrl+Entrée pour envoyer',anchor='w',font=('Segoe UI',10)); self.status.grid(row=3,column=0,sticky='ew'); self.model_status=self.label(lower,'Catalogue local · actualisable avec ta clé API',font=('Segoe UI',10),anchor='w'); self.model_status.grid(row=4,column=0,sticky='ew'); self.intro()
    def intro(self):
        self.insert('\n\nBienvenue dans Relay Studio\n','welcome'); self.insert('Reprends une conversation ou ouvre un nouveau chantier.\n','welcome_sub'); self.insert('Ton historique, tes outils et tes projets restent accessibles sur cet appareil.\n','welcome_sub')
    def remember_tree(self,event=None):
        try:
            for i in self.slist.get_children(''):
                self._collect_open(i)
        except Exception:pass
    def _collect_open(self,i):
        if self.slist.item(i,'open'):self.open_nodes.add(i)
        else:self.open_nodes.discard(i)
        for c in self.slist.get_children(i):self._collect_open(c)
    def render_sessions(self):
        if not hasattr(self,'slist'): return
        self.remember_tree(); self.slist.delete(*self.slist.get_children('')); self.by,self.parents,self.session_children,self.groups=build_hierarchy(self.sessions); term=self.search.get().strip().casefold(); norm=lambda x:re.sub('[^a-z0-9]','',x.casefold()); matches={k for k,m in self.by.items() if not term or term in (m['title']+' '+m['cwd']).casefold() or (norm(term) and norm(term) in norm(m['title']+' '+m['cwd']))}; visible=set(matches)
        for k in list(matches):
            cur=self.parents.get(k)
            while cur and cur not in visible: visible.add(cur); cur=self.parents.get(cur)
        vm=self.viewmode.get(); added=set()
        def timestamp(k):return self.by[k]['mtime']
        def count(k):return int(k in visible)+sum(count(x) for x in self.session_children[k])
        def newest(k):return max([timestamp(k)]+[newest(x) for x in self.session_children[k]])
        def add(k,p=''):
            if k not in visible or k in added:return
            m=self.by[k]; n=sum(count(x) for x in self.session_children[k]); tag='parent' if n else 'child'; name=('★  ' if k in self.favorites else '')+m['title']+(f'  ·  {n}' if n else '')
            self.slist.insert(p,'end',iid=k,text=name,tags=('favorite' if k in self.favorites else tag,),open=k in self.open_nodes or bool(term)); added.add(k)
            if vm=='Projets':
                for c in sorted(self.session_children[k],key=newest,reverse=True):add(c,k)
        if vm in ('Récents','Favoris'):
            visible=matches if vm=='Récents' else matches & self.favorites
            for k in sorted(visible,key=timestamp,reverse=True):add(k)
        else:
            groups=list(self.groups.items()); groups.sort(key=lambda t:-max(newest(k) for k in t[1]))
            for index,(p,roots) in enumerate(groups):
                total=sum(count(k) for k in roots)
                if total==0:continue
                iid='project:'+p; self.slist.insert('','end',iid=iid,text=f'{project_title(p)}  ·  {total}',tags=('project',),open=iid in self.open_nodes or bool(term) or (self.initial_tree and index==0));
                for k in sorted(roots,key=newest,reverse=True):add(k,iid)
        self.initial_tree=False; self.session_count.configure(text=f'{len(matches)} conversations · {len(self.groups)} projets');
        if self.session_id and self.slist.exists(self.session_id): self.slist.selection_set(self.session_id); self.slist.see(self.session_id)
    def choose(self,event=None):
        if self.running:return
        sel=self.slist.selection()
        if not sel or sel[0] not in self.by:return
        s=self.by[sel[0]]
        if self.selected and self.selected['id']==s['id'] and self.session_id==s['id']:return
        self.selected=s; self.session_id=s['id']; self.project.set(s['cwd'] or str(Path.home())); self.title_label.configure(text=s['title'][:95]); self.where_label.configure(text=project_title(project_key(s['cwd']))+'  /  '+Path(s['cwd']).name); self.favorite_btn.configure(text='★' if self.session_id in self.favorites else '☆'); self.render_token+=1; t=self.render_token; self.clear_chat(); self.status.configure(text='Chargement de la conversation…'); threading.Thread(target=lambda:self.load_history(s,t),daemon=True).start()
    def new_session(self):
        if self.running:return
        self.selected=None; self.session_id=None; self.render_token+=1; self.history=[]; self.shown=0; self.slist.selection_remove(*self.slist.selection()); self.title_label.configure(text='Nouvelle session'); self.favorite_btn.configure(text='☆'); self.clear_chat(); self.intro(); self.status.configure(text='Prêt')
    def toggle_favorite(self):
        if not self.session_id:return
        if self.session_id in self.favorites:self.favorites.remove(self.session_id)
        else:self.favorites.add(self.session_id)
        self.favorite_btn.configure(text='★' if self.session_id in self.favorites else '☆'); self.save_preferences(); self.render_sessions()
    def context_menu(self,event):
        i=self.slist.identify_row(event.y)
        if i not in getattr(self,'by',{}):return
        self.slist.selection_set(i); m=tk.Menu(self,tearoff=0,bg=COL['panel'],fg=COL['ink']); m.add_command(label='Ajouter / retirer des favoris',command=self.toggle_favorite); m.add_command(label='Copier l’identifiant',command=lambda:(self.clipboard_clear(),self.clipboard_append(i))); m.add_command(label='Ouvrir le dossier du projet',command=lambda:os.startfile(self.by[i]['cwd']) if Path(self.by[i]['cwd']).is_dir() else None); m.tk_popup(event.x_root,event.y_root)
    def save_preferences(self):
        try:
            PREF.parent.mkdir(parents=True,exist_ok=True); PREF.write_text(json.dumps({'favorites':list(self.favorites),'model':self.model.get(),'effort':self.effort.get(),'budget':self.budget.get(),'mode':self.mode.get()},ensure_ascii=False),encoding='utf-8')
        except OSError:pass
    def settings(self):
        win=ctk.CTkToplevel(self); win.title('Configuration · Relay Studio'); win.geometry('690x430'); win.transient(self); win.lift(); win.grid_columnconfigure(1,weight=1)
        self.label(win,'Espace de travail',font=('Segoe UI',21,'bold'),text_color=COL['ink']).grid(row=0,column=0,columnspan=3,padx=22,pady=(18,12),sticky='w')
        for row,label,var,show in [(1,'Dossier',self.project,''),(2,'Clé API',self.key,'•'),(3,'Budget par requête ($)',self.budget,'')]:
            self.label(win,label).grid(row=row,column=0,padx=15,pady=8,sticky='w'); ctk.CTkEntry(win,textvariable=var,show=show,height=34,fg_color=COL['panel'],border_color=COL['line']).grid(row=row,column=1,padx=4,pady=8,sticky='ew')
        self.button(win,'Parcourir',self.pick_dir,width=84).grid(row=1,column=2,padx=12); self.button(win,'Effacer',lambda:self.key.set(''),width=84).grid(row=2,column=2,padx=12); self.label(win,'Permissions').grid(row=4,column=0,padx=15,pady=8,sticky='w'); ctk.CTkOptionMenu(win,variable=self.mode,values=['Demander','Édition','Lecture seule'],fg_color=COL['panel'],button_color=COL['line']).grid(row=4,column=1,padx=4,pady=8,sticky='w'); self.label(win,'La clé API reste en mémoire. Le budget est une estimation, pas un plafond garanti.',wraplength=620).grid(row=5,column=0,columnspan=3,padx=15,pady=8,sticky='w'); self.button(win,'Console Anthropic',lambda:__import__('webbrowser').open('https://platform.claude.com/settings/billing'),width=150).grid(row=6,column=0,padx=15,pady=10); self.button(win,'Actualiser les modèles API',self.fetch_models,width=180).grid(row=6,column=1,sticky='w',pady=10)
        def done():self.save_preferences(); self.where_label.configure(text=project_title(project_key(self.project.get()))+' / '+Path(self.project.get()).name); win.destroy()
        self.button(win,'Enregistrer',done,fg_color='#285d50',width=100).grid(row=6,column=2,padx=12,pady=10); win.protocol('WM_DELETE_WINDOW',done)
    def resolve_model(self):return self.catalog.get(self.model.get(),self.model.get().strip() or 'opus')
    def resolve_effort(self):return EFFORT.get(self.effort.get())
    def update_effort_options(self):
        cap=self.capabilities.get(self.resolve_model(),{}); ec=cap.get('effort') if isinstance(cap,dict) else None; allowed=list(EFFORT)
        if isinstance(ec,dict):
            allowed=[k for k,v in EFFORT.items() if v is None or (isinstance(ec.get(v),dict) and ec[v].get('supported'))]
        self.effort_picker.configure(values=allowed)
        if self.effort.get() not in allowed:self.effort.set('Auto · défaut')
    def fetch_models(self):
        key=self.key.get().strip() or os.environ.get('ANTHROPIC_API_KEY','').strip()
        if not key: messagebox.showwarning('Clé API','Ajoute ta clé dans Paramètres pour récupérer les modèles disponibles.',parent=self); self.settings();return
        self.model_status.configure(text='Récupération du catalogue Anthropic…')
        def worker():
            try:
                rows=[]; after=None
                while True:
                    query={'limit':100};
                    if after:query['after_id']=after
                    req=urllib.request.Request('https://api.anthropic.com/v1/models?'+urllib.parse.urlencode(query),headers={'x-api-key':key,'anthropic-version':'2023-06-01'})
                    with urllib.request.urlopen(req,timeout=20) as res: data=json.load(res)
                    rows+=data.get('data',[]); after=data.get('last_id')
                    if not data.get('has_more') or not after:break
                self.q.put(('model_catalog',rows))
            except urllib.error.HTTPError as e:self.q.put(('model_error',f'Catalogue indisponible (HTTP {e.code}) — catalogue local maintenu.'))
            except Exception:self.q.put(('model_error','Catalogue inaccessible — catalogue local maintenu.'))
        threading.Thread(target=worker,daemon=True).start()
    def apply_catalog(self,rows):
        if not rows:return
        old_model=self.resolve_model(); self.catalog={}; self.capabilities={}
        for m in rows:
            mid=m.get('id'); name=m.get('display_name') or mid
            if not mid:continue
            if name in self.catalog:name+=' · '+mid
            self.catalog[name]=mid; self.capabilities[mid]=m.get('capabilities') or {}
        self.model_picker.configure(values=list(self.catalog))
        label=next((k for k,v in self.catalog.items() if v==old_model),None)
        if not label and self.model.get() not in self.catalog:label=next(iter(self.catalog))
        if label:self.model.set(label)
        self.update_effort_options(); self.model_status.configure(text=f'{len(self.catalog)} modèles accessibles · catalogue API actualisé')
    def add_attachments(self):
        names=filedialog.askopenfilenames(title='Ajouter des fichiers ou captures',parent=self)
        if not names:return
        self.attachments.extend(x for x in names if x not in self.attachments); self.attach_label.configure(text='Pièces jointes : '+', '.join(Path(x).name for x in self.attachments)+'  (clic pour retirer)'); self.attach_label.grid(); self.attach_label.bind('<Button-1>',lambda e:self.clear_attachments())
    def clear_attachments(self):self.attachments=[]; self.attach_label.grid_remove()
    def make_payload(self,prompt):
        out=[{'type':'text','text':prompt}]; paths=[]
        for fn in self.attachments:
            pp=Path(fn); mt=mimetypes.guess_type(fn)[0]
            if mt in ('image/png','image/jpeg','image/webp','image/gif'):
                try:
                    im=Image.open(pp); im.thumbnail((1800,1800)); b=io.BytesIO(); im.convert('RGB').save(b,'JPEG',quality=90); enc=base64.b64encode(b.getvalue()).decode(); out.append({'type':'image','source':{'type':'base64','media_type':'image/jpeg','data':enc}}); self.add_image(enc);continue
                except Exception:pass
            paths.append(fn)
        if paths:out.append({'type':'text','text':'Fichiers locaux joints (à lire avec les outils si nécessaires) :\n'+'\n'.join(paths)})
        self.clear_attachments();return out
    def send(self):
        if not self.running and not (self.key.get().strip() or os.environ.get('ANTHROPIC_API_KEY','').strip()):self.settings();return
        self.save_preferences(); super().send()
    def update_usage(self,result):
        u=result.get('usage') or {}
        for k in self.usage_total:
            v=u.get(k,0)
            if isinstance(v,(int,float)):self.usage_total[k]+=v
        x=self.usage_total; fetched=x['input_tokens']+x['cache_read_input_tokens']+x['cache_creation_input_tokens']; self.model_status.configure(text=f"Entrée {fetched:,} tokens  ·  Cache {x['cache_read_input_tokens']:,}  ·  Sortie {x['output_tokens']:,}".replace(',',' '))
    def add(self,role,text=''):
        names={'user':'VOUS','assistant':'CLAUDE','tool':'ACTIVITÉ','capture':'CAPTURE','error':'ERREUR'}; self.insert('\n'+names.get(role,role.upper())+'\n',role if role in ('user','assistant','error') else 'tool'); self.current_role=role
        if text:
            if role=='assistant':self.markdown(text)
            else:self.insert(text+'\n','userbody' if role=='user' else 'error' if role=='error' else 'tool' if role=='tool' else 'body')
    def markdown(self,text):
        in_code=False
        for line in text.split('\n'):
            if line.lstrip().startswith('```'):
                in_code=not in_code;continue
            if in_code:self.insert(line+'\n','code',False);continue
            if line.startswith('#') and re.match(r'^#{1,6}\s',line): self.insert(re.sub(r'^#{1,6}\s+','',line)+'\n','heading',False);continue
            line=re.sub(r'^\s*[-*]\s+','   •  ',line)
            for part in re.split(r'(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)',line):
                if part.startswith('**') and part.endswith('**'):self.insert(part[2:-2],'bold',False)
                elif part.startswith('`') and part.endswith('`'):self.insert(part[1:-1],'code',False)
                elif part.startswith('*') and part.endswith('*'):self.insert(part[1:-1],'italic',False)
                else:self.insert(part,'body',False)
            self.insert('\n','body',False)
        self.chat.see('end')
    def begin_stream(self):self.stream_start=self.chat.index('end-1c')
    def finalize_stream(self,text):
        if self.stream_start:
            self.chat.configure(state='normal'); self.chat.delete(self.stream_start,'end-1c'); self.chat.configure(state='disabled'); self.stream_start=None; self.markdown(text)
        else:self.insert('\n')
    def render_history(self):
        self.clear_chat(); self.shown=max(0,min(self.shown,len(self.history))); self.more.grid() if self.shown>0 else self.more.grid_remove()
        for role,blocks in self.history[self.shown:]:
            self.add(role)
            for k,v in blocks:
                if k=='image':self.add_image(v)
                elif k=='tool':self.insert('↳ '+v+'\n','tool')
                elif role=='assistant':self.markdown(v)
                else:self.insert(v+'\n','userbody' if role=='user' else 'body')
        self.chat.see('end')
    def on_close(self):self.save_preferences(); super().on_close()

if __name__=='__main__':
    if '--self-test' in sys.argv:
        app=Relay(); app.withdraw(); app.update(); app.destroy(); print('UI OK; Claude CLI:',bool(exe_path())); sys.exit(0)
    Relay().mainloop()

