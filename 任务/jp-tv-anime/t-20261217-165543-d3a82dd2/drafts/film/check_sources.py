"""Verify old vs. new source files, generation receipts and the audio used in both edits."""
from fractions import Fraction
import json
import subprocess

from expose import C, OLD, ROOT, digest, plan, read


def main():
    def identical(path):
        name = path.relative_to(ROOT)
        current = digest(path)
        assert current == digest(OLD / name), name
        return current

    keep = sorted((ROOT / 'inputs/keys').glob('*.png'))
    media = sorted((ROOT / 'inputs/dialogue').iterdir()) + [ROOT / 'inputs/mix.wav']
    assert len(keep) == 41 and len(media) == 13
    verified = {p.relative_to(ROOT).as_posix(): identical(p) for p in keep + media}
    shots = []
    memory = []
    tags = read(ROOT / 'drafts/film/cuts.json')
    timings = read(ROOT / 'drafts/film/timings.json')
    assert set(tags) == {x[3] for x in timings if len(x) > 3}
    for tag in tags:
        _, _, spec = plan(tag)
        old = read(OLD / f'inputs/h3/{tag}.json')
        new = read(ROOT / f'inputs/h3/{tag}.json')
        assert all(new[k] == v for k, v in spec.items() if k != 'reserve_gib'), tag
        for take, where, width, height, steps in [(old, OLD, 864, 480, 6), (new, ROOT, 1344, 768, 20)]:
            path = where / 'inputs/h3' / (tag+'.mp4')
            assert digest(path) == take['sha256'] and take['steps'] == steps, tag
            stream, = json.loads(subprocess.check_output([
                'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
                '-show_streams', '-of', 'json', str(path)]))['streams']
            assert (stream['width'], stream['height'], int(stream['nb_read_frames']),
                    Fraction(stream['avg_frame_rate'])) == (width, height, spec['frames'], 24), tag
        reused = 'reuse' in new
        if reused:
            assert tag == 'scold' and new['sha256'] == digest(C / 'C.mp4')
            assert read(C / 'C.json')['graph'] == new['graph']
            perf = read(C.parent / 'results/mem-C.json')
        else:
            perf = read(ROOT / f'results/mem-{tag}.json')
            memory.append(perf)
        assert perf['exit'] == 0
        shots.append(dict(tag=tag, reused=reused, frames=spec['frames'], seed=spec['seed'],
                          old_sha256=old['sha256'], new_sha256=new['sha256'],
                          prior_job_s=old['elapsed_seconds'], c_trial_or_job_s=perf['elapsed_s'],
                          gpu_MiB=perf['max_gpu'], ram_MiB=perf['max_ram']))
    assert len(shots) == 14 and len(memory) == 13
    summary = dict(device=memory[0]['name'], new_jobs=len(memory), reused=len(shots)-len(memory),
                   new_job_seconds=round(sum(m['elapsed_s'] for m in memory), 2),
                   sampled_gpu_MiB=max(m['max_gpu'] for m in memory),
                   sampled_ram_MiB=max(m['max_ram'] for m in memory),
                   min_commit_free_MiB=min(m['min_commit_free'] for m in memory))
    data = dict(old=OLD.name, new=ROOT.name, identical=verified, shots=shots, summary=summary)
    (ROOT / 'results/source-check.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(summary)


if __name__ == '__main__':
    main()
