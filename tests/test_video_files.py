import json
from pathlib import Path
import tempfile
import unittest

from freemocap_blender_addon.utilities.video_files import (
    capture_camera_video, plane_videos, take_cameras, video_paths)


class VideoFilesTests(unittest.TestCase):
    def folder(self, *names):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        for name in names:
            (folder / name).write_bytes(b'opaque fixture')
        (folder / 'timestamps').mkdir()
        return folder

    def names(self, folder):
        return [path.name for path in video_paths(folder)]

    def test_only_mkv(self):
        folder = self.folder('rec.cam2.annotated.mkv', 'rec.cam2.annotated.csv',
                             'rec.cam1.annotated.mkv', 'rec.cam1.annotated.csv',
                             '.rec.cam3.annotated.partial.mkv', '.rec.cam3.annotated.partial.csv')
        self.assertEqual(self.names(folder), ['rec.cam1.annotated.mkv', 'rec.cam2.annotated.mkv'])

    def test_only_mp4(self):
        folder = self.folder('cam_1.mp4', 'cam_0.MP4', 'cam_0.csv', '.cam_2.partial.mp4')
        self.assertEqual(self.names(folder), ['cam_0.MP4', 'cam_1.mp4'])

    def test_both_keeps_the_mkv_of_a_stem(self):
        folder = self.folder('cam_0.mp4', 'cam_0.mkv', 'cam_0.csv', 'cam_1.mp4', 'cam_2.MKV',
                             '.cam_3.partial.mkv')
        self.assertEqual(self.names(folder), ['cam_0.mkv', 'cam_1.mp4', 'cam_2.MKV'])


