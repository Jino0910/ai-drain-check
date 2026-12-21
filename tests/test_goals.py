"""지난 점검의 목표를 적어 두고 다음 점검에서 그 뒤의 수치와 견주는 흐름."""
import json
import os
import tempfile
import unittest
from datetime import timedelta

import fixture
import helper
from switchcheck import goals
from test_cli import run


def target(key='units_per_day', then=6.6, to=5.6):
    return dict(title='할 일', watch='지켜볼 숫자', key=key, label='%g개', then=then, target=to)


def check(day, setup='a', targets=None):
    return dict(day=day, basis='최근 4주', score=70, setup=setup, targets=targets or [target()])


class Rules(unittest.TestCase):
    def test_status(self):
        # 낮추는 목표: 6.6개 → 5.6개
        self.assertEqual(goals.status(6.6, 5.6, 5.6), 'reached')
        self.assertEqual(goals.status(6.6, 5.6, 6.0), 'closer')
        self.assertEqual(goals.status(6.6, 5.6, 6.5), 'same')      # 3%도 차이 나지 않는다
        self.assertEqual(goals.status(6.6, 5.6, 7.4), 'farther')
        # 올리는 목표: 하루 2시간 → 2.5시간
        self.assertEqual(goals.status(2.0, 2.5, 2.6), 'reached')
        self.assertEqual(goals.status(2.0, 2.5, 2.3), 'closer')
        self.assertEqual(goals.status(2.0, 2.5, 1.5), 'farther')
        self.assertEqual(goals.status(2.0, 2.5, None), 'unknown')
        self.assertEqual(goals.status(20, 20, 18), 'reached')      # 목표가 그때 값과 같으면 낮추는 목표로 본다
        self.assertEqual(goals.status(2, 2, 8), 'farther')         # 낮추는 목표에서 값이 늘었다
        self.assertEqual(goals.status(0, 0.5, 0), 'same')          # 0에서 움직이지 않았다
        self.assertEqual(goals.status(0, 0.5, 0.2), 'closer')

    def test_read(self):
        part = dict(core=dict(units_per_day=3.4, level_per_day=dict(cross=11.1)), logs=dict(unfinished_share=45.6))
        self.assertEqual(goals.read(part, 'units_per_day'), 3.4)
        self.assertEqual(goals.read(part, 'level_per_day.cross'), 11.1)
        self.assertEqual(goals.read(part, 'logs.unfinished_share'), 45.6)
        self.assertIsNone(goals.read(part, 'level_per_day.none'))
        self.assertIsNone(goals.read(dict(part, logs=None), 'logs.unfinished_share'))   # 대화 로그가 없는 구간

    def test_record_and_pick(self):
        checks = goals.record(goals.record([], check('2026-04-01')), check('2026-04-03'))
        self.assertEqual([c['day'] for c in checks], ['2026-04-01', '2026-04-03'])
        again = goals.record(checks, dict(check('2026-04-03'), score=75))    # 같은 날 같은 조건은 바꾼다
        self.assertEqual([(c['day'], c['score']) for c in again], [('2026-04-01', 70), ('2026-04-03', 75)])
        self.assertEqual(len(goals.record(checks, check('2026-04-03', setup='b'))), 3)
        self.assertEqual(len(goals.record([check('2026-01-%02d' % d) for d in range(1, 21)], check('2026-04-03'))), goals.KEEP)
        days = {'2026-04-01': 5, '2026-04-03': 2}.get                         # 그 뒤로 일한 날
        self.assertEqual(goals.pick(checks, 'a', days, 3)['day'], '2026-04-01')   # 가장 최근 점검은 아직 이르다
        self.assertIsNone(goals.pick(checks, 'b', days, 3))
        self.assertEqual(goals.pick(checks, None, days, 3)['day'], '2026-04-01')

    def test_broken_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as out:
            path = os.path.join(out, 'goals.json')
            self.assertEqual(goals.load(path), [])
            for text in ('not json', '[]', '{"checks": 3}'):
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
                self.assertEqual(goals.load(path), [])
            bad_label = check('2026-04-02', targets=[dict(target(), label='%s %s')])
            percent = check('2026-04-03', targets=[dict(target(), label='%g%%')])
            empty = dict(check('2026-04-04'), targets=[])
            no_such_day = check('2026-02-29')
            not_a_number = check('2026-04-05', targets=[dict(target(), then=float('nan'))])
            goals.save([percent, check('2026-04-01'), dict(day='2026-04-02'), bad_label, empty, no_such_day, not_a_number], path)
            self.assertEqual([c['day'] for c in goals.load(path)], ['2026-04-01', '2026-04-03'])   # 쓸 수 있는 것만, 날짜순으로
            self.assertEqual(os.listdir(out), ['goals.json'])                                      # 쓰다 만 파일을 남기지 않는다

    def test_save_next_to_the_working_folder(self):
        with tempfile.TemporaryDirectory() as out:
            here = os.getcwd()
            os.chdir(out)
            try:
                goals.save([check('2026-04-01')], 'goals.json')    # 폴더 없이 파일 이름만 줘도 된다
                self.assertEqual(len(goals.load('goals.json')), 1)
            finally:
                os.chdir(here)


