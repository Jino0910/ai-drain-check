"""명령으로 실행했을 때 관점마다 리포트가 끝까지 만들어지는지 본다."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import helper

RUN = os.path.join(helper.SCRIPTS, 'run.py')
PERIOD = ['--from', '2026-03-02', '--to', '2026-04-10']


def run(args, claude, codex, out):
    cmd = [sys.executable, '-B', RUN, '--claude-dir', claude, '--codex-dir', codex,
           '--settings', os.path.join(out, 'settings.json')] + ([] if '--goals' in args else ['--goals', os.path.join(out, 'goals.json')]) + args
    done = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, TZ='Asia/Seoul'))
    return done.returncode, done.stdout, done.stderr


class Cli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _events, cls.core, _logs, cls.claude, cls.codex = helper.sample()

    def test_report_for_each_focus(self):
        for focus in ('all', 'switching', 'workload', 'hours'):
            with tempfile.TemporaryDirectory() as out:
                code, stdout, stderr = run(PERIOD + ['--focus', focus, '--format', 'html', '--out', out], self.claude, self.codex, out)
                self.assertEqual(code, 0, stderr)
                result = json.loads(stdout)
                self.assertEqual(result['summary']['per_day']['score'], self.core['score'], focus)
                with open(result['files']['html'], encoding='utf-8') as fh:
                    page = fh.read()
                self.assertIn('당신의 피로도 점수는', page)
                self.assertNotIn('None', page)
                self.assertNotIn('이번 기간', page)   # 날짜로 준 기간은 그 날짜로 부른다
                if focus == 'all':   # 더한 수치가 제자리에 나오는지
                    for words in ('내 기록 (3/2~4/10)', '기준 20% 미만', '떠났던 세션으로', '원래 세션으로 돌아갔다', '떠난 뒤 1분 안에 실행이 끝났다', '에서 확인한 전환'):
                        self.assertIn(words, page)

    def test_text_makes_no_files(self):
        with tempfile.TemporaryDirectory() as out:
            code, stdout, stderr = run(PERIOD + ['--format', 'text', '--out', out], self.claude, self.codex, out)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(stdout)['files'], {})
            self.assertEqual(os.listdir(out), [])

    def test_list_shows_projects(self):
        with tempfile.TemporaryDirectory() as out:
            code, stdout, stderr = run(PERIOD + ['--list'], self.claude, self.codex, out)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(sorted(p['name'] for p in json.loads(stdout)['projects']), ['fx-alpha', 'fx-beta', 'fx-gamma'])


if __name__ == '__main__':
    unittest.main()
