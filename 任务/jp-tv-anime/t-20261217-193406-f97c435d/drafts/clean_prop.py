"""Try a separate local Qwen edit, keeping a lossless image for manual comparison."""
from pathlib import Path
import json, sys
from keys_test import OUT, ink
if __name__=='__main__':
 assert sys.argv[1]=='teapot'
 prompt='在右侧桌面上，移除最右边百合花下面的第二只矮胖的金边白瓷带盖壶，露出后面窗户和浅色桌布。保留桌子中央较高的金边白色长嘴茶壶、左边的茶杯和右边的方糖。整张画面只能有一把壶。保持人物、脸部、双手、裙子和凳子的画法与构图完全不变。'
 result=ink.generate(OUT/'seat.png',OUT/'teapot.png','qwen',prompt,1024,576,87053)
 (OUT/'teapot.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
