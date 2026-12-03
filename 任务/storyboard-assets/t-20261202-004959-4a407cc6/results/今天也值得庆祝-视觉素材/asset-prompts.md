# 实际生图提示词记录

生成方式：Codex 内置 ImageGen；角色、场景与道具均为独立调用；项目成图已复制到本素材包。

## A01—A03 人物

共同结构：`Use case: stylized-concept`；`Asset type: production character turnaround sheet for an AI storyboard`。输入图均为 R01 官方角色页立绘，只把对应位置人物作为身份与服装锚点。要求一张图内给出正面、严格左侧面、完整背面，三人形等高，浅灰棚拍背景，中性站姿，脚部完整，无文字、无标注、无水印、无 logo。

- A01：只取官方图中间的艾尔妲；锁定银白长发、金蓝异色瞳、成对黑色机械角、黑/深蓝/金战斗服、红领口、非对称深色披肩和蓝色能量内衬；不手持武器，不换装。
- A02：只取官方图左侧的林德薇恩；锁定长银白高束发、金蓝异色瞳、带粉色晶体的大型黑色角饰、深蓝/黑非对称战斗裙、羽状领口、粉色腰带和花形裙甲；不手持武器，不换装。
- A03：只取官方图右侧的德蕾琪娜；锁定银白短发、侧编辫、黑色花形发夹、金蓝异色瞳、无大型角饰、炭黑/深蓝无袖短裙、黄金额饰、青蓝花瓣裙甲和露趾鞋；保持小个子成年体型，不加盾牌或武器。

## B01—B03 场景

- B01：用 R06/R08 作为罗斯凯利法材料和画风参考，制作同一公寓的玄关、客厅与厨房开口；左入户门，中右深蓝沙发和暖木低桌，右侧开放厨房，空白金色纸带歪挂，黑蓝终端在低桌；黄昏橙光，16:9，无人物无文字。
- B02：用 B01 锁定同一公寓几何与物件身份，用 R08 辅助官方风格；厨房包含蓝黑橱柜、暖木台面、水槽、汤锅、砧板、胡萝卜、蘑菇篮、洗菜篮、汤勺和毛巾；开口外仍看到 B01 客厅、纸带与终端。
- B03：用 B01 锁定同一公寓；夜间三座餐桌，正好三碗三勺、一只直径约 24 cm 的大号庆祝蛋糕和三片面包；背景纸带已贴正，终端反扣；暖金吊灯，无第四套餐具。

## C01—C04 道具

道具均以对应选用场景为输入参考，使用透明背景，要求完整边缘、无环境、无文字、无水印、无 logo。

- C01：同一空白金色纸带的三状态——歪挂、单端松脱、贴正；胶带身份一致。
- C02：同一黑蓝金工作终端四视图——闭合顶视、闭合三分之四、打开熄屏、反扣背面；无品牌和界面文字。
- C03：砧板、厨刀、整根胡萝卜与 6 段、蘑菇篮、洗菜篮、汤勺、白色蓝条毛巾、汤锅和锅盖；各物分开，数量锁定。
- C04：主组严格为 3 只斜条纹深蓝碗、3 把简洁金属勺、1 只带小缺口的大号草莓奶油蛋糕、3 片面包；附单碗近景和蛋糕顶视补充视图。

## 风格修订 v002：最终选用提示词

生成方式仍为 Codex 内置 ImageGen。人物输入为各自 v001 三视图、`REF-OFFICIAL-CHARACTER-挽昼-角色页立绘.png` 与 `REF-OFFICIAL-DOSSIER-挽昼-代理人档案.jpg`；场景输入为各自 v001 与 `REF-OFFICIAL-ROSCAELIFER-03.jpg`、`REF-OFFICIAL-ROSCAELIFER-05.jpg`；道具输入为各自 v001 与 R03。所有修订均要求无文字、无水印，不新增角色或剧情物件。

### A01—A03

