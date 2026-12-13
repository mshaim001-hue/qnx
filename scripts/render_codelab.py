"""Small deterministic renderer for the subset used by this Codelab."""
from pathlib import Path
import re
from qnx_rt_audit.cli import escape, page

src=Path('codelab/qnx8-rt-safety-audit.md').read_text().splitlines()
body=[]; nav=[]; code=[]; fenced=False
def links(line):
    return re.sub(r'\[([^\]]+)\]\((https://[^\s)]+)\)',r'<a href="\2">\1</a>',escape(line))
for line in src:
    if line.startswith('```'):
        if fenced:
            body.append('<pre><code>'+escape('\n'.join(code))+'</code></pre>')
            code.clear()
        fenced=not fenced
    elif fenced:
        code.append(line)
    elif line.startswith('## '):
        item='step-'+str(len(nav)+1)
        title=escape(line[3:])
        nav.append(f'<li><a href="#{item}">{title}</a></li>')
        body.append(f'<h2 id="{item}">{title}</h2>')
    elif line.startswith('# '):
        body.append('<h1>'+escape(line[2:])+'</h1><nav aria-label="Steps">{{NAV}}</nav>')
    elif line and body:
        body.append('<p>'+links(line)+'</p>')
out=''.join(body).replace('{{NAV}}','<ol>'+''.join(nav)+'</ol>')
out+="""<script>document.querySelectorAll('pre').forEach(pre=>{const b=document.createElement('button');b.textContent='Copy';b.onclick=async()=>{try{await navigator.clipboard.writeText(pre.innerText);b.textContent='Copied'}catch{b.textContent='Select the code to copy'}};pre.before(b)})</script>"""
Path('codelab/index.html').write_text(page('QNX RT audit Codelab',out))
