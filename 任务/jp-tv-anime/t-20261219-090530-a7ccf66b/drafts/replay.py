"""Format integration only. No external calls. Test the independent two-scene study as separate inputs."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from audit import BASE, SAGE, checkout
from curate import build

def test(root):
    checkout(root,SAGE)
    sys.path.insert(0,str(root/'src'))
    from sage_pipeline import inference
    from sage_pipeline.config import PipelineConfig
    from sage_pipeline.schemas import validate_rule
    scenarios=json.loads((BASE/'results/scenarios.json').read_text('utf8'))
    assert scenarios==build()
    ids={validate_rule(rule)['id'] for pack in scenarios for rule in pack['rules']}
    assert len(ids)==24
    # Explicit canned responses, based on human-readable proposals in the accompanying trial report.
    trials=[
      ('档案库','被要求解锁的人不动，同伴按住他的手打开档案。',[1,3,4],
       [['走向控制台','远景','侧平',''],['沉默','特写','正','解锁。'],['两手与面板同框，压实才确认','近景','侧','身份确认。'],['回到数据柱亮起','远景','侧平','']],
       [('P1.3','给沉默独立画面'),('P3.1','同框看施力'),('P3.2','按实才确认')]),
      ('床边','震声打断沉思，认出电话后急忙接起。',[2,4,5],
       [['玩具车，听声抬眼','中景','侧平',''],['读到来电人，抓机','特写','俯',''],['举到耳边急问','近景','侧平','艾玛？米洛没事吧？']],
       [('P2.1','先看听者'),('P4.1','号码身份要能读清'),('P5.1','拉开没有新信息，按例外停住')])]
    for name,desc,route,shots,decisions in trials:
        class Replay:
            def __init__(self,*args):
                self.cursor=iter([
                    {'groups':[dict(group_id=1,scene=name,summary=desc,script_content=desc)]},
                    {'routing':[dict(group_id=1,scenario_ids=route,reasons=[scenarios[i-1]['label'] for i in route])]},
                    dict(shots=[dict(scene=name,visual=v,shot_size=s,camera_angle=a,camera_movement='固定',
                        character='',dialogue=t,dialogue_zh=t) for v,s,a,t in shots],
                        adopted_rules=[dict(rule_id=k,reason=x) for k,x in decisions])])
            def chat(self,*args,**kwargs):
                return json.dumps(next(self.cursor),ensure_ascii=False)

        with TemporaryDirectory() as tmp, patch.object(inference,'ModelAPI',Replay), patch('httpx.post',side_effect=RuntimeError('Disabled')):
            folder=Path(tmp)
            script=folder/'in.txt'
            vocab=folder/'vocab.txt'
            script.write_text(desc,encoding='utf8')
            vocab.write_text('固定，近景，中景，远景，特写',encoding='utf8')
            cfg=PipelineConfig(path=folder/'test',values=dict(api={},models=dict(generation='offline-replay'),inference=dict(group_workers=1)))
            def run():
                inference.run_inference(cfg,script,vocab,BASE/'results',folder,top_k=3)
            run()
            assert json.loads((folder/'routing.json').read_text('utf8'))['routing']['1']==route
            attr=json.loads((folder/'attribution.json').read_text('utf8'))
            assert [r['rule_id'] for r in attr[0]['adopted_rules']]==[i for i,_ in decisions]
            with (folder/'storyboard.csv').open(encoding='utf-8-sig', newline='') as f:
                table=list(csv.reader(f))
            assert len(table)==len(shots)+1 and all(len(row)==9 for row in table)
            decisions.append(('P8.1','故意引用未选包'))
            try:
                run()
            except ValueError as exc:
                assert 'P8.1' in str(exc)
            else:
                raise AssertionError('Unrouted rule was accepted')
            print('Replay OK',name,route,len(shots),'unrouted blocked')

if __name__=='__main__':
    test(Path(sys.argv[1]).resolve())
