"""지금까지의 수치가 그대로인지 본다. 수치를 더하다가 기존 점수가 달라지면 여기서 걸린다.

아래 값은 가짜 기록(fixture.py)으로 계산해 적어 둔 것이다. 계산식을 일부러 바꿨을 때만 고친다.
"""
import unittest

import helper
from switchcheck import patterns, score

CORE = {'prompts': 3030,
 'sessions': 164,
 'active_days': 33,
 'score': 55,
 'switches': 1344,
 'switches_per_day': 40.7,
 'minutes_per_switch': 8.8,
 'units_per_day': 3.4,
 'repos_per_day': 2.2,
 'sessions_per_day': 5.0,
 'hours_per_day': 5.9,
 'focus_hours_per_day': 0.6,
 'focus_share': 10.4,
 'night_hours_per_day': 0.3,
 'avg_open': 1.97,
 'peak_open': 7,
 'switch_under60': 23.6,
 'level_per_day': {'same_unit': 6.6, 'same_repo': 11.3, 'cross': 22.8},
 'weekend_days': 3,
 'run1_share': 49.9,
 'open_3plus': 26.2}
ITEMS = {'switch': 13.6, 'open': 12.9, 'spread': 6.9, 'broken': 20.0, 'night': 2.0}
LOGS = {'sessions_with_log': 39,
 'sessions_total': 127,
 'switches_checked': 340,
 'unfinished_share': 57.1,
 'left_run_median_s': 229.0,
 'left_run_over5m_share': 28.4,
 'run_median_s': 110.0,
 'wait_median_s': 194.0,
 'wait_over10': 38.8,
 'edits': 1291,
 'edits_per_day': 117.4,
 'files_edited': 9}
UNITS = ['fx-alpha/w1', 'fx-alpha/w2', 'fx-alpha/기본 폴더', 'fx-beta/기본 폴더', 'fx-gamma/ABC-12', 'fx-gamma/기본 폴더']
PATTERNS = ['fragmented', 'cross_project', 'waiting_switch']


class Baseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events, cls.core, cls.logs, _claude, _codex = helper.sample()

    def test_core(self):
        for key, value in CORE.items():
            self.assertEqual(self.core[key], value, key)

    def test_score(self):
        items = score.items(self.core)
        self.assertEqual({i['id']: i['points'] for i in items}, ITEMS)
        self.assertEqual(score.total(self.core), round(sum(ITEMS.values())))
        self.assertEqual(self.core['score'], CORE['score'])

    def test_logs(self):
        for key, value in LOGS.items():
            self.assertEqual(self.logs[key], value, key)

    def test_folders(self):
        self.assertEqual(sorted({'%s/%s' % (e.repo, e.unit) for e in self.events}), UNITS)
        self.assertEqual(sorted({e.tool for e in self.events}), ['claude', 'codex'])

    def test_patterns(self):
        self.assertEqual([p['id'] for p in patterns.detect(self.core, self.logs)], PATTERNS)


if __name__ == '__main__':
    unittest.main()
