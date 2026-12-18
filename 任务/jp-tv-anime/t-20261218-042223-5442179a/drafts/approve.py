"""Key inspection notes for this production. Run after stage.py and the animatic."""
from stage import root, read, save
notes=[
('harbour','光带在左，灯塔在右，远山清楚。天空给鸥鸟留出横向路径。'),
('table','木面下半段留给布船和手，桌面反光与光源同侧。手从左入，船停后撤手。'),
('matron-C','鼻梁细金镜、盘辫和白耳坠清晰。眼神向左下，孩子在画外。'),
('child-C','两枚金夹、栗发和黄领，向右上留空。视线走到下缘仍须保留睫线。'),
('matron-C','沿用上镜的肩线、耳坠与领饰。微笑取原片后半段，不能重复上一镜的起势。'),
('table','窗格和桌面维持同一位置。蓝船从右进，不能越过左侧红船。'),
('child-C','两枚发夹留在画面内。保持抬头看向右上，嘴角与眼神另绘。'),
('pair-C','左小右大。眼镜落在鼻梁，窗格方向正确。中间参考图只给先后，底片须重查轮廓和耳坠。'),
('harbour','日光方向和远山接回片首。红左蓝右，落水位置接双人镜。')]
board=read(root/'drafts/board.json')
for s,(key,note) in zip(board['shots'],notes,strict=True):
    s.update(keys_ok=True,key_review=note,description=s['description'].replace('。。','。'))
    s['refs']['layout']=dict(file=f'inputs/{key}.png',use=note)
    if s['id']=='S08':
        s['refs']['action']['file']='inputs/lead.png'
        s['refs']['state']=dict(file='inputs/land.png',use='笑着停在桌边，两人的脸留在船尖之上。')
if (root/'inputs/final.wav').exists():
    board['mix'].update(file='inputs/final.wav',source='原曲主题、港口、桌面、脚步和衣料。按新底片另混 S82 第一次短笑气声，无对白。')
    board['shots'][7]['soundscape']='外婆张口时一声很轻的笑气，两处衣料响，海声提前。'
save('drafts/board.json',board)
