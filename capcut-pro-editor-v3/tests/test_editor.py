import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import capcut_editor as editor
from scripts.export_python import export


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        editor.bootstrap(no_install=True)
        try:
            cls.ffmpeg = editor.ffmpeg_executable()
        except RuntimeError:
            raise unittest.SkipTest('FFmpeg required for synthetic integration fixtures')
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.media = cls.root / 'Tư liệu gốc'
        cls.media.mkdir()
        cls.cache = cls.root / 'assets'
        cls.cache.mkdir()
        cls.drafts = cls.root / 'drafts'
        cls.drafts.mkdir()
        command = [cls.ffmpeg, '-hide_banner', '-loglevel', 'error', '-y']
        subprocess.run(command + ['-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30', '-t', '6',
                                  '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(cls.media/'Cảnh 01.MP4')], check=True)
        for name, length in [('voice.wav', '2'), ('bgm.wav', '0.7')]:
            subprocess.run(command + ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000', '-t', length,
                                      str(cls.media / name)], check=True)
        from PIL import Image
        Image.new('RGBA', (320, 180), (255, 120, 40, 180)).save(cls.media / 'logo.png')
        cls.plan = dict(version=3, media_dir=str(cls.media), genre='corporate', ratio='16:9', fps=30,
                        clips=[dict(file='cảnh 01.mp4', source_in=0, duration=2, transition='叠化'),
                               dict(file='cảnh 01.mp4', source_in=2, duration=2, transition='White_Flash'),
                               dict(file='cảnh 01.mp4', source_in=4, duration=2, effects=[dict(name='噪点', params=[6])])],
                        texts=[dict(start=0.1, duration=1.8, title='CFT VINA COPPER', subtitle='Dấu ấn Việt Nam')],
                        overlays=[dict(file='logo.png', start=4.0, duration=1.5, scale=0.3)],
                        voice='voice.wav', voice_start=1.0, music='bgm.wav',
                        subtitles=[dict(start=1, duration=1.0, text='Chất lượng từ sự tận tâm')])

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_all_presets_and_ratios_write_real_capcut_drafts(self):
        for genre in editor.PRESETS:
            for ratio, size in [('16:9', (1920, 1080)), ('9:16', (1080, 1920)), ('1:1', (1080, 1080))]:
                with self.subTest(genre=genre, ratio=ratio):
                    plan = copy.deepcopy(self.__class__.plan)
                    plan.update(genre=genre, ratio=ratio)
                    plan, _ = editor.validate_plan(plan, self.root)
                    draft, applied = editor.create_draft(plan, self.drafts, genre+'_'+ratio.replace(':','_'), self.cache)
                    data = json.loads((draft/'draft_content.json').read_text())
                    self.assertEqual(data['duration'], 6_000_000)
                    self.assertEqual((data['canvas_config']['width'], data['canvas_config']['height']), size)
                    footage = next(t for t in data['tracks'] if t['name'] == 'Footage')['segments']
                    self.assertEqual([s['target_timerange']['start'] for s in footage], [0, 2_000_000, 4_000_000])
                    self.assertTrue(all(s['speed'] == 1.0 for s in footage))
                    self.assertEqual(applied['transitions'], 2)
                    self.assertEqual(applied['filters'], 1)
                    self.assertEqual(applied['scene_effects'], 1)
                    self.assertEqual(len(data['materials']['transitions']), 2)
                    self.assertTrue(data['materials']['material_animations'])
                    tracks = {t['name']: t for t in data['tracks']}
                    self.assertEqual(len(tracks['Titles']['segments']), 1)
                    self.assertEqual(len(tracks['Captions']['segments']), 1)
                    self.assertEqual(len(tracks['Music']['segments']), 9)
                    # Gain must be continuous at every loop boundary, even mid-speech/ramp.
                    gains = [s['common_keyframes'][0]['keyframe_list'] for s in tracks['Music']['segments']]
                    for left, right in zip(gains, gains[1:]):
                        self.assertAlmostEqual(left[-1]['values'][0], right[0]['values'][0])

    def test_invalid_plan_cannot_create_draft(self):
        cases = [lambda p: p['clips'][0].update(duration=20), lambda p: p['clips'][0].update(source_in=-1),
                 lambda p: p['clips'][0].update(duration=float('nan')), lambda p: p.update(fps=60),
                 lambda p: p.update(ratio='2:1'), lambda p: p['texts'][0].update(duration=20),
                 lambda p: p['clips'][0].update(file='missing.mp4'), lambda p: p.update(voice_start=5)]
        for mutate in cases:
            plan = copy.deepcopy(self.__class__.plan)
            mutate(plan)
            with self.assertRaises((ValueError, FileNotFoundError)):
                editor.validate_plan(plan, self.root)

    def test_overlapping_titles_rejected(self):
        plan = copy.deepcopy(self.__class__.plan)
        plan['texts'].append(dict(start=0.3, duration=1, title='Overlap'))
        with self.assertRaisesRegex(ValueError, 'chồng'):
            editor.validate_plan(plan, self.root)

    def test_unicode_case_lookup(self):
        value = unicodedata.normalize('NFD', 'cảnh 01.mp4')
        self.assertEqual(editor.resolve_media(self.media, value).name, 'Cảnh 01.MP4')

    def test_auto_never_repeats_to_fill_missing_duration(self):
        plan = editor.auto_plan(self.media, 'social', 60, '9:16', 'Demo')
        validated, _ = editor.validate_plan(plan, self.root)
        intervals = [(c['source_in'], c['source_in']+c['duration']) for c in validated['clips']]
        self.assertLess(validated['duration'], 6)
        for left, right in zip(intervals, intervals[1:]):
            self.assertLessEqual(left[1], right[0] + 1e-6)

    def test_existing_draft_not_overwritten(self):
        target = self.drafts / 'existing'
        target.mkdir()
        (target/'keep.txt').write_text('original')
        plan, _ = editor.validate_plan(copy.deepcopy(self.__class__.plan), self.root)
        with self.assertRaises(FileExistsError):
            editor.create_draft(plan, self.drafts, 'existing', self.cache)
        self.assertEqual((target/'keep.txt').read_text(), 'original')

    def test_broken_title_fails_before_writing_draft(self):
        plan, _ = editor.validate_plan(copy.deepcopy(self.__class__.plan), self.root)
        plan['texts'][0]['title'] = 'Quá nhiều chữ ' * 30
        with self.assertRaises(ValueError):
            editor.create_draft(plan, self.drafts, 'bad-title', self.cache)
        self.assertFalse((self.drafts/'bad-title').exists())

    def test_duck_merges_and_clamps(self):
        points = editor.duck_envelope(5, [(-1, 1), (1.2, 2), (4, 10)])
        self.assertTrue(all(0 <= t <= 5 for t, _ in points))
        self.assertEqual(points[0], (0.0, 0.12))
        self.assertEqual(points[-1], (5, 0.12))
        self.assertEqual(editor.volume_at(points, 1.1), 0.12)

    def test_lut_renders_media_without_altering_source(self):
        import hashlib
        path = self.media/'Cảnh 01.MP4'
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        cube = self.media/'grade.cube'
        cube.write_text('LUT_3D_SIZE 2\n' + '\n'.join(f'{r} {g} {b}' for b in (0,1) for g in (0,1) for r in (0,1)))
        output, start = editor.bake_lut(path, 1, 1, cube, self.cache)
        self.assertEqual(start, 0)
        self.assertAlmostEqual(editor.media_info(output)['duration'], 1, places=2)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
        self.assertEqual(editor.bake_lut(path, 1, 1, cube, self.cache)[0], output)

    def test_included_luts_import_into_capcut_without_double_grade(self):
        for lut in (ROOT/'luts').glob('*.cube'):
            plan = dict(media_dir=str(self.media), genre='cinematic', ratio='16:9',
                        clips=[dict(file='Cảnh 01.MP4', source_in=0, duration=1)], lut=str(lut))
            plan, _ = editor.validate_plan(plan, self.root)
            draft, applied = editor.create_draft(plan, self.drafts, lut.stem, self.cache)
            self.assertEqual(applied['lut_clips'], 1)
            self.assertEqual(applied['filters'], 0)
            data = json.loads((draft/'draft_content.json').read_text())
            video = next(t for t in data['tracks'] if t['name']=='Footage')['segments'][0]
            self.assertEqual(video['source_timerange']['start'], 0)
            self.assertEqual(data['duration'], 1_000_000)

    def test_native_framed_overlay_has_alpha_and_imports(self):
        from PIL import Image
        path = editor.frame_image(self.media/'logo.png', self.cache, 'logo')
        with Image.open(path) as image:
            self.assertEqual(image.mode, 'RGBA')
            self.assertEqual(image.getchannel('A').getextrema()[0], 0)
        plan = copy.deepcopy(self.__class__.plan)
        plan['overlays'][0]['frame']='logo'
        plan, _ = editor.validate_plan(plan, self.root)
        draft, _ = editor.create_draft(plan, self.drafts, 'framed', self.cache)
        data = json.loads((draft/'draft_content.json').read_text())
        self.assertTrue(any(v.get('path') == path for v in data['materials']['videos']))

    def test_export_embeds_plan_and_runs_dry_run(self):
        plan_file = self.root/'plan.json'
        plan_file.write_text(json.dumps(self.__class__.plan, ensure_ascii=False), encoding='utf-8')
        script = export(plan_file, self.root/'run_my_video.py')
        result = subprocess.run([sys.executable, str(script), '--dry-run', '--no-install'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('3 clips', result.stdout)

    def test_scene_detector_finds_synthetic_cut(self):
        try:
            import scenedetect
        except ImportError:
            self.skipTest('optional PySceneDetect not installed')
        video = self.root/'cut.mp4'
        subprocess.run([self.ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                        '-f','lavfi','-i','color=black:s=160x90:r=30:d=1',
                        '-f','lavfi','-i','color=white:s=160x90:r=30:d=1',
                        '-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map','[v]',str(video)],check=True)
        ranges = editor.detect_ranges(video)
        self.assertEqual(len(ranges), 2)
        self.assertAlmostEqual(ranges[0][1], 1.0, places=2)


class PatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        editor.bootstrap(no_install=True)
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.media = cls.root / 'media'
        cls.media.mkdir()
        cls.cache = cls.root / 'cache'
        cls.cache.mkdir()
        cls.drafts = cls.root / 'drafts'
        cls.drafts.mkdir()
        from PIL import Image
        import wave
        Image.new('RGB', (1920, 1080), (40, 80, 120)).save(cls.media / 'clip.png')
        Image.new('RGBA', (320, 180), (255, 120, 40, 255)).save(cls.media / 'logo.png')
        with wave.open(str(cls.media / 'bgm.wav'), 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(48000)
            wav.writeframes(b'\x00\x00' * 48000)
        (cls.media / 'grade.cube').write_text(
            'LUT_3D_SIZE 2\n' + '\n'.join(f'{r} {g} {b}' for b in (0, 1) for g in (0, 1) for r in (0, 1)),
            encoding='utf-8',
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_frame_image_uses_cft_blue_25408f(self):
        from PIL import Image
        framed = editor.frame_image(self.media / 'logo.png', self.cache, 'cert')
        with Image.open(framed) as img:
            r, g, b, a = img.getpixel((35, 35))
        self.assertAlmostEqual(r, 37, delta=5)
        self.assertAlmostEqual(g, 64, delta=5)
        self.assertAlmostEqual(b, 143, delta=5)
        self.assertGreater(a, 200)
        overlay_src = (ROOT / 'scripts' / 'motion_overlay.py').read_text(encoding='utf-8')
        self.assertIn('(37, 64, 143, 245)', overlay_src)

    def test_add_text_line_and_letter_spacing(self):
        plan = dict(
            version=3,
            media_dir=str(self.media),
            genre='corporate',
            ratio='16:9',
            fps=30,
            clips=[dict(file='clip.png', source_in=0, duration=2.0)],
            texts=[dict(start=0.0, duration=2.0, title='Dòng một\nDòng hai',
                        subtitle='Phụ đề test', line_spacing=10, letter_spacing=3)],
        )
        plan, _ = editor.validate_plan(plan, self.root)
        draft, _ = editor.create_draft(plan, self.drafts, 'patch_spacing', self.cache)
        data = json.loads((draft / 'draft_content.json').read_text(encoding='utf-8'))
        text_mats = data['materials']['texts']
        self.assertEqual(len(text_mats), 2)
        for mat in text_mats:
            self.assertAlmostEqual(mat['line_spacing'], 0.02 + 0.05 * 10, places=4)
            self.assertAlmostEqual(mat['letter_spacing'], 0.05 * 3, places=4)

    def test_overlay_remotion_fallback_uses_pillow_frame_and_fade(self):
        from unittest import mock
        plan = dict(
            version=3,
            media_dir=str(self.media),
            genre='corporate',
            ratio='16:9',
            fps=30,
            clips=[dict(file='clip.png', source_in=0, duration=2.0)],
            overlays=[dict(file='logo.png', start=0.2, duration=1.5, mode='remotion', frame='cert')],
            strict_overlays=False,
        )
        plan, _ = editor.validate_plan(plan, self.root)
        editor.WARNINGS.clear()
        with mock.patch('scripts.motion_overlay.render_overlay', side_effect=RuntimeError('No Node')):
            draft, applied = editor.create_draft(plan, self.drafts, 'patch_fallback', self.cache)
        self.assertEqual(applied['motion_overlays'], 0)
        self.assertTrue(any('Pillow' in w for w in editor.WARNINGS))
        data = json.loads((draft / 'draft_content.json').read_text(encoding='utf-8'))
        self.assertTrue(any('framed_' in Path(v['path']).name for v in data['materials']['videos']))
        overlay_seg = next(t for t in data['tracks'] if t['name'] == 'Overlay 1')['segments'][0]
        self.assertTrue(overlay_seg['extra_material_refs'])

    def test_auto_ducking_for_clip_with_volume_positive(self):
        from unittest import mock
        plan = dict(
            version=3,
            media_dir=str(self.media),
            genre='corporate',
            ratio='16:9',
            fps=30,
            source_volume=0.0,
            clips=[
                dict(file='clip.png', source_in=0, duration=2.0, volume=0.0),
                dict(file='clip.png', source_in=0, duration=2.0, volume=1.0),
            ],
            voice=None,
            music='bgm.wav',
            music_volume=0.35,
            music_duck_volume=0.12,
        )
        plan, _ = editor.validate_plan(plan, self.root)
        real_media_info = editor.media_info
        real_video_segment = editor.cc.VideoSegment

        def fake_media_info(p):
            info = real_media_info(p)
            if Path(p).name == 'clip.png':
                return dict(width=info['width'], height=info['height'], duration=10.0, image=False)
            return info

        def fake_video_segment(path, target_timerange, **kwargs):
            # VideoMaterial on PNG has image duration, so drop source_timerange when instantiating pycapcut segment.
            kwargs['source_timerange'] = None
            return real_video_segment(path, target_timerange, **kwargs)

        with mock.patch.object(editor, 'media_info', side_effect=fake_media_info), \
             mock.patch.object(editor.cc, 'VideoSegment', side_effect=fake_video_segment):
            draft, _ = editor.create_draft(plan, self.drafts, 'patch_duck', self.cache)
        data = json.loads((draft / 'draft_content.json').read_text(encoding='utf-8'))
        music_segs = next(t for t in data['tracks'] if t['name'] == 'Music')['segments']
        all_kfs = [kf for seg in music_segs for kf in seg['common_keyframes'][0]['keyframe_list']]
        # Segment 1 (0..2s) has normal volume 0.35; segment 3 (2..3s) ducks to 0.12
        self.assertTrue(any(abs(kf['values'][0] - 0.12) < 1e-6 for kf in all_kfs))
        self.assertTrue(any(abs(kf['values'][0] - 0.35) < 1e-6 for kf in all_kfs))

    def test_bake_lut_dehaze_filter_and_cache_key(self):
        from unittest import mock
        commands = []

        def fake_run(cmd, cwd=None, check=False, timeout=None):
            commands.append(cmd)
            (Path(cwd) / 'graded.mp4').write_bytes(b'0' * 256)
            return subprocess.CompletedProcess(cmd, 0)

        clip = self.media / 'clip.png'
        cube = self.media / 'grade.cube'
        with tempfile.TemporaryDirectory() as mock_cache_dir:
            mock_cache = Path(mock_cache_dir)
            with mock.patch.object(editor, 'ffmpeg_executable', return_value='ffmpeg'), \
                 mock.patch.object(editor.subprocess, 'run', side_effect=fake_run):
                out_no_dehaze, _ = editor.bake_lut(clip, 0, 1, cube, mock_cache, dehaze=False)
                out_dehaze, _ = editor.bake_lut(clip, 0, 1, cube, mock_cache, dehaze=True)
                out_dehaze_only, _ = editor.bake_lut(clip, 0, 1, None, mock_cache, dehaze=True)
        self.assertNotEqual(out_no_dehaze, out_dehaze)
        self.assertNotEqual(out_dehaze, out_dehaze_only)
        vf_dehaze = commands[1][commands[1].index('-vf') + 1]
        self.assertIn('eq=', vf_dehaze)
        self.assertIn('unsharp=', vf_dehaze)
        self.assertIn('lut3d=file=grade.cube', vf_dehaze)
        vf_only = commands[2][commands[2].index('-vf') + 1]
        self.assertIn('eq=', vf_only)
        self.assertNotIn('lut3d', vf_only)
        self.assertIn('fps=30,setpts=PTS-STARTPTS', vf_only)
        self.assertIn('-g', commands[0])
        self.assertEqual(commands[0][commands[0].index('-bf') + 1], '0')
        self.assertEqual(commands[0][commands[0].index('-c:a') + 1], 'copy')
        self.assertIn('0:a?', commands[0])

    def test_interview_clip_enforces_volume_and_voice_cleaned(self):
        vc_dir = self.media / 'editor_assets' / 'voice_cleaned'
        vc_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.media / 'clip.png', vc_dir / 'interview.png')
        bad_source = {
            'media_dir': str(self.media),
            'source_volume': 0.0,
            'clips': [{'file': 'clip.png', 'duration': 2.0, 'role': 'interview', 'volume': 1.0}],
        }
        with self.assertRaisesRegex(ValueError, 'voice_cleaned'):
            editor.validate_plan(bad_source, self.media)
        bad_volume = {
            'media_dir': str(self.media),
            'source_volume': 0.0,
            'clips': [{'file': str(vc_dir / 'interview.png'), 'duration': 2.0, 'role': 'interview'}],
        }
        with self.assertRaisesRegex(ValueError, 'volume=1.0'):
            editor.validate_plan(bad_volume, self.media)
        good_plan = {
            'media_dir': str(self.media),
            'source_volume': 0.0,
            'clips': [{'file': str(vc_dir / 'interview.png'), 'duration': 2.0, 'volume': 1.0}],
        }
        validated, _ = editor.validate_plan(good_plan, self.media)
        self.assertEqual(validated['clips'][0]['volume'], 1.0)

    def test_v301_resolve_project_media_voice_enhance_and_lower_third(self):
        from unittest import mock
        self.assertEqual(editor.VERSION, '3.0.1')
        luts_dir = self.media.parent / 'luts'
        luts_dir.mkdir(exist_ok=True)
        (luts_dir / 'clean_contrast_rec709.cube').write_text((self.media / 'grade.cube').read_text(encoding='utf-8'), encoding='utf-8')
        resolved = editor.resolve_project_media(self.media, 'luts/clean_contrast_rec709.cube')
        self.assertEqual(resolved.name, 'clean_contrast_rec709.cube')

        commands = []

        def fake_run(cmd, cwd=None, check=False, timeout=None):
            commands.append(cmd)
            (Path(cwd) / 'graded.mp4').write_bytes(b'0' * 256)
            return subprocess.CompletedProcess(cmd, 0)

        with tempfile.TemporaryDirectory() as mock_cache_dir:
            with mock.patch.object(editor, 'ffmpeg_executable', return_value='ffmpeg'), \
                 mock.patch.object(editor.subprocess, 'run', side_effect=fake_run):
                editor.bake_lut(self.media / 'bgm.wav', 0, 1, self.media / 'grade.cube', Path(mock_cache_dir), voice_enhance=True)
        self.assertIn('0:a?', commands[0])
        af = commands[0][commands[0].index('-af') + 1]
        self.assertIn('afftdn=', af)
        self.assertIn('loudnorm=', af)
        self.assertIn('aresample=48000:async=1:first_pts=0', af)

        plan = dict(
            version=3,
            media_dir=str(self.media),
            genre='corporate',
            ratio='16:9',
            fps=30,
            clips=[dict(file='clip.png', source_in=0, duration=2.0)],
            texts=[dict(start=0.0, duration=2.0, title='Tiêu đề', subtitle='Phụ đề', position='lower')],
        )
        plan, _ = editor.validate_plan(plan, self.root)
        draft, _ = editor.create_draft(plan, self.drafts, 'patch_lower_y', self.cache)
        data = json.loads((draft / 'draft_content.json').read_text(encoding='utf-8'))
        title_seg = next(t for t in data['tracks'] if t['name'] == 'Titles')['segments'][0]
        sub_seg = next(t for t in data['tracks'] if t['name'] == 'Lower thirds')['segments'][0]
        self.assertAlmostEqual(title_seg['clip']['transform']['y'], -0.54, places=2)
        self.assertAlmostEqual(sub_seg['clip']['transform']['y'], -0.70, places=2)

    def test_ffmpeg_executable_returns_working_binary(self):
        exe = editor.ffmpeg_executable()
        self.assertTrue(Path(exe).is_file(), exe)
        res = subprocess.run([exe, '-version'], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        with tempfile.TemporaryDirectory() as real_cache_dir:
            out_real, start = editor.bake_lut(
                self.media / 'clip.png', 0, 1, self.media / 'grade.cube', Path(real_cache_dir), dehaze=True
            )
            self.assertEqual(start, 0.0)
            self.assertTrue(Path(out_real).is_file())
            self.assertAlmostEqual(editor.media_info(out_real)['duration'], 1.0, places=2)


if __name__ == '__main__':
    unittest.main()
