"""Find the videos of a recording folder: MP4 files and FreeMoCap's MJPEG MKV files."""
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
