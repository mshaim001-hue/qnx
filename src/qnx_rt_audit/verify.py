"""A source-only demo may never be presented as run evidence."""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from .cli import escape, json_text, page, render
from .rules import scan
from .patches import patch_all

VARIANTS=('broken','fixed')
STATS={'cycles':int,'period_us':int,'max_latency_us':float,'p99_latency_us':float,
       'jitter_us':float,'missed_deadlines':int,'ipc_timeouts':int}

def metrics(raw, variant):
    records=[line for line in raw.splitlines() if line.startswith('RTSTAT ')]
    if len(records)!=1:
        raise ValueError('expected exactly one RTSTAT record')
    pairs=[item.split('=',1) for item in records[0].split()[1:]]
    fields=dict(pairs)
    if len(fields)!=len(pairs) or set(fields)!=set(STATS)|{'variant'} or fields['variant']!=variant:
        raise ValueError('RTSTAT shape or variant mismatch')
    v={k:t(fields[k]) for k,t in STATS.items()}
    if not all(math.isfinite(n) and n>=0 for n in v.values()) or not v['period_us'] or not v['cycles']:
        raise ValueError('invalid metrics')
    if (v['p99_latency_us']>v['max_latency_us'] or v['jitter_us']>v['max_latency_us']
        or v['missed_deadlines']>v['cycles'] or v['ipc_timeouts']>v['cycles']):
        raise ValueError('inconsistent metrics')
    return v

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replay(recorded, example):
    m=json.loads((recorded/'manifest.json').read_text())
    required={f'{v}/{n}' for v in VARIANTS for n in ('stdout.txt','build.log','target.txt')}
    actual=m.get('sha256')
    if (m.get('provenance')!='qnx-qemu' or not isinstance(actual,dict) or set(actual)!=required
        or not m.get('captured_at') or not m.get('qemu_version')):
        raise ValueError('missing recorded QNX provenance')
    for n,digest in actual.items():
        src=recorded/n
        if src.resolve()!=recorded.resolve()/n or not src.is_file() or sha(src)!=digest:
            raise ValueError('recorded artifact missing, linked or changed')
    for v in VARIANTS:
        if not all(token in (recorded/v/'target.txt').read_text().lower() for token in ('qnx','8.0')):
            raise ValueError('target identity is not QNX 8.0')
        if not (recorded/v/'build.log').read_text().strip():
            raise ValueError('empty build log')
    expected={v:sha(example/v/'controller.c') for v in VARIANTS}
    if m.get('source_sha256')!=expected:
        raise ValueError('recordings do not match audited sources')
    a,b=(metrics((recorded/v/'stdout.txt').read_text(),v) for v in VARIANTS)
    if (a['cycles'],a['period_us'])!=(b['cycles'],b['period_us']):
        raise ValueError('workloads are not comparable')
    return dict(zip(VARIANTS,(a,b)))

def verify(example, recorded, out, mode):
    broken=example/'broken'; fixed=example/'fixed'
    before=scan(broken); after=scan(fixed)
    replacements=patch_all(broken,before)
    if not replacements or any(f['severity']=='error' for f in after['findings']):
        raise ValueError('static demo has no validated patch or reference still has errors')
    with tempfile.TemporaryDirectory(prefix='rt-renew-') as temp:
        copy=Path(temp)/'source'
        shutil.copytree(broken,copy)
        for name,(revised,_) in replacements.items():
            (copy/name).write_text(revised)
        checked=scan(copy)
        if checked['findings']!=after['findings'] or any((copy/n).read_bytes()!=(fixed/n).read_bytes() for n in replacements):
            raise ValueError('patched sources differ from reviewed fixed reference')
    if mode=='replay' or (mode=='auto' and (recorded/'manifest.json').exists()):
        results=replay(recorded,example)
        evidence='REPLAY MODE — recorded QNX 8.0 QEMU output, not a live run'
    else:
        results=None
        evidence='SOURCE-ONLY DEMO — no QNX/QEMU execution or timing measurements'
    out.mkdir(parents=True,exist_ok=True)
    for filename,obj in [('before.json',before),('after.json',after)]:
        (out/filename).write_text(json_text(obj))
    (out/'before.sarif').write_text(render(before,'sarif'))
    patch=''.join(diff for _,diff in replacements.values())
    (out/'controller.patch').write_text(patch)
    (out/'summary.json').write_text(json_text({'evidence':evidence,'statistics':results,
        'before_findings':len(before['findings']),'after_findings':len(after['findings'])}))
    names=''.join('<li>'+escape(f['rule']+' '+f['message'])+'</li>' for f in before['findings'])
    values=('<pre>'+escape(json_text(results))+'</pre>') if results else '<p>Timing statistics unavailable.</p>'
    (out/'index.html').write_text(page('QNX RT verification','<h1>Audit → patch → re-verify</h1><aside>'+
        escape(evidence)+'</aside><h2>Static findings: '+str(len(before['findings']))+' → '+
        str(len(after['findings']))+'</h2><ul>'+names+'</ul><h2>Validated source diff</h2><pre>'+
        escape(patch)+'</pre><h2>Runtime evidence</h2>'+values))
    print(evidence)
    print(f"Static findings: {len(before['findings'])} → {len(after['findings'])}; wrote {out/'index.html'}")
    return 0

def main(argv=None):
    p=argparse.ArgumentParser(prog='qnx-rt-verify')
    p.add_argument('action',choices=['run']);p.add_argument('--mode',choices=['auto','qemu','replay'],default='auto')
    p.add_argument('--example',choices=['rt-motor-controller'],default='rt-motor-controller')
    p.add_argument('--recorded',type=Path);p.add_argument('--out',type=Path,default=Path('artifacts/report'))
    a=p.parse_args(argv)
    root=Path.cwd()
    example=root/'examples'/a.example
    recorded=a.recorded or root/'recorded'/a.example
    try:
        if a.mode=='qemu':
            if not (os.environ.get('QNX_HOST') and os.environ.get('QNX_TARGET') and shutil.which('qcc')):
                raise ValueError('load QNX SDP 8.0 first, or use the source-only demo (make demo)')
            subprocess.run(['sh','scripts/record_qemu_run.sh',str(recorded)],check=True)
            # Same provenance checks apply to freshly captured files.
            result=verify(example,recorded,a.out,'replay')
            print('Capture completed in this invocation; report reuses the saved evidence.')
            return result
        return verify(example,recorded,a.out,a.mode)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        print(f'error: {e}',file=sys.stderr)
        return 2
if __name__=='__main__':
    raise SystemExit(main())
