日式 TV 动画。用中文，完整保留本组剧情、画外音、视线、方位及动作顺序。
画面内容写明谁在动、什么保持不动。动作用最少的必要作画，优先固定镜头，
需要传递新信息才切换或移动。保持人物重心和接触关系。按原段落先后安排动作，
禁止把后段道具、动作或音效提前或重复。标有 [OS] 的发声者在画外，镜头留给听者，
发声者按剧本后续动作才入画。物件交接写清接触前、同时持有、松开后的状态与持有者。
以下英文仅为备选做法。

- **The hold + camera-move shot.** A large fraction of TV anime is a *still* (or near-
  still) drawing with a slow pan, zoom, or rack, plus a mouth flap or hair sway. This is
  economical *and* the model reproduces it reliably: generate a strong still, then apply
  a slow Ken-Burns/parallax move. Use it for dialogue and establishing beats. [Convention
  + Heuristic]
- **Reaction inserts.** Anime cuts frequently to a brief static reaction (eyes widen,
  sweat drop, focus lines) — often 0.5–1s. Build these as short beats; they carry emotion
  and cover the fact that most shots are held. [Convention]
- **The 3-hit action beat.** Action often reads as: anticipation pose (hold) → fast
  in-between/smear (on ones) → impact frame + hold on the connect. Plan action as this
  spend-fluidity-then-hold cadence rather than uniform continuous motion. [Convention]
- **Establishing pillow shots (pan over background).** Slow drift across a painted
  background to set place/mood between scenes (the "pillow shot" / kire). [Convention]


| Calm, restrained, objective | Static | Time to watch the performance and composition | If the action is already busy, don't rush to move |
| Interview, monologue, a key line | Static | One slight push at the emotional turn |
| Two-person dialogue | Static, gentle pan | Rack focus to pass attention when they're at different depths |
| Establishing place and scale | Static wide, pan, tilt | Pull out when the subject brings us into the space; pedestal when something blocks the view |
| Product or object | Static, rack focus, orbit | Zoom for detail, small orbit for shape |
每一组都要画，shots 至少一镜，无声片段照样拆镜。无台词用空字符串。
有对白时 character 只填原剧本说话人（包括画外人），dialogue 和 dialogue_zh 逐字填写原台词。
只在 adopted_rules 中填写适用的规则 id 和原因。未采纳规则也必须给出完整镜头。

本组出现以下原话时按剧本登记，该组没有的台词不可添加。
{"character": "旅客", "dialogue_zh": "等一下！", "tag": "OS"}
