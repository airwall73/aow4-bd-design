"""Regression checks for the standalone and batch tome planners (stdlib only)."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'references' / 'data'
sys.path.insert(0, str(DATA))
import validate_tomes as vt
import analyze_build as ab

BOOKS = '狂热 附魔 匠造 祈唤 变化 庇护 强化 神尊 宇宙'.split()
ALT = [*BOOKS[:2], '构装体', *BOOKS[3:]]
TRAITS = ['符文铁匠', '个人崇拜']
PREFIX = '狂热 附魔 匠造 祈唤 冰冻 护法 纪律 触手'.split()
BONUS = [{'before': 8, 'affinity': '秩序', 'points': 1}]


def architect(books=ALT, **kw):
    return vt.validate_route('建筑师', books, '星辰建筑师', TRAITS, **kw)


class Monuments(unittest.TestCase):
    def test_two_cannot_bootstrap_or_borrow_from_this_book(self):
        for mode in ('auto', '6:秩序:1'):
            r = architect(BOOKS, monuments=mode)
            self.assertFalse(r['ok'])
            self.assertTrue(r['steps'][5]['errors'])
            self.assertIn('秩序2', r['steps'][5]['pool_before'])
            self.assertTrue(r['steps'][6]['hypothetical'])
            self.assertFalse(r['monuments'])

    def test_minimal_plan_and_replay(self):
        r = architect()
        self.assertTrue(r['ok'] and r['conditional'])
        self.assertEqual(r['monuments'], BONUS)
        self.assertEqual(r['monument_points'], {'秩序': 1})
        self.assertIn('秩序5', r['steps'][7]['pool_without_monuments'])
        self.assertIn('秩序6', r['steps'][7]['pool_before'])
        self.assertIn('秩序8', r['steps'][8]['pool_before'])
        self.assertEqual(r['steps'], architect(monuments=BONUS)['steps'])
        self.assertFalse(architect(monuments='off')['ok'])
        self.assertFalse(architect(monuments='9:秩序:1')['ok'])
        self.assertIn('有条件通过', vt.format_report(r))

    def test_three_inclusive_and_no_repeat_count(self):
        r = architect(monuments='6:Order:1')
        self.assertTrue(r['ok'])
        self.assertEqual(r['monument_points'], {'秩序': 1})
        self.assertEqual(r['steps'][5]['monuments_added'], {'秩序': 1})
        self.assertNotIn('monuments_added', r['steps'][7])

    def test_no_artificial_cost(self):
        r = vt.validate_route('建筑师', BOOKS, '星辰建筑师', ['符文铁匠', '命运幻象·秩序'])
        self.assertTrue(r['ok'])
        self.assertFalse(r['conditional'])
        self.assertEqual(r['monuments'], [])
        bonus = vt.validate_route('建筑师', BOOKS, '星辰建筑师', ['符文铁匠', '命运幻象·秩序'],
                                  monuments='8:秩序:1')
        self.assertTrue(bonus['ok'])
        self.assertFalse(bonus['conditional'])
        self.assertIn('不依赖', vt.format_report(bonus))

    def test_dual_only_eligible_color(self):
        r = vt.validate_route('建筑师', '狂热,附魔,祈唤,护法,冰冻,触手,阻断')
        self.assertTrue(r['ok'])
        self.assertEqual(r['monument_points'], {'暗影': 1})

    def test_total_budget_inclusive(self):
        for start, valid in ((3, False), (4, True)):
            r = vt.validate_route('建筑师', PREFIX + ['自然女神'], ruler_aff={'自然': start})
            self.assertEqual(r['ok'], valid)
            if valid:
                self.assertEqual(r['monument_points'], {'自然': 4})

    def test_across_books_and_colors(self):
        books = [*PREFIX[:6], '神尊', '星汇', '乐土']
        # Prefix order 3, astral 3. Start with 2 more each. Each T4 lacks one.
        r = vt.validate_route('建筑师', books, ruler_aff={'秩序': 2, '星辰': 2, '自然': 5})
        self.assertFalse(r['ok'])
        self.assertEqual(r['monument_points'], {'秩序': 1, '星辰': 1})
        self.assertTrue(r['steps'][-1]['errors'])

    def test_fixed_plan_constraints(self):
        for bad in ['8:秩序:5', '5:物质:1,8:秩序:1,9:星辰:1', '1:物质:0', '0:物质:1',
                    '10:物质:1', '7:未知:1', 'x', [dict(before=True, affinity='物质', points=1)]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                architect(monuments=bad)
        with self.assertRaises(ValueError):
            vt.validate_route('勤勉', ALT, monuments=BONUS)
        self.assertFalse(vt.validate_route('勤勉', PREFIX + ['自然女神'], ruler_aff={'自然': 4})['ok'])

    def test_cosmos_and_later_gate_choose_same_color(self):
        # Before Cosmos: order 4, astral 5, materium 6, shadow 6.
        # Astral +1 looks cheaper but needs a second color for the next T4.
        r = vt.validate_route('建筑师', PREFIX + ['宇宙', '神尊'],
                              ruler_aff={'暗影': 3, '星辰': 1, '物质': 1})
        self.assertTrue(r['ok'])
        self.assertEqual(r['monuments'], [{'before': 9, 'affinity': '秩序', 'points': 2}])

    def test_defer_a_second_payment(self):
        r = vt.validate_route('建筑师', [*PREFIX[:6], '神尊', '星汇', *PREFIX[6:], '自然女神'],
                              ruler_aff={'秩序': 3, '星辰': 2, '自然': 5})
        self.assertTrue(r['ok'])
        self.assertEqual(r['monuments'], [
            {'before': 8, 'affinity': '星辰', 'points': 1},
            {'before': 11, 'affinity': '自然', 'points': 3},
        ])

    def test_batch_and_override(self):
        b = dict(unit='守护者', culture='建筑师', sub='星辰建筑师', traits=TRAITS,
                 monuments='off', routes=[dict(tomes=ALT), dict(tomes=ALT, monuments=BONUS)])
        r = ab.analyze(b, False)
        self.assertFalse(r['routes'][0]['ok'])
        self.assertTrue(r['routes'][1]['conditional'])
        self.assertEqual(r['routes'][1]['tome_validation']['monuments'], BONUS)
        b['routes'].pop(0)
        self.assertTrue(ab.analyze(b, False)['conditional'])

    def test_command_line(self):
        args = [sys.executable, '-B', '-X', 'utf8', str(DATA / 'validate_tomes.py'), '--culture',
                '建筑师', '--sub', '星辰建筑师', '--traits', ','.join(TRAITS), '--tomes', ','.join(ALT), '--json']
        for mode, status in [('auto', 0), ('8:秩序:1', 0), ('off', 1)]:
            r = subprocess.run([*args, '--monuments', mode], capture_output=True, encoding='utf8')
            self.assertEqual(r.returncode, status, r.stderr)
            self.assertEqual(json.loads(r.stdout)['conditional'], status == 0)


class Cosmos(unittest.TestCase):
    def test_minimum_for_each_tier(self):
        for tier, target in [(3, '轮回'), (4, '乐土'), (5, '自然女神')]:
            books = [*PREFIX[:2 * (tier - 1)], target]
            for trait in ['宇宙帝国', 'Empire of the Cosmos']:
                source = dict.fromkeys(vt.ELEMENTS, tier - 2)
                source['星辰'] = 0
                r = vt.validate_route('重商', books, traits=[trait], ruler_aff=source)
                self.assertTrue(r['ok'])
                self.assertIn('宇宙帝国', r['steps'][-1]['affinity_rule'])
                source['自然'] -= 1
                self.assertFalse(vt.validate_route('重商', books, traits=[trait], ruler_aff=source)['ok'])

    def test_without_trait_or_with_regular_gate(self):
        t = [*PREFIX[:4], '轮回']
        self.assertFalse(vt.validate_route('重商', t, ruler_aff=dict.fromkeys(vt.ELEMENTS, 1))['ok'])
        r = vt.validate_route('重商', t, traits=['宇宙帝国'], ruler_aff={'自然': 3})
        self.assertTrue(r['ok'])
        self.assertNotIn('affinity_rule', r['steps'][-1])

    def test_book_count_and_only_one_t5(self):
        def check(seq):
            return vt.validate_route('重商', seq, traits=['宇宙帝国'], ruler_aff=dict.fromkeys(vt.ELEMENTS, 3))
        for tier, book in [(3, '轮回'), (4, '乐土'), (5, '自然女神')]:
            self.assertFalse(check(PREFIX[:2 * (tier - 1) - 1] + [book])['ok'])
        self.assertFalse(check([*PREFIX, '自然女神', '帝神'])['ok'])

    def test_tome_of_cosmos_distinct(self):
        def check(source):
            return vt.validate_route('建筑师', PREFIX + ['宇宙'], traits=['宇宙帝国'],
                                     ruler_aff=source, monuments='off')
        self.assertTrue(check(dict.fromkeys(vt.ELEMENTS, 2))['ok'])
        self.assertTrue(check({'秩序': 2, '物质': 1, '星辰': 1})['ok'])
        self.assertFalse(check({})['ok'])


if __name__ == '__main__':
    unittest.main()
