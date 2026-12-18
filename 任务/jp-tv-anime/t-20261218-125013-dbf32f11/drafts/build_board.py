"""《钓一条就走》EP001 技术转录。仅写 drafts/board.json，不生成原画或录音。

从仓库根目录运行 py -3 <本文件> 生成工作板。
--dub 路径 接收按原顺序排好的 27 对全片格号 [in,out)，或带 frames 的
27 项对白对象，或含该列表的 {"dub": [...]}。只用格号校时，原词取自 v004。
--check 只做内存验证。已有实听排时的工作板重建时自动沿用，除非显式传入新表。
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[2] / "tools"))
import tv_anime as tv
import tv_anime_plan as plan

STORY = "revisions/plan/v004"
ART = "revisions/plan/v006/plan.json"
BOARD = ROOT / "drafts/board.json"
LOOK = {
    "model": "以 v006 选图为准。薇斯纳浅金高马尾、白手套、两对薄翼，粉结在本人右胯。达妮卡深青低束发、两鬓小白饰、黑手套、白袜黑鞋。两人同地面时达妮卡眼位略高。",
    "line": "细彩线，外轮廓略重。眼睑与指尖收细，湿发分大束，远景只留剪影和辨识色。",
    "palette": "依作者样帧。暖白皮肤和浅金木台，冷青湖水压后。金结竿归薇斯纳，蓝结竿归达妮卡。红绳、白流苏和空白浅黄尾签单独辨色。",
    "shadow": "人物平涂，硬边一层主影，接触点少量深影。背景用低对比色块，不让栏杆、枝叶或波光压脸。",
    "light": "水下左上漏光。早晨木台低光，正午篷下短影，傍晚画左逆光，入夜小灯在右后。花园明亮，叶隙内保持暗部。"
}
# 原稿镜内格序从 1 数起。这里的试读时间改为零基、左闭右开。
# S53 第19至36格，S54 第3至38格，S61 末留6格，S82 第71格末字止。
# 其余按演出动作预留气口，不能当成已听过的字级口型。
READ = {
    "S10": (6, 40), "S14": (5, 51), "S15": (6, 50), "S16": (29, 46),
    "S17": (2, 20), "S24": (6, 66), "S25": (3, 46), "S27": (24, 68),
    "S28": (4, 52), "S29": (3, 26), "S42": (4, 34), "S43": (2, 29),
    "S46": (15, 32), "S47": (5, 36), "S48": (13, 42), "S53": (18, 36),
    "S54": (2, 38), "S61": (31, 52), "S64": (3, 46), "S65": (3, 56),
    "S67": (6, 29), "S71": (15, 71), "S75": (9, 61), "S76": (10, 26),
    "S78": (10, 67), "S79": (11, 45), "S82": (0, 71),
}

# 镜头正文只写动作和机位。台词全在 dub，原分镜的音乐、留白和拟音要求另存 sound_note。
# 最后一栏是 H3 的无对白现场底声与拟音，供后期分轨时参考。
DIRECTIONS = """
S01|Low 35 mm underwater medium close-up. Ease back from the blue knot to the blonde diver lying on a dark ridge. She seats the bass on the hook, withdraws her supporting glove and glances up, missing the paper corner on its tail. The ridge stays featureless.|Muted underwater rumble, a single taut line vibrating.
S02|Over her shoulder, 65 mm, angle down. A black left glove enters from the right, taps her shoulder twice and pinches the paper corner. Tilt down half a hand to the tail as the tag peels away to the right. The fin springs back.|Two muffled taps and an unusually clear paper rip halfway through the peel.
S03|Locked side medium shot at rock level. The blonde nods right, turns shoulders then hips left, hair following across her eye. She kicks half a metre out of frame and abruptly clamps her feet together. Only the boot tips remain on the left.|Two small bubbles, then a conspicuous gap.
S04|Eye-level two-shot. Pan slightly right with the reversing boots, knees then shoulders. The blonde turns and looks up along the black glove. Stop as the teal-haired diver appears on the right, left fist shut and right arm concealed behind her back. Their masked eyes meet.|A single small bubble breaks away beside a mask.
S05|Low staggered close two-shot. The teal-haired diver shifts to block the first peek. Track the blonde's second, lower peek past the right elbow to reveal a second bass in the concealed right hand. The blonde's eyes widen.|Soft cloth moving through water.
S06|Locked frontal close shot at fish height. One bass hangs from the blue knot. The right black glove lowers the other to match belly heights. Freeze both aligned bodies for the last twelve frames.|The resonance dies away, leaving a few small bubbles.
S07|Static extreme close shot. A bubble sinks backwards to the right third for eight frames. On frame nine match cut to the reel on the same centre and diameter. The ratchet reverses as dusk changes to morning. Hold the spindle still for the final two frames.|Reversed bubbles and reel ratchet, both gone for the final two frames.
S08|Low lake-side view. Pull back from the reel on the right to a wide view of both anglers and the restaurant to their right. The teal-haired angler casts first. The blonde follows half a beat later, her gold knot arcing left of the blue. Keep the water below clear.|Two quick staggered runs of fishing line.
S09|Fixed oblique overhead close shot. The blue knot touches down on the right, then gold breaks the reflection to the left. The two ripples meet in the middle as the hooks sink and the floats settle.|Two small plips, light then heavier.
S10|Fixed chest-height frontal two-shot from the lake, table forward right. The teal-haired angler sets her rod down, speaking toward the left. The blonde sets hers down and sits first. The angler on the right lifts tea in her left hand and starts to sit.|One rod handle clicks into its rest, followed by a softer second click.
S11|Oblique close shot across the table edge. As her companion looks at the tea, rack focus from the blonde's raised eyes to her hidden white glove. She crooks her right little finger to screen right. The vacant chair fabric starts to billow.|Saucer resonance fades into a rising breeze.
S12|Locked frontal shot below the knees. All four feet of the right chair slide right along the board seams in one gust. The black shoe plants on its right forefoot and the knee pivots to screen left. Leave the vacated space visible.|One short whistle of wind over scraping chair feet.
S13|Fixed seated-height two-shot through the knees. The teal-haired angler follows the shift sideways onto the blonde's lap, knees right. Her left wrist levels the cup. The chair dips and the blonde's grin freezes as tea rolls back from the rim without spilling.|A chair creaks and tea sloshes softly back into the cup.
S14|Slightly high close two-shot over the cup. Follow the seated woman's gaze down as she raises herself slightly, speaks and points with her right hand to the trapped net handle. The blonde looks at her own right hip and reaches the catch.|A short pause before a small clasp ticks.
S15|Frontal medium close shot from slightly left. The blonde's right hand draws the net clear, passes it behind her back to her left hand and clips it to her left rear hip. Tilt up to her questioning face as she leans right. Her companion raises the cup to her lips.|A small belt clip snaps shut softly.
S16|Locked eye-level close two-shot. The teal-haired woman sips, lowers the cup and swallows visibly. Only after a pause do her lips move, eyes level and calm. The blonde slowly raises both eyebrows.|One quiet swallow followed by a pause.
S17|Low frontal facial close-up, the other shoulder at the right edge. The blonde snaps her brows down, thrusts her face forward for a clipped retort and recoils through the shoulders.|A faint chair rattle from the right.
S18|Locked low full two-shot. The teal-haired woman pushes through her toes and shifts back to the right. The sliding chair catches her just as she sits. Its four feet stop. The blonde notices a flash of white tail on the left bank.|Feet brush over boards, canvas takes the weight, grass rustles.
S19|Low wide view along the bank. Track left briefly with a white fox darting past the lens. The blonde beats her wings and leaves the chair in pursuit. White fur sweeps across the left third to fill the foreground.|Grass brushes, wingbeats recede and fur swishes past.
S20|Pull back from the white tassel on the left third to a lake-side medium shot. Above right the teal-haired woman on the low ladder smooths a lock. Below left the blonde holding pie blows the tip up twice, faster the second time. After the third full stroke a longer puff bows the entire lock.|Two short puffs and one long one, each just after the fingertips leave the silk.
S21|Low medium close-up at table level. Rack from the last bite of pie to the lowered eyes above right. The blonde swallows. The teal-haired woman waits, eyes moving from the empty mouth to the red cord, her glove still.|Pastry snaps, a swallow, a soft flap of canvas.
S22|Low oblique medium shot. Tilt up with the blonde as she beats her wings to reach the left awning corner. Knees tucked, she crosses two white locks into a loop. At right the black right glove closes around the red cord.|Light wingbeats, silk sliding and a tiny brass clink.
S23|Fixed low medium wide shot including the suspension point. The right black glove pulls down. The cord tightens through the brass ring. Checked cloth lifts the blonde at the waist. She releases the tassel and folds her wings as her legs flip up. The pouch dips and rebounds.|Rope runs through brass, a sharp ring, canvas rolls up with a muffled thump.
S24|Level close shot of the blonde hanging upside down. Follow the pouch through a small return swing and stop with her face. Eyes round toward the lower right, she asks a question, pauses, then tilts her head with a teasing half smile for the follow-up.|A rustle of folds fades to a quiet background.
S25|Low close shot toward the right. The teal-haired woman steadies the rope and answers evenly. After her mouth closes tilt up the rope to two legs protruding above the awning. Boot tips part slightly at the top of the swing.|A fabric creak, then cut the restaurant ambience.
S26|Locked oblique close-up on the lake. Two upright float tips match the previous boot tips. One pine needle drifts between them and past the dark pine reflection. Neither float moves.|Quiet lapping and one distant evening bird.
S27|Eye-level frontal two-shot from the lake. The teal-haired woman turns left while massaging her own right shoulder with her left hand. Their eyes meet. The blonde looks down at the glove, stifles a yawn, looks up and gently makes a suggestion. The glove stops.|A half breath cuts short, a brief pause over lake ambience.
S28|Locked eye-level three-quarter close-up facing left. The teal-haired woman releases the pressure on her right shoulder, glances down at the rod tip as she replies, then returns her gaze left before finishing.|Gentle water remains in the pause.
S29|Fixed oblique close-up at eye height. The blonde starts replying toward the right. Her eyes dip, return, then her mouth closes without finishing the thought.|Low shore ambience drops to a half-beat hush.
S30|Fixed high wide view of opposite shops. The blonde heads left and the teal-haired woman right. Both step into their separate shops together. The short blue-green and long red curtains fall back behind them, leaving the street empty.|Footsteps separate in stereo and two curtains flap in succession.
S31|Equal split screen, aligned counters in frontal close view. The white glove left and black right glove right each lift a bass. Tilt both halves up together. Tags swing with inertia. Match the two fish to their earlier spacing and pause.|Two wet lifts together, paper tapping fins, a muffled underwater sound at the cut.
S32|Fixed, slightly high two-shot underwater at mask level. The blonde's shoulders shake with laughter as her right glove reaches past the empty gold hook for the second tail. The teal-haired diver opens her left palm beneath it.|Low underwater pressure and strings of laughing bubbles.
S33|Palm insert over the blonde's right shoulder. Two stacked tags are visible in the black left palm. Rack focus to the eye at left behind the lens. The white fingertips stop under the fin, the eye widens and a last bubble rises.|The stream of bubbles cuts out. Eight quiet frames.
S34|Locked side close shot of both hooks. The black left glove slips the tags up a sleeve and steadies the gold line. The right hand brings the bass mouth to the hook, supporting its belly until the line takes its weight. Both fish hang independently.|A fine line tremor against the underwater hum.
S35|Oblique eye-level two-shot. The blonde raises her right thumb. A black right index finger gently presses it back into the fist, then points down as the wrist turns. Both pairs of eyes follow. Tilt to a narrow seam in the dark stone below.|Muted glove contact and an approaching low vibration.
S36|Locked extreme close-up across the ridge. The seam opens into a wet eye that turns toward the two silver reflections. Nearby blades of grass flatten together in the current.|A very low rolling sound, then suction.
S37|Pull rapidly back from a low side angle to reveal the entire giant black fish head. Grass streams into the rising mouth as both bass vanish. The teal-haired diver sweeps her left arm around the blonde, whose wings spread to carry them diagonally up clear of the jaws. Both lines snap taut.|The rushing water cuts to momentary silence on the gulp.
S38|Low medium wide shot from deck toward water. Tilt up from both ringing tips to the two faces breaking the surface. Water flips their goggles onto their foreheads. The black left arm releases and each left hand dives for its own handle, gold for blonde and blue for teal.|A pair of fishing bells and a burst of spray.
S39|Waist-height side wide shot. Both left grips close, one forefoot apiece braces on the deck. Rods bend deeper and spring. Arms, shoulders and trailing feet are dragged off in sequence. Follow the taut lines right to two white wakes, teal hair leading.|Reels whine sharply, two quick foot plants, water skimming.
S40|Track just above the waves. With rods held in left hands, the leading angler hauls a cable with her right hand. Tilt to the broad ice-blue anchor blade rising sideways under their feet. The blonde presses air beneath it with her right palm. Both pairs of knees compress on contact.|A breaking wave and two blunt impacts of soles against iron.
S41|Wide side view, wall of water to the right. The blonde lifts her right palm, shaping spray into two arcs. Tilt up the slope with the anchor. Both riders flex their knees against the climb. Only after clearing the crest do hair tips and cable float free.|Wind rises sharply as the blade leaves the wave.
S42|Low frontal medium two-shot travelling briefly with the anchor. The blonde straightens and opens her wings with an exuberant shout, left rod angled out. The teal-haired rider lifts her chin to look beyond the wingtip as a shadow crosses her forehead.|Wind through spreading wings.
S43|Low shoulder-level two-shot, teal-haired rider nearer right. She replies while looking up. The blonde follows her gaze. Tilt up to the enormous tail eclipsing the setting sun, its lower edge already sweeping left.|A low wind howl presses closer.
S44|Fixed high insert beside the blonde's right hip, soles and blade beyond. A white right little finger hooks inward. A gust sweeps under the shoes, pulling the anchor sideways to screen right. Slack cable lengthens until the last sole loses contact.|Repeat the short whistle from the chair slide.
S45|Level side medium shot. The blonde brakes with her wings, catches the falling woman's shoulders with her right arm and drops her elbow to lower both faces. Their left rods angle apart. Track down to the narrow gap as the fin sweeps right to left just above their noses.|A fast tail sweep from right to left masks the wind.
S46|Locked close two-shot with both faces level. As the fin exits left, spray pauses as a ring of pink flowers. Reclining in the blonde's arm, the teal-haired woman moves only her lips. The blonde's eyes finally return to her face in disbelief.|Wind falls away to a brief hush.
S47|Locked frontal medium close shot. On a sharp snap the flowers scatter back into spray. For one comic beat only the blonde squashes into a tiny round-faced caricature. Hair bursts out, she yelps and braces her right elbow up. The reclining woman's black glove shortens the slack cable.|A plucked string snaps and the wave sound rushes back.
S48|Low side wide two-shot with normal proportions. Tilt down with the pair. The teal-haired woman levels the returning blade by pulling the cable with her right hand. The blonde lifts her upright. Both land with bent knees. The first looks back with a question as the supporting arm lets go.|Shoes hit metal. A spinning reel abruptly falls silent.
S49|High oblique wide shot over the dock, lake left and restaurant right. Pan right along the wake. Both bare hooks spring apart as the giant fish leaps. The teal-haired rider ducks. As its belly clears the rail above the full terrace, droplets hang in slow motion.|Two taut lines snap back, stretched water noise, indistinct diners.
S50|Slow motion, angled down over the blade. Track the gold handle to the blue one. The black left palm half opens around the blue grip, takes the gold grip too and closes its fingers before the white left glove releases. That glove returns to the net on the blonde's left hip. The black right hand retains the cable.|Damped waves, the two handles click and a belt clasp ticks.
S51|Slow medium shot at the doorway, empty two-hole stand on the right. The black left wrist turns both reels outward and sends both rods into the stand in passing. Tilt down right with the handles. The left grip opens as slack lines cross above. The right hand retains the cable.|Two short knocks on wood, the second lighter.
S52|Slow low close shot over the blonde's left shoulder. Rise with the tiny net as her left hand draws it overhead. Dark scales pass, then a single fish eye fills the empty hoop exactly. Hold the alignment for ten frames.|A thin metallic ring from the hoop.
S53|Blonde's viewpoint. Tilt down right with the hoop from the eye to the leftmost white tassel over twelve frames. Rack focus to the red slipknot for six frames. On frame nineteen the fish shadow crosses the knot and normal speed resumes. A teal-haired profile at the right edge calls out.|Short rush of displaced air. Leave clean space for the separate call.
S54|Retreat diagonally at table height toward the red cord. The blonde calls back in one breath while her left hand snaps the net back onto her left hip. Wings tucked, right shoulder leading, she skims under the awning and reaches a white right index finger behind the loose end.|Fast air under the awning and a small clip closing.
S55|Low oblique view under the left corner. Her right fingers close and pull in flight. The slipknot releases along the hem. She lets go, catches the cloth corner and beats her wings down to scoop wind under it. Pan up from her hand to a row of exposed brass rings.|Soft cord friction followed by a series of bright brass clinks.
S56|Oblique close view along the ring axis from the lake end. The teal-haired woman's right wrist dips and flicks. Track the cable tip running through the rings in a wave. Her left hand braces the anchor end while her right takes up slack. The rings gather to open a sling.|Brass clatter runs near to far, ending as the last ring tightens.
S57|Locked profile of a diner at nose height. The fish lands in the sling. The rim tightens before the checked cloth stretches down under the weight. Eyes squeeze shut. The lowest fold stops a finger's width above the nose. Hold the bright gap for eight frames.|A muffled canvas impact, rope snaps taut, then silence.
S58|Wide side view with railing on the left third. The teal-haired woman plants her left foot on the rail, bends her knee, drives hips then shoulders and turns her right wrist lakeward. Follow the full swing left. The blonde raises the other corner, releasing cloth and wind only beyond the rail.|The strain of the cable rises to a short sliding hiss.
S59|High wide view beyond the railing, lake left. Follow the fish down left as it rolls free of the awning into open water. The empty cloth drifts back right. A wall of spray follows it over the rail. Cut at the crest.|Heavy splash, tail of the impact fading just before the first drop hits fabric.
S60|Locked seated-height view under the awning for three full seconds. Dents from raindrops race inland across the checks. Wind sets the corner back onto the post, all four sides taut again. Diners cautiously open their eyes at the last drops. A black glove secures the left slipknot.|Only droplets pattering on canvas for 72 frames, dense at first, thinning to a stop.
S61|Locked eye-level shot along the railing, teal-haired woman right. She feeds back the long red end. Rack from her gloves to the leftmost white tassel curling up by itself. She gives it a sidelong glance, evens both ends and only then speaks.|A still interval after the rain. Six quiet frames after the line.
S62|Fixed extreme close-up on the left third against warm lake light. The curled white lock subsides level with the others. A bead travels down the silk, stretches and parts. Match its position to the wet blanket corner.|Very gentle lapping only. Save the drop impact for the next shot.
S63|Slightly high close-up, 55 mm. Hold the dripping blanket corner for eight frames. Rack to the tangle under the lamp. The two pairs of hands tighten the knot from opposite ends, then relax together. Both recovered rods lie behind the table.|One drop hits timber, followed by line brushing wool.
S64|Locked level two-shot across the table. Their heads draw close. The teal-haired woman works the knot while speaking, spreading two roughly equal loops over two black fingers. The blonde looks up without releasing her end.|Lake water taps gently against the piles.
S65|Close two-shot at table height. Track right as the blonde releases one finger, pauses briefly in her request and offers her open white palm from beneath the blanket. A tin slides over to touch her fingers, lid still in shadow.|Soft wool and a light tin slide.
S66|High table insert, 90 mm. Follow the white glove turning the tin partway into side light. A paper seal spans the lid seam intact. The thumb stops halfway along it. Hold the uninterrupted strip for at least one second without lifting the lid.|Tin scrapes on wood, then plain lapping water.
S67|Locked eye-level view over the blonde's shoulder. The teal-haired woman offers an empty black palm to the left as she asks a short question. The blonde waits, looks down and retracts her hand under the blanket.|A soft blanket rustle.
S68|Locked, slightly wider overhead insert. First tin on the right. A matching second tin inches out from the left blanket edge in two pushes. The white glove withdraws to reveal the second unbroken seal. Hold both tins together for the final twenty-six frames.|Tin brushes wool then touches wood more softly. Quiet afterwards.
S69|Close two-shot, both tins at the bottom. A black fingertip nudges the crooked one half a finger width into alignment. Tilt up to the blonde's shoulders shaking twice as she buries her forehead against her companion's right shoulder. It dips slightly.|Tin corners tick, restrained laughter leaks through the nose.
S70|Continuous frontal two-shot. Keep the teal-haired woman central, easing back half a body width. The blonde notices the lowered right shoulder, lifts her chin to release it and rises wrapped in the blanket. Follow the full route behind the chair backs to screen right. She settles lightly on the left shoulder. Her companion tips her head toward her.|Laughter breaks for one breath, a chair creaks, the laugh resumes on the other side.
S71|Low wide view from inside the fountain pool. Tilt up from clear empty stone bottom to the two chairs, hedge and anglers. The blonde at left points at the empty pool and turns to speak. Standing before her chair with the blue rod, the teal-haired woman scans the bottom and nods.|Fountain streams falling into the pool.
S72|Chest-height frontal medium shot. Hold as the teal-haired angler's lower lids curve slightly. She casts and seats the blue rod in its rest. Follow the line right across bright water. The rod tip rebounds and a small patch of hedge twitches against the wind.|A reel tick, float touching water, a very faint wooden knock beyond.
S73|Fixed overhead close shot behind the hedge, cropped below elbows. A guard tips the bucket toward the pool. A maid presses both hands on the opposite rim. Both bass slip back inside with a small paper tag still on each tail. Keep every face out of view.|Water sloshes in wood, a palm muffles a metal fitting.
S74|Low oblique insert fixed on the original left chair position. The seated teal-haired woman's right glove abruptly pulls the open chair diagonally right across the paving to her own knees. The blonde is still sitting down into air.|Repeat the short gust a third time, ending on chair feet scraping stone.
S75|Eye-level medium wide two-shot. Ease back to include wingtips and soles. A downbeat of wings arrests the blonde at seat height. She slowly crosses her legs in midair and raises her chin right as she speaks. Her companion looks only at the vacant chair.|A strong downbeat of wings, then steady hovering.
S76|Low medium shot from the side of the empty chair. Tilt from the teal-haired woman's eyes to her heels as she leans back and places one foot then the other on the seat. The second heel loads the cloth after her short reply.|The second heel taps canvas after the reply.
S77|Locked frontal wide two-shot. Hold for two full fountain cycles. Left, the blonde hovers with a bright gap below her shoes and chin high. On the second cycle her crossed foot slips slightly lower. Right, her companion rests motionless with both black shoes on the extra chair. The fountain stays centered.|Only the fountain for both beats.
S78|Eye-level medium close shot with wing roots and face together. The blonde's wings speed up. She tries to raise her knees, breathes, then asks a question through a fixed smile. Follow her slight descent at the end and stop.|Wingbeats quicken around a short intake of breath.
S79|Locked close shot, both shoe tips softly visible below. The teal-haired woman glances at the empty water and looks left again. After replying she smiles with her eyes alone, lips still. Hold on her.|Quiet, steady water under the pause.
S80|Slightly high extreme close-up behind the hedge. Start on two fins, rack to one wet paper corner. The maid frees two fingers, lifts the nearest corner, flattens a crease and changes grip. Stop at a taut little triangle before any tear.|Fountain muffled by leaves, a nail lightly scraping wet paper.
S81|Backlit 100 mm extreme close-up. Move slightly with the lifted corner. Paper separates halfway and stops, half attached to the fin, half held by two fingers. Keep the water bead below bright.|Reuse only the first half of the opening paper rip, louder than the fountain.
S82|Hold the same macro angle on the half-peeled tag. At an unseen shout the hand jolts. The attached corner trembles twice and freezes without tearing. Stay off the speaker and cut hard to black after frame seventy-one. Four black frames end the film.|Leave room for the offscreen dub. All sound cuts on the last syllable before black.
"""


def cue_sheet(story, supplied):
    shots = {s["id"]: s for s in story["shots"]}
    source = story["speech"]
    tv.require([s["shot"] for s in source] == list(READ), "v004 起音镜号或顺序有变")
    if supplied is None:
        supplied = [[shots[sid]["start"] + f for f in span] for sid, span in READ.items()]
    elif isinstance(supplied, dict):
        supplied = supplied.get("dub")
    tv.require(isinstance(supplied, list) and len(supplied) == len(source), "请提供完整的 27 句后配起止格")
    cues = []
    for s, row in zip(source, supplied, strict=True):
        shot = shots[s["shot"]]
        if isinstance(row, dict):
            for k in ("shot", "tag", "speaker", "text"):
                tv.require(k not in row or row[k] == s[k], f"{s['shot']} 后配 {k} 与原稿不符")
            row = row.get("frames")
        tv.require(isinstance(row, list) and len(row) == 2 and all(type(f) is int for f in row)
                   and shot["start"] <= row[0] < shot["end"] and row[0] < row[1] <= story["frames"],
                   f"{s['shot']} 需用全片整数帧 [in,out)，起音限本镜，收音可跨镜")
        cues.append(dict(s, frames=row))
    return cues


def references(shot, number, assets):
    """按镜选择实际需要看的局部。refs 供作画查阅，不能当作已核准的 first。"""
    refs = shot["refs"]
    ids = shot["assets"]
    groups = {"character": "identity", "scene": "space", "prop": "action"}
    for kind, role in groups.items():
        selected = [assets[key] for key in ids if assets[key]["kind"] == kind]
        if not selected:
            continue
        parts = []
        for a in selected:
            prefix = shot["id"] + " "
            use = next((part[len(prefix):] for part in re.split(r"、(?=S\d\d )", a["usage"]) if part.startswith(prefix)), "")
            parts.append(a["id"].split("·")[-1] + "（" + (use or a["scale"]) + "）")
        refs[role] = dict(file=selected[0]["file"], use="核对" + "、".join(parts) + "。",
                          files_by_asset={a["id"]: a["file"] for a in selected})
    # 两位主角分别锁造型。专用图再单列检查当前状态与连续性。
    leads = [key for key in ids if key in ("人物·薇斯纳", "人物·达妮卡")]
    if len(leads) == 2:
        refs["layout"]["file"] = assets[leads[1]]["file"]
        refs["layout"]["use"] += " 以" + leads[1][3:] + "三视图核对比例和朝向。"
    if "道具·潜水镜" in ids:
        refs["state"] = dict(file=assets["道具·潜水镜"]["views"]["穿戴位置"],
                             use="潜镜罩眼，发束贴镜。" if number < 38 else
                                 "出水时镜框翻上前额。" if number == 38 else "潜镜留在额头，发色透过镜片。")
    if number in (27, 28) or 63 <= number <= 70:
        refs["state"] = dict(file=assets[leads[0]]["views"]["揉肩与毛毯"],
                             use="左手按本人右肩。" if number < 63 else "湿发摘镜，核对毛毯、翼根和肩线。")
    if number in (2, 11, 44, 73, 80, 81, 82):
        who = leads[0] if leads else "人物·小女仆"
        use = ("右手小指轻勾，余指收住。" if number in (11, 44) else
               "只取袖口和按桶手位，小女仆双手按住桶沿。" if number == 73 else
               "黑手套左手揭纸，拇指贴食指。" if number == 2 else
               "裸指短甲，捏住湿签一角，纸不扯断。")
        refs["continuity"] = dict(file=assets[who]["views"]["手部局部"] if leads else assets[who]["file"], use=use)
    elif number in (8, 10, 13, 14, 15, 50, 52, 54, 55):
        use = ("网在本人右腰。" if number < 15 else "右腰解扣，经背后递往左腰。" if number == 15 else
               "左腰取网。" if number < 54 else "网扣回本人左腰。")
        refs["continuity"] = dict(file=assets["道具·小抄网"]["views"]["挂扣位置"], use=use)
    elif "道具·格篷与红绳" in ids:
        refs["continuity"] = dict(file=assets["道具·格篷与红绳"]["file"], use="左篷角红绳与独立白流苏分开，穿索看铜环位置。")
    elif number == 51:
        refs["continuity"] = dict(file=assets["道具·伞架"]["file"], use="门边双孔空架，竿尾各入一孔。")
    if "file" not in refs["action"]:
        refs["action"]["file"] = refs.get("state", refs["identity"])["file"]
    if "file" not in refs["layout"]:
        anchor = next(r for r in ("space", "identity", "action") if r in refs)
        refs["layout"]["file"] = refs[anchor]["file"]
    return refs


def build(dub=None):
    story = tv.READ(ROOT / STORY / "plan.json")
    selected = tv.READ(ROOT / ART)
    board = tv.READ(ROOT / STORY / "board.draft.json")
    data = plan.read_plan(ROOT)
    tv.require(selected["production_hash"] == tv.signature(data), "选图已变，请核对 v006")
    assets = {a["id"]: a for a in data["assets"]}
    tv.require(len(assets) == 28 and len(selected["art"]["files"]) == 18, "选图数量与 v006 不一致")
    tv.require((len(story["shots"]), story["fps"], story["frames"], len(story["speech"])) == (82, 24, 3840, 27),
               "v004 镜数、帧率、时长或对白总数有变")
    board.update(
        fps=24, look=LOOK, pilot="S50", pilot_reason="交竿时先共握、再松指，另一手必须持续控索。",
        delivery=dict(canvas=[1920, 810], crop_xywh=[0, 100, 1344, 567],
                      note="原生画布顶部去 100 像素，底部去 101 像素，等比放大。后期另叠画面字。"),
        storyboard=f"{STORY}/plan.json", art=ART,
        dub=cue_sheet(story, dub),
        dub_timing="导入全片排时，核听记录另存。" if dub is not None else "按动作预排，尚未按录音校时。"
    )
    directions = DIRECTIONS.strip().splitlines()
    for n, (s, src, text) in enumerate(zip(board["shots"], story["shots"], directions, strict=True), 1):
        sid, image, sound = text.split("|")
        tv.require(sid == s["id"] == src["id"] == f"S{n:02}", "英文正文与审定分镜次序不一致")
        tv.require(s["assets"] == src["assets"], f"{sid} 入画资产或次序不符")
        refs = references(s, n, assets)
        valid = {f for k in s["assets"] for f in selected["art"]["files_by_asset"][k]}
        for ref in refs.values():
            if "file" in ref:
                tv.require(ref["file"] in valid and ref["file"].startswith("inputs/art/v002/"),
                           f"{sid} 未登记选图 {ref['file']}")
        s.update(
            seed=12180000 + n, refs=refs, lines=[], keys_ok=False,
            description=("Modern 2D cel-shaded TV anime, fine colored outlines, flat shadows, soft painted background. "
                         "Keep action in the central 64:27 safe area, no lettering. " + image),
            soundscape=sound + " No intelligible dialogue or score.",
            sound_note=src["sound"], overlay=src["overlay"], first_prompt=src["first_prompt"],
            edit_span=[src["start"], src["end"]],
        )
    tv.require(sum(bool(s["overlay"]) for s in board["shots"]) == 6, "后期叠字不齐")
    result = plan.inspect(ROOT, "board", board=board)
    tv.require(result["art"]["files_by_asset"] == selected["art"]["files_by_asset"], "选用视图与 v006 不符")
    return board


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dub", type=Path, help="全片后配 JSON，按起音顺序，24 fps 零基 [in,out)")
    parser.add_argument("--check", action="store_true", help="仅校验，不写板")
    args = parser.parse_args()
    old = tv.READ(BOARD) if BOARD.exists() else {}
    supplied = tv.READ(args.dub) if args.dub else None
    if args.dub:
        tv.require(supplied is not None, "缺少后配排时")
    if not args.dub and old and not old.get("dub_timing", "").startswith("按动作预排"):
        supplied = old["dub"]
    board = build(supplied)
    if not args.check:
        # 原画和混音由后续阶段登记。禁止用初始转录无声覆盖后续人工工作。
        existing = old.get("mix") or old.get("animatic_audio") or any(
            s.get("keys_ok") or s.get("guides") or s.get("last") or s.get("animatic")
            for s in old.get("shots", [])
        )
        tv.require(not existing, "工作板已有后续制作数据，须在原板上校时")
        tv.WRITE(BOARD, board)
    print(f"{'内存' if args.check else BOARD.name} · {len(board['shots'])} 镜 · {board['edit_frames']} 格 · "
          f"{len(board['dub'])} 句 · {board['dub_timing']}")


if __name__ == "__main__":
    main()
