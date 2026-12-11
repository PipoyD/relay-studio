from pathlib import Path
from relay_update import BUILD_LABEL
r=Path(__file__).parent
p=r/'studio-base.html'
s=p.read_text(encoding='utf-8-sig');css=(r/'studio-premium.css').read_text(encoding='utf-8-sig');js=(r/'studio-premium.js').read_text(encoding='utf-8-sig')
s=s.replace('{{BUILD_LABEL}}',BUILD_LABEL)
s=s.replace('</style>',css+'\n.main{position:relative}.jump{bottom:135px;z-index:5}.mobile-menu{display:none}.codewrap.wrapped pre{white-space:pre-wrap;overflow-wrap:anywhere}.box.dragging{outline:2px solid var(--a)}.favorited{color:#cdd5a2}.jump.hide{display:none!important}@media(max-width:690px){.mobile-menu{display:inline-flex}.app.drawer .side{display:flex;position:fixed;inset:0 auto 0 0;width:265px;z-index:30;box-shadow:0 0 30px #000b}}\n</style>')
s=s.replace('<header class="top">','<header class="top"><button class="icon mobile-menu" id="menu" title="Sessions"></button>')
s=s.replace('</article></div><div class="composer">','</article></div><button class="jump hide" id="jump" title="Dernier message"></button><div class="composer">')
a=s.index('<select id="model"');b=s.index('<button class="icon" id="perm"',a)
s=s[:a]+'<select hidden id="model"></select><select hidden id="effort"></select><button class="pick" id="modelPick" aria-expanded="false"></button><button class="pick" id="effortPick" aria-expanded="false"></button>'+s[b:]
s=s.replace('let old=selected;let result=', 'let old=selected,fork=pendingFork;let result=')
s=s.replace('{sid:old,key,workspace,cwd,model,effort:', '{sid:old,fork,key,workspace,cwd,model,effort:')
s=s.replace('let h=threads.get(old)||[];h.push(msg);','let h=fork?(threads.get(old)||[]).slice():(threads.get(old)||[]);h.push(msg);')
s=s.replace('if(!old){let title=', 'if(!old||fork){let title=')
s=s.replace('sessionList.push({id:sid,title,cwd,project:cwd,projectName:', 'sessionList.push({id:sid,title,cwd,parent:fork?old:null,project:treeBy.get(old)?.project||cwd,projectName:')
s=s.replace('selected=sid;$(\'title\')','pendingFork=false;selected=sid;$(\'title\')')
s=s[:s.index("$('tree').onclick=")]+js+'\n</script></body></html>'
(r/'studio.html').write_text(s,encoding='utf-8');(r/'studio-check.js').write_text(s.split('<script>',1)[1].split('</script>',1)[0],encoding='utf-8')
