"""Conservative source heuristics, not a C compiler or a safety certification."""
import re
from dataclasses import asdict, dataclass
from pathlib import Path

DOC = "https://www.qnx.com/developers/docs/8.0/"
RULES = {
    "001": ("error", "Mutex explicitly disables priority inheritance", "A higher-priority thread can wait behind a lower-priority owner.", "Initialize a mutex attribute with PTHREAD_PRIO_INHERIT and check every return value.", "com.qnx.doc.neutrino.lib_ref/topic/p/pthread_mutexattr_setprotocol.html"),
    "002": ("error", "Allocation in a marked real-time path", "Allocator latency and contention are not bounded by the loop period.", "Allocate a bounded working buffer before the periodic loop.", "com.qnx.doc.neutrino.lib_ref/topic/m/malloc.html"),
    "003": ("warning", "Potentially blocking call in a marked real-time path", "File IO or sleeping may delay the next release.", "Move IO out of the periodic path.", "com.qnx.doc.neutrino.lib_ref/topic/c/clock_nanosleep.html"),
    "004": ("error", "Blocking message send without a nearby TimerTimeout", "The send or reply wait can outlast the caller's deadline.", "Set both SEND and REPLY timeouts before MsgSend and handle ETIMEDOUT.", "com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html"),
    "005": ("warning", "Marked periodic path does not visibly count deadlines", "An overrun can go unnoticed even when the output looks correct.", "Compare completion time against the absolute deadline and increment missed_deadlines.", "com.qnx.doc.neutrino.lib_ref/topic/c/clockcycles.html"),
    "006": ("warning", "Thread setup result is not visibly checked", "A failed setup can leave scheduling different from the intended policy.", "Check pthread setup result before starting or trusting the thread.", "com.qnx.doc.neutrino.lib_ref/topic/p/pthread_create.html"),
}
LEX = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\x27(?:\\.|[^\x27\\])*\x27', re.S)
FUNC = re.compile(r'(?m)^[ \t]*(?:[\w*]+[ \t]+)+\**(\w+)\s*\([^;{}]*\)\s*\{')

@dataclass(frozen=True)
class Finding:
    id: str
    rule: str
    severity: str
    file: str
    line: int
    snippet: str
    message: str
    why_on_qnx: str
    suggested_fix: str
    confidence: str
    evidence: str
    reference: str

def sources(root):
    fs = [root] if root.is_file() else sorted(root.rglob('*'))
    return [p for p in fs if p.is_file() and not p.is_symlink()
            and p.suffix.lower() in {'.c', '.cc', '.cpp', '.cxx', '.h', '.hpp'}]

def functions(clean, raw):
    for m in FUNC.finditer(clean):
        if m[1] in {'if', 'while', 'switch', 'for'}:
            continue
        depth, end = 1, m.end()
        for brace in re.finditer(r'[{}]', clean[m.end():]):
            depth += 1 if brace[0] == '{' else -1
            if depth == 0:
                end = m.end() + brace.end()
                break
        if depth:
            continue
        previous = raw[:m.start()].rstrip()
        marked = bool(re.search(r'/\*\s*RT_LOOP\s*\*/$|//\s*RT_LOOP$', previous))
        yield m.start(), m.end(), end, marked

def scan_file(raw, file, disabled):
    clean = LEX.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), raw)
    lines = raw.splitlines()
    found = []
    def add(number, index):
        line = clean.count('\n', 0, index) + 1
        rid = 'QNX-RT-' + number
        suppression = any(
            re.search(r'(?://|/\*)\s*qnx-audit:ignore\s+' + rid + r'\b', row)
            for row in lines[max(0, line-2):line])
        if rid not in disabled and not suppression:
            severity, title, why, fix, doc = RULES[number]
            found.append(Finding(f'{rid}:{file}:{line}', rid, severity, file, line,
                                 lines[line-1].strip(), title, why, fix, 'heuristic', 'static', DOC+doc))
    for m in re.finditer(r'\bpthread_mutexattr_setprotocol\s*\(\s*&?\s*\w+\s*,\s*PTHREAD_PRIO_NONE\s*\)', clean):
        add('001', m.start())
    for start, body, end, rt in functions(clean, raw):
        part = clean[body:end]
        if rt:
            if not re.search(r'\bmissed_deadlines\s*(?:\+\+|\+=)|\+\+\s*missed_deadlines\b', part):
                add('005', start)
            for m in re.finditer(r'\b(?:malloc|calloc|realloc|free|strdup)\s*\(|\b(?:new|delete)\s+\w+', part):
                add('002', body+m.start())
            for m in re.finditer(r'\b(?:printf|fprintf|sleep|usleep|fopen)\s*\(', part):
                add('003', body+m.start())
        prior_send = 0
        for m in re.finditer(r'\bMsgSend(?:v)?\s*\(', part):
            preceding = part[prior_send:m.start()]
            prior_send = m.end()
            windows = re.findall(r'\bTimerTimeout\s*\(([^;]+);', preceding)
            last = windows[-1] if windows else ''
            if '_NTO_TIMEOUT_SEND' not in last or '_NTO_TIMEOUT_REPLY' not in last:
                add('004', body+m.start())
        for m in re.finditer(r'(?m)^[ \t]*(pthread_(?:create|setschedparam|attr_setschedpolicy|attr_setschedparam))\s*\(', part):
            add('006', body+m.start(1))
    return found

def scan(root: Path, disabled=()):
    if not root.exists() or root.is_symlink():
        raise ValueError('source path missing or symbolic link')
    files = sources(root)
    if not files:
        raise ValueError('no C/C++ source files matched')
    relative_to = root.parent if root.is_file() else root
    findings = [finding for p in files for finding in
                scan_file(p.read_text(encoding='utf-8'), p.relative_to(relative_to).as_posix(), disabled)]
    findings.sort(key=lambda f: (f.file, f.line, f.rule))
    return {'schema_version': 1, 'files_scanned': len(files),
            'findings': [asdict(f) for f in findings]}
