"""Use the existing original character voice, with no music or ambience, for all three models."""
from pathlib import Path
import hashlib, json, wave

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT.parent / "t-20261217-051727-bdc02b02/inputs/audio"
REF = ROOT/"inputs/reference.wav"
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    source = AUDIO/"breath-dialogue.wav"
    start, stop = 2.60, 6.60
    with wave.open(str(source),"rb") as original:
        sr=original.getframerate()
        assert sr==48000 and original.getnchannels()==1 and original.getsampwidth()==2
        original.setpos(round(sr*start))
        data=original.readframes(round(sr*(stop-start)))
    if not REF.exists():
        with wave.open(str(REF),"wb") as target:
            target.setparams((1,2,sr,0,"NONE","not compressed"))
            target.writeframes(data)
    with wave.open(str(REF),"rb") as target:
        assert target.readframes(target.getnframes())==data
    info=dict(source=source.relative_to(ROOT.parent).as_posix(),source_sha256=digest(source),
              sample_rate=sr, start=start,stop=stop,sha256=digest(REF),source_type="synthetic",
              note="Single dry take from the film. Same Mandarin sentence for both reference and targets. No tuning or training.")
    (ROOT/"inputs/reference.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8")
    print(info)
if __name__=="__main__":
    main()
