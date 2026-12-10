import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jarvis.core import Brain, DEFAULTS, Knowledge, read_file, save_answer, extract_code
from jarvis.windows import action_for, capture_privacy

class Tests(unittest.TestCase):
    def test_local_chat(self):
        calls=[]
        def fake(url,body):
            calls.append((url,body)); return {'message':{'content':'Hello'}}
        b=Brain(dict(DEFAULTS),fake)
        self.assertEqual(b.ask('Hi'),'Hello')
        b.ask('What did I say?',context='Reference')
        self.assertEqual(calls[1][1]['messages'][1]['content'],'Hi')
        self.assertIn('Reference',calls[1][1]['messages'][-1]['content'])
    def test_local_vision(self):
        def fake(url,body):
            self.assertEqual(body['model'],DEFAULTS['vision_model'])
            self.assertEqual(body['messages'][-1]['images'],['YWJj'])
            return {'message':{'content':'Image'}}
        self.assertEqual(Brain(dict(DEFAULTS),fake).ask('describe',image=b'abc'),'Image')
    def test_cloud_chat(self):
        def fake(url,body,key):
            self.assertTrue(url.endswith('/chat/completions')); self.assertEqual(key,'test'); self.assertEqual(body['messages'][-1]['content'][1]['image_url']['url'],'data:image/png;base64,YWJj')
            return {'choices':[{'message':{'content':'answer'}}]}
        with patch.dict(os.environ,{'OPENAI_API_KEY':'test'}):
            self.assertEqual(Brain({**DEFAULTS,'provider':'openai'},fake).ask('describe',image=b'abc'),'answer')
    def test_web(self):
        def fake(url,body,key):
            self.assertTrue(url.endswith('/responses')); self.assertEqual(body['tools'],[{'type':'web_search'}]); return {'output':[{'content':[{'type':'output_text','text':'answer','annotations':[{'type':'url_citation','title':'Source','url':'https://example.com'}]}]}]}
        with patch.dict(os.environ,{'OPENAI_API_KEY':'test'}):
            self.assertIn('https://example.com',Brain({**DEFAULTS,'provider':'openai'},fake).ask('news',web=True))
    def test_local_web_rejected(self):
        with self.assertRaises(ValueError): Brain(dict(DEFAULTS)).ask('news',web=True)
    def test_knowledge(self):
        with tempfile.TemporaryDirectory() as d:
            k=Knowledge(Path(d)/'index.db'); k.add('course.txt','Database normalization reduces redundancy.'); self.assertIn('normalization',k.search('What is database normalization?')); k.add('course.txt','Java objects.'); self.assertEqual(k.search('normalization'),''); k.clear(); self.assertEqual(k.search('Java'),'')
    def test_text_io(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.py'; save_answer(p,'```python\nprint(42)\n```'); self.assertEqual(read_file(p),'print(42)'); self.assertEqual(extract_code('plain'),'plain')
    def test_docx_io(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'draft.docx'; save_answer(p,'First line\nSecond line'); self.assertIn('Second line',read_file(p))
    def test_action_allowlist(self):
        self.assertEqual(action_for('open calculator'),('app','calc.exe')); self.assertIsNone(action_for('run powershell')); self.assertIsNone(action_for('open calculator & del file')); self.assertIn('hello+world',action_for('search browser for hello world')[1])
    def test_capture_nonwindows(self):
        if os.name!='nt': self.assertFalse(capture_privacy(0,True)[0])

if __name__=='__main__': unittest.main()
