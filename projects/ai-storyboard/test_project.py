"""Offline regression tests. Run python -B -S -m unittest discover."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from decimal import Decimal
from contextlib import redirect_stdout
from copy import deepcopy
import csv
import io
import json
import re
import shutil

import director
import generate
import storyboard as st
import viewer

EX = st.BASE/'examples'


class ProjectTest(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'测试 文字'
        self.logs=redirect_stdout(io.StringIO())
        self.logs.__enter__()
        self.addCleanup(self.logs.__exit__,None,None,None)

    def sample(self,name='蓝票夹'):
        shutil.copytree(EX/name,self.root,ignore=shutil.ignore_patterns('exports'))
        return self.root

    def test_both_inputs(self):
        a=EX/'蓝票夹/inputs/剧本.md'
        b=EX/'末班车/inputs/小说.md'
        st.create(self.root,b,a,seconds=Decimal('9.08333'))
        data=st.intake(self.root)
        self.assertEqual(218,data['frames'])
        self.assertEqual((self.root/'inputs/剧本.md').read_bytes(),a.read_bytes())
        self.assertEqual((self.root/'inputs/小说.md').read_bytes(),b.read_bytes())
        with self.assertRaises(ValueError):
            st.create(self.root,b)
        with self.assertRaises(ValueError):
            st.create(self.root.parent/'empty')

    def test_director_sequence(self):
        d=self.sample()
        r=st.inspect(d)
        for invalid in [['S01','S03'],['S03'],['S02','S01'],['S01','S01'],['S00'],[]]:
            choices=deepcopy(r['choices'])
            choices['groups'][0]['shots']=invalid
            with self.assertRaises(ValueError):
                director.decisions(st.read(d/st.EP/'剧本.md'),choices,r['shots'])

    def test_unknown_and_conflicting_rule(self):
        d=self.sample()
        r=st.inspect(d)
        for replace in [dict(lines=[2,12]),dict(use={'FAKE':'出错'}),dict(use={'BW014_B01':'既用又拒'})]:
            choices=deepcopy(r['choices'])
            choices['groups'][0].update(**replace)
            with self.assertRaises(ValueError):
                director.decisions(st.read(d/st.EP/'剧本.md'),choices,r['shots'])

    def test_source_changed(self):
        d=self.sample()
        (d/'inputs/剧本.md').write_text('another draft',encoding='utf-8')
        self.assertRaises(ValueError,st.inspect,d)

    def test_stale_review(self):
        d=self.sample()
        f=d/'drafts/directing.json'
        look=director.load(f)
        look['shots'][0]['cut']='人物抬头再切。'
        st.write(f,look)
        st.inspect(d)
        self.assertRaisesRegex(ValueError,'版本',st.export,d)
        self.assertFalse((d/'exports').exists())

    def test_no_adaptation(self):
        d=self.sample('末班车')
        (d/'drafts/改编.md').write_text('',encoding='utf-8')
        self.assertRaises(ValueError,st.inspect,d)

    def test_library(self):
        director.verify_library()
        rules,packs=director.catalog()
        self.assertEqual((381,11,30),(len(rules),len(packs),sum(v['cycles']==10 for v in rules.values())))
        with redirect_stdout(io.StringIO()) as buf:
            director.search(['接触'],iterated=True)
        self.assertNotIn('候选  ',buf.getvalue())
        self.assertIn('BW014_B03',buf.getvalue())

    def test_script_export_history(self):
        d=self.sample()
        history=[st.export(d),st.export(d)]
        self.assertEqual(['v001','v002'],[x.name for x in history])
        for directory in history:
            data=director.load(directory/'分镜.json')
            self.assertEqual([0,73,118],[s['start'] for s in data['shots']])
            self.assertEqual(218,data['frames'])
            self.assertEqual(['等一下！'],[cue['text'] for cue in data['speech']])
            for f in directory.glob('*.md'):
                for target in re.findall(r'\]\(([^)]+)\)',st.read(f)):
                    self.assertTrue((directory/target).is_file(),target)
        with patch('generate.ask',side_effect=AssertionError('不应发起生成')):
            self.assertRaises(ValueError,generate.generate,d,st.intake(d))

    def test_novel(self):
        d=self.sample('末班车')
        directory=st.export(d)
        self.assertTrue((directory/'改编.md').is_file())
        data=director.load(directory/'分镜.json')
        self.assertEqual((480,6,6),(data['frames'],len(data['shots']),len(data['speech'])))
        with (directory/'分镜表.csv').open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.reader(f))
        self.assertEqual(len(rows),7)
        self.assertEqual(len({len(x) for x in rows}),1)
        self.assertIn('我妈刚下车。',st.read(directory/'分镜脚本.md'))
        self.assertEqual('hold',data['directing']['shots'][4]['method'])

    def test_markup_and_spreadsheet_text(self):
        import output
        r=st.inspect(self.sample(),final=True)
        r['title']='</script><img src=x onerror=alert(1)>'
        self.assertNotIn(r['title'],viewer.render(r))
        self.assertTrue(output.csv_value(' =1+1').startswith("'"))

    def test_wrong_length(self):
        d=self.sample()
        meta=st.intake(d)
        meta['frames']+=1
        st.write(d/'project.json',meta)
        self.assertRaisesRegex(ValueError,'累计',st.inspect,d)

    def test_paths(self):
        d=self.sample()
        meta=st.intake(d)
        meta['inputs']['script']['file']='../secret.md'
        st.write(d/'project.json',meta)
        self.assertRaises(ValueError,st.intake,d)


    def test_original_production_note(self):
        original=self.root.with_suffix('.md')
        original.write_text('[OS] 老周：等她看完。【反转钩子】',encoding='utf8')
        line=dict(tag='OS',speaker='老周',text='等她看完。')
        st.native._compare_original(original,[line],{'老周'},[])
        original.write_text('老周(画外喊破音)：等她看完。【反转钩子】',encoding='utf8')
        st.native._compare_original(original,[line],{'老周'},[])
        for change in [dict(tag=''),dict(tag='VO'),dict(speaker='小顾'),dict(text='等他看完。')]:
            self.assertRaises(ValueError,st.native._compare_original,original,[{**line,**change}],{'老周'},[])

    def test_generate_offline_retry(self):
        # Replay a known script through the JSON-only boundary. Never call an account in tests.
        job=self.root
        sample=EX/'蓝票夹'
        st.create(job,script=sample/'inputs/剧本.md')
        data=director.load(sample/'drafts/directing.json')
        data.pop('schema')
        data.update(board=st.read(sample/st.EP/'分镜.md'),visual=st.read(sample/st.EP/'视觉设定.md'),
                    groups=director.load(sample/st.DECISIONS)['groups'])
        for shot in data['shots']:
            shot['beats']=[dict(frame=n,what=text) for n,text in shot['beats']]
            shot.setdefault('reveal','')
            shot.setdefault('why','')
        ids=set()
        for group in data['groups']:
            group['first'],group['last']=group.pop('lines')
            for key in ['use','reject']:
                ids.update(group[key])
                group[key]=[dict(id=k,reason=v) for k,v in group[key].items()]
        plan=dict(script=st.read(sample/st.EP/'剧本.md'),plan='缩减镜数',adaptation='',candidates=sorted(ids))
        scores=director.load(sample/'drafts/critic.json')
        review=dict(notes='测试用审稿',review='测试用说明',decision='APPROVE_WITH_NOTES',
                    scores={k:dict(score=scores[k],reason=scores['Reasoning'][k]) for k in st.native.RUBRIC})
        bad=deepcopy(data)
        bad['shots'][0]['frames']+=5
        with patch('generate.ask',side_effect=[plan,bad,data,review]) as answer:
            generate.generate(job,st.intake(job))
            self.assertEqual(4,answer.call_count)
            self.assertEqual(answer.call_args_list[2].kwargs['feedback']['draft'],bad)
        self.assertEqual(director.load(job/'revisions/候选01.json')['draft'],bad)
        self.assertEqual(218,st.inspect(job,final=True)['frames'])

    def test_lamp_script_has_priority(self):
        job=self.sample('灯')
        script=st.read(job/'inputs/剧本.md')
        self.assertEqual(script,st.read(job/st.EP/'剧本.md'))
        out=director.load(st.export(job)/'分镜.json')
        self.assertEqual(288,out['frames'])
        self.assertEqual([0,132,228],[row['start'] for row in out['shots']])
        self.assertEqual(['等她看完。'],[cue['text'] for cue in out['speech']])
        with patch('generate.ask',return_value=dict(script='不替换定稿',candidates=[])):
            data,_=generate.adapt(st.intake(job),dict(script=script,novel=st.read(job/'inputs/小说.txt')))
            self.assertEqual(script,data['script'])