class FollowUp(unittest.TestCase):
    """run.follow_up이 견줄 점검을 고르고 그 뒤의 수치를 붙이는 규칙."""

    @classmethod
    def setUpClass(cls):
        import run as script   # TestCase.run과 이름이 겹치지 않게 한다
        cls.script = script
        cls.events, cls.core, _logs, _claude, _codex = helper.sample()
        cls.end = cls.events[-1].t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

    def follow(self, checks, logs, setup='a'):
        return self.script.follow_up(checks, setup, self.events, self.end, lambda evs, a, b: dict(core=dict(self.core, active_days=len({e.t.date() for e in evs})), logs=logs))

    def test_no_checked_switch_means_unknown(self):
        log_goal = [target('logs.unfinished_share', 45.0, 30.0), target()]
        found = self.follow([check('2026-04-03', targets=log_goal)], dict(switches_checked=0, unfinished_share=0.0))
        self.assertEqual([r['status'] for r in found['rows']], ['unknown', 'reached'])   # 로그로 확인한 전환이 없으면 닿았다고 하지 않는다
        found = self.follow([check('2026-04-03', targets=log_goal)], dict(switches_checked=40, unfinished_share=28.0))
        self.assertEqual(found['rows'][0]['status'], 'reached')
        self.assertEqual((found['day'], found['span']), ('4/3', '4/4~4/10'))

    def test_picks_a_check_with_enough_days_and_inputs(self):
        self.assertIsNone(self.follow([check('2026-04-09')], None))                       # 그 뒤로 일한 날이 하루뿐이다
        self.assertEqual(self.follow([check('2026-04-03'), check('2026-04-09')], None)['check']['day'], '2026-04-03')
        self.assertEqual(self.follow([check('2026-04-03', setup='b')], None), dict(skipped='4/3'))
        few = [e for e in self.events if e.t >= self.end - timedelta(days=4)][::40]       # 나흘 동안 입력이 조금뿐인 경우
        self.assertGreaterEqual(len({e.t.date() for e in few}), 3)
        self.assertLess(len(few), self.script.MIN_INPUTS)
        self.assertIsNone(self.script.follow_up([check('2026-04-06')], 'a', few, self.end, lambda *_: self.fail('잴 수 없는 구간을 쟀다')))


class Flow(unittest.TestCase):
    """4월 3일까지의 기록으로 점검하고, 일주일 뒤 4월 10일까지의 기록으로 다시 점검한다."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.early = fixture.build(os.path.join(cls.tmp.name, 'early'), days=33)
        _events, _core, _logs, claude, codex = helper.sample()
        cls.later = (claude, codex)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def report(self, dirs, out, to, *more):
        code, stdout, stderr = run(['--from', '2026-03-02', '--to', to, '--format', 'html', '--out', out,
                                    '--goals', os.path.join(out, 'goals.json')] + list(more), dirs[0], dirs[1], out)
        self.assertEqual(code, 0, stderr)
        return json.loads(stdout)

    def saved(self, out):
        return goals.load(os.path.join(out, 'goals.json'))

    def page(self, result):
        with open(result['files']['html'], encoding='utf-8') as f:
            return f.read()

    def test_second_check_shows_the_first(self):
        with tempfile.TemporaryDirectory() as out:
            first = self.report(self.early, out, '2026-04-03')
            self.assertIsNone(first['followup'])
            self.assertIn('다음 점검에서 그 뒤의 수치와 나란히 보여 준다', self.page(first))
            kept = self.saved(out)
            self.assertEqual([c['day'] for c in kept], ['2026-04-03'])
            self.assertEqual(kept[0]['score'], first['summary']['per_day']['score'])
            self.assertEqual([t['title'] for t in kept[0]['targets']][:3], [a['title'] for a in first['actions']])

            second = self.report(self.later, out, '2026-04-10')
            follow = second['followup']
            self.assertEqual((follow['checked'], follow['span'], follow['days']), ('2026-04-03', '4/4~4/10', 6))
            self.assertEqual(follow['score_then'], kept[0]['score'])
            self.assertEqual(len(follow['targets']), len(kept[0]['targets']))
            for row in follow['targets']:
                self.assertIn(row['status'], ('reached', 'closer', 'farther', 'same'))
                self.assertTrue(row['then'] and row['target'] and row['now'])
            page = self.page(second)
            self.assertIn('4/3 점검에서 정한 목표와 그 뒤', page)
            self.assertIn('지난 점검 뒤', page)
            self.assertEqual([c['day'] for c in self.saved(out)], ['2026-04-03', '2026-04-10'])

            self.report(self.later, out, '2026-04-10')                       # 같은 날 다시 만들어도 점검이 늘지 않는다
            self.assertEqual([c['day'] for c in self.saved(out)], ['2026-04-03', '2026-04-10'])

            other = self.report(self.later, out, '2026-04-10', '--exclude', 'fx-beta')   # 조건이 다르면 견주지 않는다
            self.assertIsNone(other['followup'])
            self.assertIn('4/3 점검과 집계 조건', self.page(other))
            self.assertEqual(len(self.saved(out)), 3)

    def test_text_and_past_periods_leave_the_file_alone(self):
        with tempfile.TemporaryDirectory() as out:
            self.report(self.early, out, '2026-04-03')
            before = self.saved(out)
            code, stdout, stderr = run(['--from', '2026-03-02', '--to', '2026-04-10', '--format', 'text',
                                        '--goals', os.path.join(out, 'goals.json')], self.later[0], self.later[1], out)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(stdout)['followup']['checked'], '2026-04-03')   # 요약만 볼 때도 견준 결과는 준다
            past = self.report(self.later, out, '2026-04-08')                           # 기록이 더 있는 지난 기간
            self.assertIsNone(past['followup'])
            self.assertNotIn('다음 점검에서', self.page(past))
            self.assertEqual(self.saved(out), before)


if __name__ == '__main__':
    unittest.main()
