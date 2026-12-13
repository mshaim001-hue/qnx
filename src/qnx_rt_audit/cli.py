import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from .rules import DOC, RULES, scan
from .patches import patch_all

STYLE = """body{margin:0;background:#0b0f17;color:#e5e7eb;font:16px system-ui;line-height:1.6}main{max-width:960px;margin:auto;padding:2rem}article,pre,aside{padding:1rem;background:#111827;border:1px solid #334155;border-radius:12px;margin:1rem 0}nav a,a{color:#93c5fd}small{color:#94a3b8}pre{overflow:auto}h1,h2{line-height:1.2}code{overflow-wrap:anywhere}.error{color:#fca5a5}.warning{color:#fcd34d}.info{color:#93c5fd}"""
escape = lambda value: html.escape(str(value))
def json_text(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)+'\n'

def page(title, body):
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width"><title>'+escape(title)+
            '</title><style>'+STYLE+'</style><main>'+body+'</main></html>\n')

def render(report, fmt):
    finds=report['findings']
    if fmt == 'json':
        return json_text(report)
    if fmt == 'text':
        return ''.join(f"{f['severity']:7} {f['rule']} {f['file']}:{f['line']} {f['message']}\n"
                       for f in finds)+f"{len(finds)} findings in {report['files_scanned']} files\n"
    if fmt == 'html':
        cards = ''.join('<article><strong class="'+escape(f['severity'])+'">'+escape(f['rule'])+
            '</strong> '+escape(f['message'])+'<br><small>'+escape(f['file'])+':'+
            escape(f['line'])+'</small><pre>'+escape(f['snippet'])+'</pre><p>'+
            escape(f['why_on_qnx'])+'</p><p>'+escape(f['suggested_fix'])+'</p></article>' for f in finds)
        return page('QNX audit','<h1>QNX RT Auditor</h1>'+cards+('<p>No findings.</p>' if not cards else ''))
    from urllib.parse import quote
    return json_text({'version':'2.1.0','$schema':'https://json.schemastore.org/sarif-2.1.0.json',
        'runs':[{'tool':{'driver':{'name':'QNX RT Auditor','rules':[
            {'id':'QNX-RT-'+n,'shortDescription':{'text':r[1]},'helpUri':DOC+r[4]}
            for n,r in RULES.items()]}},'results':[
            {'ruleId':f['rule'],'level':'note' if f['severity']=='info' else f['severity'],
             'message':{'text':f['message']},'locations':[{'physicalLocation':{
             'artifactLocation':{'uri':quote(f['file'],safe='/')},'region':{'startLine':f['line']}}}]}
            for f in finds]}]})

def explain(report, requested, model, provider):
    model = model or os.environ.get('QNX_RT_AUDIT_MODEL') or ('claude-sonnet-4-6' if provider=='anthropic' else 'gpt-6.3-astra')
    rows=[{'id':f['id'],'root_cause':f['why_on_qnx'],'suggestion':f['suggested_fix']} for f in report['findings']]
    result={'mode':'offline','explanations':rows}
    if requested != 'llm':
        return result
    var='ANTHROPIC_API_KEY' if provider=='anthropic' else 'OPENAI_API_KEY'
    key=os.environ.get(var)
    result.update(requested_model=model, fallback=f'{var} is not set; offline explanations used')
    if not key or not rows:
        return result
    # Only rule-level descriptions go to the provider: no source, paths, credentials or snippets.
    safe_rules=sorted({f['rule'] for f in report['findings']} & {'QNX-RT-'+n for n in RULES})
    query='Explain root causes and conservative verifications for these QNX 8 timing rules. Do not generate executable changes. '+json.dumps(
        {r:RULES[r[-3:]][1:4] for r in safe_rules})
    if provider == 'anthropic':
        url='https://api.anthropic.com/v1/messages'
        payload={'model':model,'max_tokens':700,'messages':[{'role':'user','content':query}]}
        headers={'x-api-key':key,'anthropic-version':'2023-06-01'}
    else:
        from urllib.parse import urlsplit
        base=(os.environ.get('QNX_RT_AUDIT_BASE_URL') if provider=='openai-compatible' else None) or 'https://api.openai.com/v1'
        u=urlsplit(base)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
            result['fallback']='Compatible provider must use an HTTPS base URL without credentials or query'
            return result
        url=base.rstrip('/')+'/chat/completions'
        payload={'model':model,'max_completion_tokens':700,'messages':[{'role':'user','content':query}]}
        headers={'Authorization':'Bearer '+key}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    try:
        request=urllib.request.Request(url,data=json.dumps(payload).encode(),
                headers={'Content-Type':'application/json',**headers})
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=25) as response:
            data=json.loads(response.read(65537))
        note=(data['content'][0]['text'] if provider=='anthropic' else data['choices'][0]['message']['content'])
        if not isinstance(note,str) or not note.strip() or key in note:
            raise ValueError('invalid explanation')
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        result['fallback']='Provider unavailable or returned unusable content; offline explanations used'
    else:
        result.pop('fallback')
        result.update(mode='llm',model=model,model_note=note[:5000])
    return result

