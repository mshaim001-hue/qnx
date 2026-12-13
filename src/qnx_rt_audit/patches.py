import difflib
from pathlib import Path, PurePosixPath
from .rules import scan_file

def safe_source(root, name):
    p = PurePosixPath(name)
    if p.is_absolute() or not p.parts or '..' in p.parts or any(ch in name for ch in '\r\n\t\\'):
        raise ValueError('unsafe report path')
    root = root.resolve()
    candidate = root / p
    if candidate.resolve() != candidate or not candidate.is_file():
        raise ValueError('source is missing or crosses a symlink')
    return candidate

def edit(raw, finding):
    """Allowlisted edits for the demo patterns; never blindly rewrite arbitrary code."""
    import re
    lines = raw.splitlines(keepends=True)
    index = finding['line'] - 1
    if not 0 <= index < len(lines):
        return None
    line = lines[index]
    indent = re.match(r'[ \t]*', line)[0]
    rule = finding['rule']
    if rule.endswith('001') and line.strip() == 'if (pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_NONE) != 0) return 2;':
        lines[index] = line.replace('PTHREAD_PRIO_NONE', 'PTHREAD_PRIO_INHERIT')
    elif rule.endswith('002') and line.strip() == 'unsigned char *scratch = malloc(64);':
        paired = [i for i in range(index+1, min(len(lines),index+12)) if lines[i].strip()=='free(scratch);']
        if len(paired) != 1:
            return None
        if lines[index+1].strip() != 'if (scratch != NULL) { scratch[0]=(unsigned char)i; checksum += scratch[0]; }':
            return None
        lines.pop(paired[0])
        lines[index+1] = indent+'scratch[0]=(unsigned char)i; checksum += scratch[0];\n'
        lines[index] = indent+'unsigned char scratch[64];\n'
    elif rule.endswith('004') and line.strip() == 'int rc = MsgSend(coid, &sample, sizeof sample, &reply, sizeof reply);':
        lines.insert(index, indent+'uint64_t timeout_ns = 20000000;\n'+indent+
                     'if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,\n'+indent+
                     '                 NULL, &timeout_ns, NULL) == -1) return -1;\n')
    else:
        return None
    return ''.join(lines)

def error_counts(findings):
    from collections import Counter
    return Counter(f.rule for f in findings if f.severity == 'error')

def validate(before, after, name, rule):
    prior = scan_file(before,name,())
    result = scan_file(after,name,())
    if sum(f.rule == rule for f in result) >= sum(f.rule == rule for f in prior):
        raise ValueError('target finding did not clear')
    if error_counts(result) - error_counts(prior):
        raise ValueError('edit introduced an error')
    if before == after:
        raise ValueError('empty edit')

def unified(before, after, name):
    return ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                       fromfile='a/'+name, tofile='b/'+name))

def patch_all(root, report):
    output = {}
    for name in sorted({f['file'] for f in report['findings']}):
        source = safe_source(root,name).read_text()
        result = source
        candidates = [f for f in report['findings'] if f['file'] == name]
        for f in sorted(candidates,key=lambda x:x['line'],reverse=True):
            revised = edit(result,f)
            if revised is not None:
                validate(result,revised,name,f['rule'])
                result = revised
        if result != source:
            output[name] = (result,unified(source,result,name))
    return output
