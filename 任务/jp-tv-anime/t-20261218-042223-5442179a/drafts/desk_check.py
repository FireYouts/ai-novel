"""Measure S02/S06 control geometry. Does not judge pose quality or mark a take as accepted."""
from pathlib import Path
from math import dist
import json

from desk import pose


def check(shot, stop, rows):
    if len(rows) != {2: 84, 6: 108}[shot]:
        raise ValueError(f'S{shot:02}: wrong frame count')
    for frame, row in enumerate(rows):
        if row != pose(shot, frame):
            raise ValueError(f'S{shot:02} F{frame}: preview joint data is stale')
    lengths = {}
    for finger in ('thumb', 'index', 'middle', 'ring', 'little'):
        positions = [row['joints'][finger] for row in rows]
        lengths[finger] = [
            [dist(points[i], points[i+1]) for points in positions]
            for i in range(3)
        ]
    spread = max(max(segment)-min(segment)
                 for finger in lengths.values() for segment in finger)
    boat_centers = [(row['x'],row['y']) for row in rows]
    travel = [dist(a,b)*2 for a,b in zip(boat_centers,boat_centers[1:])]
    gaps = {str(frame):round(dist(rows[frame]['joints']['index'][-1],
                                  rows[frame]['joints']['thumb'][-1]),3)
            for frame in range(stop-2,stop+13)}
    if spread > .003 or max(travel[stop:]) > .001 or travel[stop-1] == 0:
        raise ValueError('Check projected phalanx length, stop and release.')
    if not gaps[str(stop)] < gaps[str(stop+6)] < gaps[str(stop+9)]:
        raise ValueError('Thumb and index do not separate after the stop.')
    return {
        'frames': len(rows),
        'projected_bone_max_length_range_design_px': round(spread,6),
        'index_thumb_tip_center_gaps_design_px': gaps,
        'boat_peak_speed_2048_px_per_frame': round(max(travel),3),
        'boat_stop_frame_local': stop,
        'boat_peak_drift_after_stop_2048_px': round(max(travel[stop:]),3),
    }


if __name__ == '__main__':
    out = Path(__file__).resolve().parents[1] / 'revisions/desk'
    stored = json.loads((out/'joints.json').read_text(encoding='utf8'))
    report = {
        'scope':'2-D control points at 1024x576. Tip centers are not contour contact points. '
                'Length differences include rounding to .001 px. No automatic anatomical verdict.',
        'S02':check(2,48,stored['S02']),
        'S06':check(6,60,stored['S06']),
    }
    (out/'check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