- A01：`Redraw 艾尔妲 as a precise front, left profile and back turnaround with a more authentic Zenless Zone Zero character-rendering language. Preserve the tall adult body, silver-white long hair, paired black angular horn devices, heterochromia, navy-black bodysuit, asymmetric exposed thigh, mechanical gloves and boots, black shoulder cape, deep-blue energy cape tails, red accents and small gold hardware. Use crisp hard-edged cel shading, angular graphic shadow blocks, varied bold line weight and dense but readable mechanical seams. Plain light background; immaculate condition; no weapon; no redesign.`
- A02：`Redraw 林德薇恩 as a precise front, left profile and back turnaround. Preserve the silver-white high ponytail, large black angular horn devices with magenta light details, heterochromia, fitted navy-black corset dress, asymmetric armor skirt modules, magenta ribbon tails, long gloves and mechanical high boots. Use crisp hard-edged cel shading, sharp asymmetric silhouette, compact paneling and magenta seams. Plain light background; clean condition; do not simplify or symmetrize.`
- A03：`Redraw 德蕾琪娜 as a precise front, left profile and back turnaround. Preserve the petite body, short silver-white bob covering one eye, side braid, amber visible eye, black-gold hair ornaments, black high-neck mini dress, bronze-gold mechanical chest plate, yellow piping, engineered dark-blue layered side modules, fingerless gloves, thigh strap and open-toe mechanical boots. Use hard-edged cel shading, angular shadows, clear panel seams and engineered geometry. Plain light background; clean condition; avoid generic cute-gacha softness.`

### B01—B03

- B01 v003：`Redraw the same entry and living room as a clean, well-maintained, comfortable New Eridu apartment. Preserve the left entrance door, blank crooked gold banner, sofa under the window, wooden coffee table with one closed terminal face-up, right kitchen opening and sunset. Use hard-edged anime cel shading, chunky retro-future geometry, intentional asymmetry and restrained abstract decals. Navy, warm gray, off-white and wood; restrained ochre accents. Strictly avoid peeling paint, damaged concrete, rust, cracks, repair tape, grime, workshop/slum feeling and luxury-hotel ornament.`
- B02 v003 基础：`Redraw the same open kitchen as a clean, well-maintained and warm New Eridu apartment kitchen. Preserve the view toward the living room, sink, stove, steaming pot, cutting board, knife, carrot, mushroom basket, vegetable basket, ladle and striped towel. Use crisp contours, flat graphic shadows, chunky retro-future appliances and clean navy/cream/wood materials. Avoid chips, cracks, rust, grime, repair work, excessive hazard stripes and workshop feeling.`
- B02 v004 局部精修：`Change only the carrot preparation. Keep one uncut whole carrot segment and show exactly SIX clearly separated cut carrot pieces, fully visible and easy to count. Preserve absolutely everything else.`
- B03 v003 基础：`Redraw the same nighttime dining view as a clean, well-maintained and cozy New Eridu apartment. Preserve the blank straight banner, sofa/window/kitchen continuity, round table with exactly three chairs, three bowls, three spoons, one cake and three bread slices, and one terminal on the rear table. Use hard-edged cel shading, clean chunky furniture, warm graphic lighting and restrained abstract decals. Avoid peeling paint, cracks, rust, repair tape, damaged chairs and workshop/slum feeling.`
- B03 v004 局部精修：`Change only the single closed work terminal on the rear coffee table. Flip it face-down so the underside is visible with four small rubber feet and a recessed bottom panel. Keep the same navy-black terminal in the same place and preserve every other object and count.`
- B03 v005 蛋糕比例精修：`Change only the strawberry cake at the center of the dining table. Enlarge the cake and serving plate uniformly by about 25 percent, so the cake diameter reads as approximately 1.1 times a nearby soup-bowl rim. Keep it centered and preserve the frosting, strawberries and cut-away side. Keep the room, exactly three chairs, three bowls, three spoons, three bread slices, banner and face-down terminal unchanged.`
- B03 v006 再放大：`Enlarge only the central strawberry celebration cake and its serving plate to 150% of their size in v005. This is an additional 50% enlargement. Keep the cake near the same center position; allow only a tiny left shift if needed to avoid the bread. Preserve the room, three chairs, three bowls, three spoons, three bread slices, steam, banner and face-down terminal.`

