"""점수 식 밖에서 더한 수치: 다녀온 전환, 떠난 뒤 남은 실행 시간, 기준을 넘은 항목, 항목별 점수 차이."""
import unittest
from datetime import datetime, timedelta

import helper
from switchcheck import config as C, metrics, patterns, score, sources


def at(hour, minute, second=0):
    return datetime(2026, 3, 2, hour, minute, second)


def typed(when, session):
    return metrics.Event(when, session, 'fx-alpha', '기본 폴더', None, 'medium', 'claude')


def day(switches=0, open_=1, folders=1, stay=80, night=0):
    """점수 항목에 쓰는 하루 수치만 담은 값."""
    return dict(switches_per_day=switches, avg_open=open_, units_per_day=folders, focus_share=stay, night_hours_per_day=night)


class RoundTrips(unittest.TestCase):
    def test_small_case(self):
        # A→B(3분 뒤 A로 복귀), B→A, A→C(25분 뒤 복귀), C→A
        events = [typed(at(10, 0), 'A'), typed(at(10, 2), 'B'), typed(at(10, 5), 'A'), typed(at(10, 20), 'C'), typed(at(10, 45), 'A')]
        m = metrics.core(events)
        self.assertEqual(m['switches'], 4)
        self.assertEqual(m['switch_back_share'], 25.0)     # 10분 안에 돌아온 것은 첫 전환뿐
        self.assertEqual(m['switch_bounce_share'], 50.0)   # A→B→A, A→C→A

    def test_sample_matches_plain_count(self):
        events, core, _logs, _claude, _codex = helper.sample()
        back = total = 0
        for i in range(1, len(events)):
            prev, cur = events[i - 1], events[i]
            if cur.session == prev.session or cur.t - prev.t >= C.GAP:
                continue
            total += 1
            limit = cur.t + timedelta(minutes=C.RETURN_MIN)
            back += any(e.session == prev.session for e in events[i + 1:] if e.t <= limit and e.t > cur.t)
        self.assertEqual(total, core['switches'])
        self.assertEqual(core['switch_back_share'], round(back / total * 100, 1))
        self.assertTrue(0 < core['switch_bounce_share'] <= 100)


class LeftRuns(unittest.TestCase):
    def test_remaining_time_after_leaving(self):
        # A의 실행: 10:00~10:05, 10:20~10:30. 첫 번째는 끝나기 30초 전에, 두 번째는 8분 전에 떠났다
        log = sources.SessionLog([(at(10, 0), at(10, 5)), (at(10, 20), at(10, 30))], [], [], [], [])
        events = [typed(at(10, 0), 'A'), typed(at(10, 4, 30), 'B'), typed(at(10, 20), 'A'), typed(at(10, 22), 'B')]
        out = metrics.from_logs(events, {'A': log})
        self.assertEqual(out['switches_checked'], 2)        # 떠난 세션이 A인 전환만 로그로 확인된다
        self.assertEqual(out['checked_share'], 66.7)        # 전환 3번 중 2번
        self.assertEqual(out['log_span'], '3/2')
        self.assertEqual(out['unfinished_share'], 100.0)
        self.assertEqual(out['left_remain_median_s'], 255.0)   # 30초와 480초
        self.assertEqual(out['left_soon_share'], 50.0)
        self.assertEqual(out['left_soon_per_day'], 1.0)

    def test_log_span_covers_logged_sessions(self):
        # 로그가 남은 세션 A에 이틀 입력했고, 로그로 확인되는 전환은 첫날에만 있다
        log = sources.SessionLog([(at(10, 0), at(10, 5))], [], [], [], [])
        next_day = at(10, 0) + timedelta(days=1)
        events = [typed(at(10, 0), 'A'), typed(at(10, 4), 'B'), typed(next_day, 'A')]
        out = metrics.from_logs(events, {'A': log})
        self.assertEqual((out['switches_checked'], out['log_span']), (1, '3/2~3/3'))

    def test_sample_is_consistent(self):
        _events, _core, logs, _claude, _codex = helper.sample()
        self.assertLessEqual(logs['left_remain_median_s'], logs['left_run_median_s'])   # 남은 시간은 전체 길이보다 길 수 없다
        self.assertTrue(0 <= logs['left_soon_share'] <= 100)
        self.assertTrue(0 < logs['checked_share'] < 100)    # 마지막 2주만 로그가 있다
        self.assertEqual(logs['log_span'], '3/30~4/10')  # 3/28은 쉬는 토요일, 3/29는 일요일이다


class Targets(unittest.TestCase):
    def test_lowering_target_never_rises(self):
        self.assertEqual(patterns._lower(48.4, 10, 20), 38)
        self.assertEqual(patterns._lower(16.1, 5, 5), 11)
        self.assertEqual(patterns._lower(22, 15, 20), 20)    # 바닥 아래로는 내리지 않는다
        self.assertEqual(patterns._lower(2, 5, 5), 2)        # 이미 바닥 아래면 지금 값을 지킨다

    def test_every_action_names_a_real_metric(self):
        _events, core, logs, _claude, _codex = helper.sample()
        from switchcheck import goals
        for p in patterns.detect(core, logs):
            for a in p['actions']:
                self.assertEqual(goals.read(dict(core=core, logs=logs), a['key']), a['now_value'], a['key'])
                self.assertEqual(a['now'], a['label'] % a['now_value'])


class ScoreNotes(unittest.TestCase):
    def test_capped_items(self):
        items = {i['id']: i for i in score.items(day(switches=64.8, open_=2, folders=3, stay=15))}
        self.assertTrue(items['switch']['capped'] and items['switch']['rising'])
        self.assertEqual((items['switch']['points'], items['switch']['full']), (20, '60번'))
        self.assertTrue(items['broken']['capped'] and not items['broken']['rising'])   # 머문 시간은 적을수록 점수가 오른다
        self.assertEqual(items['broken']['full'], '20%')
        self.assertFalse(items['open']['capped'] or items['spread']['capped'] or items['night']['capped'])
        self.assertFalse(score.items(day(switches=60))[0]['capped'])   # 기준과 같으면 넘은 것이 아니다

    def test_changes_keep_the_total(self):
        before, after = day(switches=30, folders=3, stay=60), day(switches=60, folders=7.2, stay=45, night=0.6)
        rows = score.changes(before, after)
        self.assertEqual([(r['id'], r['diff']) for r in rows],   # 많이 오른 항목부터
                         [('spread', 12.0), ('switch', 10.0), ('broken', 5.0), ('night', 4.0), ('open', 0.0)])
        self.assertEqual((rows[0]['before'], rows[0]['after']), ('3개', '7.2개'))
        self.assertAlmostEqual(sum(r['diff'] for r in rows), score.total(after) - score.total(before), delta=1)
        self.assertEqual(score.changes(after, before)[0]['diff'], -12.0)   # 점수가 내렸으면 많이 내린 항목부터


if __name__ == '__main__':
    unittest.main()