def main(argv=None):
    ap=argparse.ArgumentParser(prog='qnx-rt-audit')
    commands=ap.add_subparsers(dest='command',required=True)
    s=commands.add_parser('scan'); s.add_argument('path',type=Path)
    s.add_argument('--format',choices=['text','json','sarif','html'],default='text')
    s.add_argument('--out',type=Path); s.add_argument('--config',type=Path)
    e=commands.add_parser('explain'); e.add_argument('report',type=Path)
    e.add_argument('--mode',choices=['offline','llm'],default='offline')
    e.add_argument('--provider',choices=['openai','openai-compatible','anthropic'],default='openai')
    e.add_argument('--model')
    p=commands.add_parser('patch'); p.add_argument('report',type=Path)
    p.add_argument('--source',type=Path,default=Path('.')); p.add_argument('--finding')
    p.add_argument('--out',type=Path,default=Path('artifacts/patches'))
    d=commands.add_parser('diff'); d.add_argument('before',type=Path); d.add_argument('after',type=Path)
    commands.add_parser('rules')
    a=ap.parse_args(argv)
    try:
        if a.command=='scan':
            disabled=json.loads(a.config.read_text()).get('disabled_rules',[]) if a.config else []
            if not isinstance(disabled,list) or not all(isinstance(v,str) and v in {'QNX-RT-'+n for n in RULES} for v in disabled):
                raise ValueError('disabled_rules must be a list of known IDs')
            report=scan(a.path,disabled)
            rendered=render(report,a.format)
            if a.out:
                a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(rendered)
            else:
                print(rendered,end='')
            return int(any(f['severity']=='error' for f in report['findings']))
        if a.command=='rules':
            print(json_text({'QNX-RT-'+k:v for k,v in RULES.items()}),end='')
        elif a.command=='explain':
            print(json_text(explain(json.loads(a.report.read_text()),a.mode,a.model,a.provider)),end='')
        elif a.command=='patch':
            report=json.loads(a.report.read_text())
            if a.finding:
                report['findings']=[f for f in report['findings'] if f['id']==a.finding or f['rule']==a.finding]
            outputs=patch_all(a.source,report)
            if not outputs:
                raise ValueError('no matching safe offline edit; review and edit manually')
            a.out.mkdir(parents=True,exist_ok=True)
            for n,(name,(_,patch)) in enumerate(outputs.items(),1):
                (a.out/f'{n:02d}.patch').write_text(patch)
                print(f'{n:02d}.patch: {name} (rescanned)')
        else:
            before=json.loads(a.before.read_text())['findings']; after=json.loads(a.after.read_text())['findings']
            from collections import Counter
            a0=Counter(f['rule'] for f in before); a1=Counter(f['rule'] for f in after)
            print(json_text({'removed':dict(a0-a1),'added':dict(a1-a0)}),end='')
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        print(f'error: {error}',file=sys.stderr); return 2
    return 0
