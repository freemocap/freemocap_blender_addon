"""Find the videos of a recording folder: MP4 files and FreeMoCap's MJPEG MKV files.

A FreeMoCap take lists its cameras in `recording_manifest.json` (skellyspecs recording-files
SPEC.md section 5). Older recordings and imported videos have no manifest; their folders are listed.
"""
import json
from pathlib import Path

VIDEO_SUFFIXES = ('.mp4', '.mkv')


def video_paths(folder):
    """Return the visible .mp4 and .mkv files of `folder`, sorted, one for each file stem.

    Timing .csv files and hidden partial files (names that start with a dot) are not videos.
    """
    found = {}
    for path in sorted(Path(folder).iterdir()):
        if not path.is_file() or path.name.startswith('.') or path.suffix.lower() not in VIDEO_SUFFIXES:
            continue
        # FreeMoCap writes the camera MKV; an MP4 with the same stem is an older or converted copy.
        if path.stem not in found or path.suffix.lower() == '.mkv':
            found[path.stem] = path
    return sorted(found.values())


def take_cameras(folder, run_id=0):
    """The cameras of the take manifest of `folder` in `group_position` order, or None.

    Each item has `camera_key`, `camera_label`, `video` (its camera file) and `annotated` (the
    path of its annotated video of run `run_id`, SPEC.md section 18.2; the file can be absent).
    None means no take: the manifest is absent, unreadable, of another format or broken.
    """
    folder = Path(folder)
    try:
        manifest = json.loads((folder / 'recording_manifest.json').read_text(encoding='utf-8'))
        # `skellyfileformat` is the old in-file name of the format field; skellycam reads both.
        if 'recording_manifest' not in (manifest.get('skellyspecs'), manifest.get('skellyfileformat')):
            return None
        rec, run_id = manifest['recording_name'], int(run_id)
        cameras = []
        for item in sorted(manifest['cameras'], key=lambda camera: camera['group_position']):
            name = '{}.{}.annotated'.format(rec, item['camera_label'])
            annotated = (folder / 'annotated_videos' / (name + '.mkv') if run_id == 0 else
                         folder / 'annotated_videos' / 'run-{}'.format(run_id) / '{}.run-{}.mkv'.format(name, run_id))
            camera = dict(camera_key=item['camera_key'], camera_label=item['camera_label'],
                          video=folder / item['video'], annotated=annotated)
            # A manifest path must stay in the take folder.
            for path in (camera['video'], annotated):
                path.resolve().relative_to(folder.resolve())
            cameras.append(camera)
        return cameras
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def plane_videos(folder, run_id=0):
    """The videos of the video planes of the recording in `folder`.

    A take gives the annotated videos of run `run_id`, else its camera files. A recording with
    no take manifest gives the videos of `annotated_videos/`, else of `synchronized_videos/`.
    """
    folder = Path(folder)
    cameras = take_cameras(folder, run_id)
    if cameras is not None:
        return ([c['annotated'] for c in cameras if c['annotated'].is_file()] or
                [c['video'] for c in cameras if c['video'].is_file()])
    folders = [folder / n for n in ('annotated_videos', 'synchronized_videos') if (folder / n).is_dir()]
    return next((found for found in map(video_paths, folders) if found), [])


def capture_camera_video(folder, camera, cameras=None):
    """The camera file of the calibrated `camera` (an item of the run's `camera_geometry`), or None.

    `cameras` is `take_cameras(folder)`. A take links a camera by `camera_key` (SPEC.md section
    15), or by `camera_label` when the calibration has no key. Otherwise, as for an older recording,
    the camera `id` is the file name in `synchronized_videos/`.
    """
    key = camera.get('camera_key')
    path = next((c['video'] for c in cameras or ()
                 if (c['camera_key'] == key if key else c['camera_label'] == camera['id'])), None)
    path = path or Path(folder) / 'synchronized_videos' / Path(camera['id']).name
    return path if path.is_file() else None
