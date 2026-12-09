from pathlib import Path
import tempfile
import unittest

from freemocap_blender_addon.utilities.video_files import video_paths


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


if __name__ == '__main__':
    unittest.main()