class TakeManifestTests(unittest.TestCase):
    """Synthetic take folders of skellyspecs recording-files SPEC.md sections 4, 5 and 18.2."""

    def take(self, *files, manifest=True):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        for name in ('synchronized_videos/rec.aaa111.mkv', 'synchronized_videos/rec.aaa111.csv',
                     'synchronized_videos/rec.bbb222.mkv', 'synchronized_videos/rec.bbb222.csv') + files:
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(b'opaque fixture')
        if manifest is True:
            # Written in reverse order: the reader orders the cameras by `group_position`.
            manifest = {'skellyspecs': 'recording_manifest', 'recording_name': 'rec', 'cameras': [
                {'camera_key': 'bbb222ffff', 'camera_label': 'bbb222', 'group_position': 1,
                 'video': 'synchronized_videos/rec.bbb222.mkv', 'timing': 'synchronized_videos/rec.bbb222.csv',
                 'calibration_camera': None},
                {'camera_key': 'aaa111ffff', 'camera_label': 'aaa111', 'group_position': 0,
                 'video': 'synchronized_videos/rec.aaa111.mkv', 'timing': 'synchronized_videos/rec.aaa111.csv',
                 'calibration_camera': None}], 'files': []}
        if isinstance(manifest, dict):
            manifest = json.dumps(manifest)
        if manifest:
            (folder / 'recording_manifest.json').write_text(manifest, encoding='utf-8')
        return folder

    def names(self, paths):
        return [path.relative_to(self.folder).as_posix() for path in paths]

    def planes(self, folder, run_id=0):
        self.folder = folder
        return self.names(plane_videos(folder, run_id))

    def test_annotated_run_0(self):
        folder = self.take('annotated_videos/rec.aaa111.annotated.mkv', 'annotated_videos/rec.bbb222.annotated.mkv',
                           'annotated_videos/run-2/rec.aaa111.annotated.run-2.mkv')
        self.assertEqual(self.planes(folder), ['annotated_videos/rec.aaa111.annotated.mkv',
                                               'annotated_videos/rec.bbb222.annotated.mkv'])

    def test_annotated_run_2(self):
        folder = self.take('annotated_videos/rec.aaa111.annotated.mkv', 'annotated_videos/rec.bbb222.annotated.mkv',
                           'annotated_videos/run-2/rec.aaa111.annotated.run-2.mkv',
                           'annotated_videos/run-2/rec.bbb222.annotated.run-2.mkv',
                           'annotated_videos/run-2/.rec.bbb222.annotated.run-2.partial.mkv')
        self.assertEqual(self.planes(folder, 2), ['annotated_videos/run-2/rec.aaa111.annotated.run-2.mkv',
                                                  'annotated_videos/run-2/rec.bbb222.annotated.run-2.mkv'])

    def test_no_annotated_videos_gives_the_camera_files(self):
        folder = self.take('synchronized_videos/unrelated.mp4', 'annotated_videos/run-1/rec.aaa111.annotated.run-1.mkv')
        expected = ['synchronized_videos/rec.aaa111.mkv', 'synchronized_videos/rec.bbb222.mkv']
        self.assertEqual(self.planes(folder), expected)
        self.assertEqual(self.planes(folder, 3), expected)  # run 3 has none; run 1 is not run 3

    def test_capture_cameras_link_by_key_then_label(self):
        folder = self.take()
        cameras = take_cameras(folder)
        self.folder = folder
        self.assertEqual(self.names([capture_camera_video(folder, {'id': 'x', 'camera_key': 'bbb222ffff'}, cameras),
                                     capture_camera_video(folder, {'id': 'aaa111', 'camera_key': None}, cameras),
                                     capture_camera_video(folder, {'id': 'aaa111'}, cameras)]),
                         ['synchronized_videos/rec.bbb222.mkv'] + ['synchronized_videos/rec.aaa111.mkv'] * 2)
        self.assertIsNone(capture_camera_video(folder, {'id': 'aaa111', 'camera_key': 'other'}, cameras))
        # A run from before camera labels names the camera by its file name.
        self.assertEqual(capture_camera_video(folder, {'id': 'rec.bbb222.mkv'}, cameras),
                         folder / 'synchronized_videos' / 'rec.bbb222.mkv')

    def test_no_manifest_keeps_the_folder_listing(self):
        folder = self.take('synchronized_videos/cam_0.mp4', 'annotated_videos/cam_0.annotated.mp4', manifest=False)
        self.assertIsNone(take_cameras(folder))
        self.assertEqual(self.planes(folder), ['annotated_videos/cam_0.annotated.mp4'])
        (folder / 'annotated_videos' / 'cam_0.annotated.mp4').unlink()
        self.assertEqual(self.planes(folder), ['synchronized_videos/cam_0.mp4', 'synchronized_videos/rec.aaa111.mkv',
                                               'synchronized_videos/rec.bbb222.mkv'])
        self.assertEqual(capture_camera_video(folder, {'id': 'cam_0.mp4'}), folder / 'synchronized_videos' / 'cam_0.mp4')
        self.assertIsNone(capture_camera_video(folder, {'id': 'cam_9.mp4'}))

    def test_broken_manifest_keeps_the_folder_listing(self):
        expected = ['synchronized_videos/rec.aaa111.mkv', 'synchronized_videos/rec.bbb222.mkv']
        camera = {'camera_key': 'k', 'camera_label': 'l', 'group_position': 0}
        for manifest in ('{not json', '[]', {'skellyspecs': 'other'},
                         {'skellyspecs': 'recording_manifest', 'recording_name': 'rec', 'cameras': None},
                         {'skellyspecs': 'recording_manifest', 'recording_name': 'rec', 'cameras': [camera]},
                         {'skellyspecs': 'recording_manifest', 'recording_name': 'rec',
                          'cameras': [dict(camera, video='../outside.mkv')]}):
            with self.subTest(manifest=manifest):
                folder = self.take(manifest=manifest)
                self.assertIsNone(take_cameras(folder))
                self.assertEqual(self.planes(folder), expected)


if __name__ == '__main__':
    unittest.main()