### C01—C04

- C01 v002：`Redraw the exact three blank gold paper-banner states with hard-edged cel shading, angular graphic shadow blocks, sharp contour, slightly imperfect cut-paper edges and muted brass-gold facets. Preserve top straight/two tapes, middle one end loose, bottom straight/two tapes. True transparent background; no lettering or extra state.`
- C02 v003：`Redraw the same four-view black-and-navy terminal in a clean, well-maintained New Eridu retro-future style. Preserve closed top, closed three-quarter, open front with screen fully off, and underside/back. Use hard-edged cel shading, chunky asymmetric panels, functional vents/latches and restrained cyan indicators. True transparent background; no floral emblem, brand text, rust, grime, heavy scratches or battle damage.`
- C03 v002：`Redraw the exact kitchen action inventory with hard-edged cel shading, decisive contour, flat shadow blocks and chunky retro-future household design. Preserve the cutting board views, knife views, one whole carrot plus exactly six cut pieces, mushroom basket, wash basket, ladle, striped towel, pot and lid. True transparent background; no vignette, soft airbrush, floral emblem or extra object.`
- C04 v002：`Redraw the exact dining inventory with hard-edged cel shading, bold contours and graphic stylized food. Preserve exactly three soup bowls, three spoons, one small strawberry cake with existing alternate views, and exactly three bread slices. True transparent background; no fourth place setting, floral emblem, soft product-render gradients or extra object.`

## 连续性修订 v002.3：最终选用提示词

生成方式仍为 Codex 内置 ImageGen。场景修订以 B01 v003、B02 v004、B03 v006 为互相约束的同一公寓参考；道具修订分别以 B02 v005、B03 v006 为正式场景事实源。所有旧版保留。

- B01 v004：`Change only the entrance-door design and the right-side kitchen-opening trim so they match the same clean apartment in B02/B03. Remove the circular center emblem and bottle-shaped gold outline. Use a clean dark navy door, cream/light-gray angular trim and restrained diagonal ochre-and-cream slash graphic. Preserve the exact room, sunset, crooked blank banner, face-up terminal, furniture, counts and well-maintained condition.`
- B02 v005：`Make exactly two continuity edits: add the slightly crooked blank gold paper banner above the visible background door, and flip the single background work terminal face-down with four small rubber feet and a recessed bottom panel visible. Preserve the entire kitchen and exactly one uncut carrot segment plus exactly six separated cut pieces.`
- B02 v006 终端强化：`Change only the single closed work terminal on the background coffee table. Flip it fully face-down and render the underside unmistakably with a recessed dark bottom panel and four visible corner feet, following C02 v003. Preserve the crooked blank banner, kitchen and carrot counts exactly.`
- C03 v003：`Redraw the kitchen prop sheet to match B02 v005: one board, one knife, exactly one uncut carrot segment plus six cut pieces, one mushroom basket, one wash basket, one plain metal ladle, one blue-striped towel, and one cream/navy pot with lid and restrained diagonal slash motif. True transparent background; no extra object.`
- C04 v003：`Redraw the dining prop sheet to match B03 v006: exactly three diagonal-striped navy soup bowls, three plain stainless-steel spoons, one large cream strawberry celebration cake with the same missing wedge and four large strawberries, and exactly three bread slices. Supplemental top cake view and one matching bowl close-up are allowed. True transparent background; no fourth setting or extra object.`

### 未选候选

- 场景 v002 使用了大面积掉漆、裂纹、修补和重度旧化，形成工棚/贫民窟感，与用户确认的住宅状态不符，全部保留但不进入正式清单。
- C02 v002 的重度刮痕过强，改用干净维护版 v003。
