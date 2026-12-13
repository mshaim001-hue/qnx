import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qnx_rt_audit.cli import explain, render
from qnx_rt_audit.patches import patch_all, safe_source, validate
from qnx_rt_audit.rules import scan, scan_file
from qnx_rt_audit.verify import metrics, replay, verify

ROOT=Path(__file__).resolve().parents[1]
EXAMPLE=ROOT/'examples/rt-motor-controller'

class Rules(unittest.TestCase):
    def assert_case(self, rule, source, good, line):
        self.assertEqual([f.line for f in scan_file(source,'x.c',()) if f.rule==rule],[line])
        self.assertFalse(any(f.rule==rule for f in scan_file(good,'x.c',())))

    def test_mutex_defaults_not_claimed_broken(self):
        self.assert_case('QNX-RT-001','\npthread_mutexattr_setprotocol(&a,PTHREAD_PRIO_NONE);',
            'pthread_mutex_init(&m,NULL);\npthread_mutexattr_setprotocol(&a,PTHREAD_PRIO_INHERIT);',2)

    def test_allocation(self):
        self.assert_case('QNX-RT-002','/* RT_LOOP */\nvoid f(void) {\n malloc(2);\n}',
            'void f(void) {\n malloc(2);\n}',3)

    def test_blocking(self):
        self.assert_case('QNX-RT-003','/* RT_LOOP */\nvoid f(void) {\n printf("x");\n}',
            'void f(void) {\n printf("x");\n}',3)

    def test_ipc(self):
        self.assert_case('QNX-RT-004','void f(void) {\n MsgSend(x,0,0,0,0);\n}',
            'void f(void) {\n if(TimerTimeout(CLOCK_MONOTONIC,_NTO_TIMEOUT_SEND|_NTO_TIMEOUT_REPLY,0,&t,0)) return;\n MsgSend(x,0,0,0,0);\n}',2)

    def test_timeout_not_reused_across_two_sends(self):
        s='void f(void) {\n TimerTimeout(x,_NTO_TIMEOUT_SEND|_NTO_TIMEOUT_REPLY,0,&t,0);\n MsgSend(x);\n MsgSend(x);\n}'
        self.assertEqual([x.line for x in scan_file(s,'x.c',())],[4])

    def test_deadline_tracking(self):
        self.assert_case('QNX-RT-005','/* RT_LOOP */\nvoid f(void) { work(); }',
            '/* RT_LOOP */\nvoid f(void) { ++missed_deadlines; }',2)

    def test_thread_setup(self):
        self.assert_case('QNX-RT-006','void f(void) {\n pthread_create(t,a,f,0);\n}',
            'void f(void) {\n if (pthread_create(t,a,f,0)) abort();\n}',2)

    def test_comments_and_strings(self):
        self.assertEqual(scan_file('void f(void) { /* MsgSend(x); */ char *s="MsgSend(x)"; }','x.c',()),[])

    def test_inline_suppression(self):
        self.assertFalse(scan_file('void f(void) {\n // qnx-audit:ignore QNX-RT-004\n MsgSend(x);\n}','x.c',()))

    def test_disabled_rule(self):
        self.assertFalse(scan_file('void f(void) { MsgSend(x); }','x.c',('QNX-RT-004',)))

class Integration(unittest.TestCase):
    def test_exact_demo(self):
        report=scan(EXAMPLE/'broken')
        self.assertEqual({x['rule'] for x in report['findings']},{'QNX-RT-001','QNX-RT-002','QNX-RT-004'})
        self.assertEqual(scan(EXAMPLE/'fixed')['findings'],[])
        revised,diff=patch_all(EXAMPLE/'broken',report)['controller.c']
        self.assertEqual(revised,(EXAMPLE/'fixed/controller.c').read_text())
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            (work/'controller.c').write_bytes((EXAMPLE/'broken/controller.c').read_bytes())
            p=subprocess.run(['git','apply','--check','-'],input=diff,text=True,cwd=work)
            self.assertEqual(p.returncode,0)
            subprocess.run(['git','apply','-'],input=diff,text=True,cwd=work,check=True)
            self.assertEqual((work/'controller.c').read_text(),revised)

    def test_deterministic_formats(self):
        before=scan(EXAMPLE/'broken')
        self.assertEqual(render(before,'json'),render(scan(EXAMPLE/'broken'),'json'))
        sarif=json.loads(render(before,'sarif'))
        self.assertEqual(sarif['version'],'2.1.0')
        self.assertEqual(len(sarif['runs'][0]['results']),4)
        self.assertNotIn('cdn.',render(before,'html'))

    def test_missing_recording(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out'; rec=Path(d)/'absent'
            with self.assertRaises(FileNotFoundError): replay(rec,EXAMPLE)
            self.assertEqual(verify(EXAMPLE,rec,out,'auto'),0)
            summary=json.loads((out/'summary.json').read_text())
            self.assertIsNone(summary['statistics'])
            self.assertIn('SOURCE-ONLY',(out/'index.html').read_text())

    def test_bad_artifact_does_not_fall_back_to_claimed_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'manifest.json').write_text('{}')
            with self.assertRaises(ValueError): verify(EXAMPLE,p,p/'out','auto')

    def test_paths(self):
        with self.assertRaises(ValueError): safe_source(EXAMPLE,'../controller.c')

    def test_refuse_invalid_edit(self):
        before='void f(void) { MsgSend(x); }'
        with self.assertRaises(ValueError): validate(before,before,'x.c','QNX-RT-004')

    def test_rule_only_no_key(self):
        with patch.dict(os.environ,{},clear=True):
            r=explain(scan(EXAMPLE/'broken'),'llm',None,'openai')
            self.assertEqual(r['mode'],'offline')
            self.assertEqual(r['requested_model'],'gpt-6.3-astra')
        with patch.dict(os.environ,{'QNX_RT_AUDIT_MODEL':'custom'},clear=True):
            self.assertEqual(explain(scan(EXAMPLE/'broken'),'llm',None,'openai')['requested_model'],'custom')
            self.assertEqual(explain(scan(EXAMPLE/'broken'),'llm','explicit','openai')['requested_model'],'explicit')

    def test_metrics_parser_unit_fixture_not_runtime(self):
        sample=('RTSTAT variant=broken cycles=10 period_us=1000 max_latency_us=20 '
                'p99_latency_us=18 jitter_us=17 missed_deadlines=1 ipc_timeouts=0')
        self.assertEqual(metrics(sample,'broken')['cycles'],10)
        for s in [sample+'\n'+sample,sample.replace('cycles=10','cycles=0'),
                  sample.replace('us=20','us=inf'),sample.replace('us=18','us=21')]:
            with self.assertRaises(ValueError): metrics(s,'broken')

    def test_cli_exit_status(self):
        p=subprocess.run([sys.executable,'-m','qnx_rt_audit','scan',str(EXAMPLE/'broken')],
            text=True,capture_output=True)
        self.assertEqual(p.returncode,1)
        self.assertIn('4 findings',p.stdout)

if __name__=='__main__':
    unittest.main()
