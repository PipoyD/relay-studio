"""Native Windows notification-area icon and debounced window lifecycle."""
import os, threading, time, queue

class WindowLifecycle:
 def __init__(self,delay=3):
  self.delay=delay;self.seen=False;self.missing_since=None;self.background=False;self.closed=False
 def observe(self,window_count,minimized_count,now):
  if window_count:
   self.seen=True;self.missing_since=None;was_closed=self.closed;self.closed=False
   background=minimized_count==window_count
   event='minimized' if background and not self.background else 'restored' if (self.background or was_closed) and not background else None
   self.background=background;return event
  if not self.seen or self.closed:return None
  if self.missing_since is None:self.missing_since=now
  if now-self.missing_since<self.delay:return None
  self.closed=True;self.background=True;return 'closed'

class WindowsTray:
 def __init__(self,icon,language,open_window,quit_app):
  self.icon_path=str(icon);self.language=language;self.open_window=open_window;self.quit_app=quit_app
  self.ready=threading.Event();self.stopped=threading.Event();self.hwnd=None;self.enabled=False;self.messages=queue.Queue();self.icon=None
 def start(self):
  if os.name!='nt':return False
  threading.Thread(target=self._run,name='Relay notification area',daemon=True).start();self.ready.wait(2);return self.enabled
 def notify(self,fr,en):
  if not self.enabled or not self.hwnd:return
  self.messages.put(fr if self.language()=='fr' else en)
  try:
   import win32gui
   win32gui.PostMessage(self.hwnd,1026,0,0)
  except Exception:pass
 def stop(self):
  if self.hwnd:
   try:
    import win32gui,win32con
    win32gui.PostMessage(self.hwnd,win32con.WM_CLOSE,0,0)
   except Exception:pass
   self.stopped.wait(1)
 def _run(self):
  try:
   import win32gui as g, win32con as c, win32api
   self.g=g;self.c=c;hinst=win32api.GetModuleHandle(None);cls=g.WNDCLASS();cls.hInstance=hinst;cls.lpszClassName='RelayStudioTray'+str(os.getpid());cls.lpfnWndProc=self._proc
   atom=g.RegisterClass(cls);self.hwnd=g.CreateWindow(atom,'Relay Studio notification area',0,0,0,0,0,0,0,hinst,None)
   self.icon=g.LoadImage(0,self.icon_path,c.IMAGE_ICON,0,0,c.LR_LOADFROMFILE|c.LR_DEFAULTSIZE)
   self.taskbar_created=g.RegisterWindowMessage('TaskbarCreated');self._add();self.enabled=True;self.ready.set();g.PumpMessages()
  except Exception:self.ready.set()
  finally:
   self.enabled=False
   try:
    if self.hwnd:self.g.Shell_NotifyIcon(self.g.NIM_DELETE,(self.hwnd,1))
    if self.icon:self.g.DestroyIcon(self.icon)
   except Exception:pass
   self.hwnd=None;self.stopped.set()
 def _add(self):
  g=self.g;g.Shell_NotifyIcon(g.NIM_ADD,(self.hwnd,1,g.NIF_ICON|g.NIF_MESSAGE|g.NIF_TIP,1025,self.icon,'Relay Studio'))
 def _proc(self,hwnd,msg,wparam,lparam):
  g,c=self.g,self.c
  if msg==getattr(self,'taskbar_created',-1):
   try:self._add()
   except Exception:pass
   return 0
  if msg==1025:
   if lparam in (c.WM_LBUTTONDBLCLK,1029):threading.Thread(target=self.open_window,daemon=True).start()
   elif lparam==c.WM_RBUTTONUP:
    menu=g.CreatePopupMenu();fr=self.language()=='fr'
    try:
     g.AppendMenu(menu,c.MF_STRING,1,'Ouvrir Relay Studio' if fr else 'Open Relay Studio');g.AppendMenu(menu,c.MF_SEPARATOR,0,'');g.AppendMenu(menu,c.MF_STRING,2,'Quitter Relay' if fr else 'Quit Relay')
     x,y=g.GetCursorPos();g.SetForegroundWindow(hwnd);choice=g.TrackPopupMenu(menu,c.TPM_LEFTALIGN|c.TPM_RIGHTBUTTON|c.TPM_RETURNCMD,x,y,0,hwnd,None);g.PostMessage(hwnd,c.WM_NULL,0,0)
     if choice in (1,2):threading.Thread(target=self.open_window if choice==1 else self.quit_app,daemon=True).start()
    finally:g.DestroyMenu(menu)
   return 0
  if msg==1026:
   while not self.messages.empty():
    try:g.Shell_NotifyIcon(g.NIM_MODIFY,(hwnd,1,g.NIF_INFO,1025,self.icon,'Relay Studio',self.messages.get_nowait()[:250],4000,'Relay Studio',g.NIIF_INFO))
    except Exception:pass
   return 0
  if msg==c.WM_CLOSE:g.DestroyWindow(hwnd);return 0
  if msg==c.WM_DESTROY:
   try:g.Shell_NotifyIcon(g.NIM_DELETE,(hwnd,1))
   except Exception:pass
   g.PostQuitMessage(0);return 0
  return g.DefWindowProc(hwnd,msg,wparam,lparam)
