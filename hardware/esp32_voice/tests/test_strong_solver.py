"""Bản mạnh giải chính, hai bản nhẹ giải kèm: ai được nói, nói lúc nào."""
import json
import threading
import time
import unittest
from contextlib import nullcontext
from datetime import date
from unittest.mock import patch

from complete_stream import question_started
from key_fallback import NoKeyLeft
from solver import solve
from solver_models import writing

TODAY = date(2026, 12, 24)
ASK = 'Em làm đủ 5 năm, đóng thất nghiệp 48 tháng, lương 54 triệu, công ty bỏ bộ phận. Được bao nhiêu?'


def answer(text, sum_='2*54000000', value=108000000, **more):
    return {'tinh': True, 'ho_so': '', 'ly_le': '', 'phep': [{'ten': 'a', 'la': 'khoản', 'tinh': sum_, 'kq': value, 'don_vi': 'đồng'}], 'tra_loi': text, **more}


def right(who):
    return answer(f'Bạn được {{a}} ({who}), theo [LD 47.1].')


def other(who):
    return answer(f'Bạn được {{a}} ({who}), theo [LD 46.1].', 'thoi_viec(54000000, 60, 48)', 27000000)


NOTHING = {'tinh': False, 'phep': [], 'tra_loi': ''}


class Writing:
    """Bản mạnh đã viết ra chữ đầu ngay từ đầu, chỉ chưa viết xong."""

    def __init__(self, said):
        self.said = said


class Models:
    """``plan``: mỗi mô hình một danh sách (số giây im lặng, bản giải hoặc lỗi), dùng lần lượt."""
    strong, lites = 'manh', ('nhe1', 'nhe2')

    def __init__(self, manh=(), nhe1=(), nhe2=()):
        self.plan = {'manh': list(manh), 'nhe1': list(nhe1), 'nhe2': list(nhe2)}
        self.asked, self.lock = [], threading.Lock()

    def ask(self, model, system, user, temperature, max_tokens):
        with self.lock:
            self.asked.append((model, user))
            wait, said = self.plan[model].pop(0) if self.plan[model] else (30, None)
        if isinstance(said, Writing):
            said = said.said
            writing.get().wrote()
        time.sleep(min(wait, 1.5))
        if isinstance(said, Exception) or said is None:
            raise said or TimeoutError('im lặng')
        return said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)

    def count(self, model):
        return sum(name == model for name, _ in self.asked)


@patch('solver.REPAIR_S', .02)
@patch('solver.WRITE_S', .9)
@patch('solver.LAST_S', .9)
@patch('solver.LITE_S', .5)
@patch('solver.ONE_LITE_S', .65)
@patch('solver.STRONG_AGAIN_S', .3)
@patch('solver.STRONG_FIRST_S', .1)
class StrongSolverTests(unittest.TestCase):
    def solve(self, ask=ASK, turns=(), late=0, **plan):
        models = Models(**plan)
        started = time.monotonic()
        token = question_started.set(started - late)
        try:
            with self.assertLogs('emily.solver') as logs:
                text = solve(ask, turns, None, lambda *_: nullcontext(), TODAY, models=models)
        finally:
            question_started.reset(token)
        self.took, self.logs = time.monotonic() - started, '\n'.join(logs.output)
        return text, models

    def test_the_strong_model_speaks_without_waiting_for_the_light_ones(self):
        text, models = self.solve(manh=[(.05, right('mạnh'))])
        self.assertIn('mạnh', text)
        self.assertLess(self.took, .25)
        self.assertEqual([models.count(name) for name in ('manh', 'nhe1', 'nhe2')], [1, 1, 1])

    def test_light_models_that_finish_first_do_not_speak(self):
        text, _ = self.solve(manh=[(.2, right('mạnh'))], nhe1=[(0, other('nhẹ'))], nhe2=[(0, other('nhẹ'))])
        self.assertIn('mạnh', text)

    def test_a_slow_strong_model_is_asked_once_more(self):
        text, models = self.solve(manh=[(1.4, right('đầu')), (.05, right('gửi thêm'))])
        self.assertIn('gửi thêm', text)
        self.assertEqual(models.count('manh'), 2)
        self.assertLess(self.took, .5)

    def test_a_strong_model_already_writing_is_not_asked_again(self):
        text, models = self.solve(manh=[(.45, Writing(right('mạnh')))])
        self.assertIn('mạnh', text)
        self.assertEqual(models.count('manh'), 1)

    def test_light_models_that_agree_let_a_writing_strong_model_finish(self):
        text, _ = self.solve(manh=[(.7, Writing(other('mạnh')))], nhe1=[(0, right('nhẹ'))], nhe2=[(0, right('nhẹ'))])
        self.assertIn('mạnh', text)

    def test_a_writing_strong_model_gets_a_little_past_the_last_moment(self):
        with patch('solver.LATEST_S', 1.3):
            text, _ = self.solve(manh=[(1.1, Writing(right('mạnh')))], nhe1=[(0, other('nhẹ'))])
            self.assertIn('mạnh', text)
            text, _ = self.solve(manh=[(1.45, Writing(right('mạnh')))], nhe1=[(0, other('nhẹ'))])
            self.assertIn('nhẹ', text)
            self.assertLess(self.took, 1.4)

    @patch('solver_models.PAUSE_S', .2)
    def test_a_strong_model_that_stops_midway_is_asked_once_more(self):
        text, models = self.solve(manh=[(1.4, Writing(right('đầu'))), (.05, right('gửi thêm'))])
        self.assertIn('gửi thêm', text)
        self.assertEqual(models.count('manh'), 2)
        self.assertLess(self.took, .5)

    @patch('solver_models.PAUSE_S', .1)
    def test_one_light_answer_waits_a_little_for_a_strong_model_that_paused(self):
        with patch('solver.LATEST_S', 1.3):
            text, _ = self.solve(manh=[(1.1, Writing(right('mạnh'))), (1.4, None)], nhe1=[(0, other('nhẹ'))])
            self.assertIn('mạnh', text)

    def test_with_nothing_in_hand_a_writing_strong_model_is_waited_for(self):
        with patch('solver.LATEST_S', 1.0), patch('solver.WRITE_S', 1.3):
            text, _ = self.solve(manh=[(1.15, Writing(right('mạnh')))])
            self.assertIn('mạnh', text)
            text, _ = self.solve(manh=[(1.45, Writing(right('mạnh')))])
            self.assertIsNone(text)
            self.assertLess(self.took, 1.4)

    def test_a_strong_model_cut_off_while_writing_is_asked_again(self):
        text, models = self.solve(manh=[(.35, Writing(ConnectionError('đứt giữa chừng'))), (.05, right('gửi lại'))])
        self.assertIn('gửi lại', text)
        self.assertEqual(models.count('manh'), 2)

    def test_a_call_with_missing_arguments_is_sent_back_with_the_right_way_to_call(self):
        # Đo 25/12: tru_luong thiếu vùng làm văng cả bài, hỏi lại bốn lần y hệt mà không nói sai ở đâu.
        ask = 'Lương em 71 triệu, vùng II, tháng 12/2026 bị trừ bảo hiểm bao nhiêu?'
        said = 'Bạn bị trừ {a}, theo [BHXH 31.1.đ].'
        text, models = self.solve(ask, manh=[(0, answer(said, 'tru_luong(71000000)', 7455000)), (.05, answer(said, 'tru_luong(71000000, 2530000, 2)', 6023000))])
        self.assertIn('đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 2)
        self.assertIn('tru_luong(', json.loads([user for name, user in models.asked if name == 'manh'][-1])['bi_tra_lai_vi'][0])

    def test_light_models_that_agree_speak_when_the_strong_one_is_late(self):
        text, _ = self.solve(nhe1=[(.05, right('nhẹ'))], nhe2=[(.05, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertGreaterEqual(self.took, .45)
        self.assertLess(self.took, .7)
        self.assertIn('bản mạnh chưa trả lời', self.logs)

    def test_light_models_that_differ_wait_for_the_strong_one(self):
        text, _ = self.solve(manh=[(.7, right('mạnh')), (1.4, right('mạnh'))], nhe1=[(0, right('nhẹ'))], nhe2=[(0, other('nhẹ'))])
        self.assertIn('mạnh', text)
        self.assertGreater(self.took, .6)

    def test_at_the_last_moment_the_best_light_answer_is_said(self):
        text, models = self.solve(nhe1=[(0, other('nhẹ')), (.05, right('phân xử'))], nhe2=[(0, right('nhẹ'))])
        self.assertIn('phân xử', text)
        self.assertLess(self.took, 1.1)
        self.assertTrue(any('hai_ban_giai' in user for _, user in models.asked))

    def test_no_strong_calls_left_means_the_light_models_speak_at_once(self):
        text, models = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(.05, right('nhẹ'))], nhe2=[(.05, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertLess(self.took, .3)
        self.assertEqual(models.count('manh'), 1)
        self.assertIn('hết lượt ngày', self.logs)

    def test_a_strong_model_that_fails_leaves_it_to_the_light_ones(self):
        down = RuntimeError('503 UNAVAILABLE')
        text, _ = self.solve(manh=[(0, down), (0, down), (0, down)], nhe1=[(.1, right('nhẹ'))], nhe2=[(.1, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertLess(self.took, .4)

    def test_one_light_answer_is_enough_when_everyone_else_failed(self):
        down = RuntimeError('503 UNAVAILABLE')
        text, _ = self.solve(manh=[(0, down)] * 4, nhe1=[(0, down)] * 6, nhe2=[(.1, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertLess(self.took, .4)

    def test_with_no_strong_calls_one_light_answer_does_not_wait_for_the_last_moment(self):
        text, _ = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(.05, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertLess(self.took, .8)

    def test_a_second_light_opinion_just_after_seven_seconds_still_counts(self):
        text, _ = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(.05, other('nhẹ')), (.05, RuntimeError('503')), (1.4, None), (.05, right('phân xử'))], nhe2=[(.55, right('nhẹ'))])
        self.assertIn('108.000.000', text)

    def test_an_overloaded_light_model_is_asked_until_it_answers(self):
        down = RuntimeError('503 UNAVAILABLE')
        text, _ = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(.02, down)] * 4 + [(.02, right('nhẹ'))], nhe2=[(.3, right('nhẹ'))])
        self.assertIn('108.000.000', text)
        self.assertLess(self.took, .45)

    def test_with_no_strong_calls_a_third_light_reading_settles_a_difference(self):
        text, models = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(.05, other('nhẹ')), (.1, right('nhẹ'))], nhe2=[(.05, right('nhẹ'))])
        self.assertIn('108.000.000', text)
        self.assertLess(self.took, .4)

    def test_two_readings_of_the_same_light_model_do_not_outvote_at_once(self):
        # Cùng mô hình thì hay sai y hệt nhau: còn chờ được mô hình kia thì chờ.
        text, _ = self.solve(manh=[(0, NoKeyLeft('manh', 'day'))], nhe1=[(0, other('nhẹ')), (0, other('nhẹ')), (.05, right('phân xử'))], nhe2=[(.2, right('nhẹ'))])
        self.assertIn('108.000.000', text)

    def test_with_nothing_in_hand_it_waits_a_little_past_the_last_moment(self):
        # Đường cũ không nhanh hơn mà hay sai số, nên còn lượt đang chạy thì chờ nốt.
        text, _ = self.solve(manh=[(1.1, right('mạnh')), (1.4, None)])
        self.assertIn('mạnh', text)
        with patch('solver.LATEST_S', 1.0):
            text, _ = self.solve(manh=[(1.4, right('mạnh')), (1.4, None)])
        self.assertIsNone(text)
        self.assertLess(self.took, 1.15)

    def test_a_full_minute_is_tried_again_a_little_later(self):
        text, models = self.solve(manh=[(0, NoKeyLeft('manh', 'minute')), (.05, right('mạnh'))], nhe1=[(0, right('nhẹ'))], nhe2=[(1.4, right('nhẹ'))])
        self.assertIn('mạnh', text)
        self.assertEqual(models.count('manh'), 2)

    def test_the_strong_model_may_say_what_is_left_over(self):
        ask = 'Khóa học hai tháng thu 6,1 triệu, em được hỗ trợ học phí bao nhiêu?'
        steps = [{'ten': 'cung', 'la': 'học phí được hỗ trợ', 'tinh': 'min(6100000, 4500000)', 'kq': 4500000, 'don_vi': 'đồng'}]
        said = 'Bạn được hỗ trợ {cung}, phần vượt 1.600.000 đồng bạn tự trả. Theo [ND374 11.1], khóa dưới 3 tháng hỗ trợ tối đa 4,5 triệu đồng.'
        text, models = self.solve(ask, manh=[(.05, {**answer(said), 'phep': steps})])
        self.assertIn('1.600.000 đồng', text)
        self.assertEqual(models.count('manh'), 1)

    def test_the_strong_model_may_say_the_step_in_between(self):
        for ask, sum_, value, said in (
                ('Ông hưởng hưu từ năm 1990, tháng 6/2026 lĩnh 2,9 triệu. Nay được bao nhiêu?', "huu_tang_7_2026(2900000, 'co')", 3432000,
                 'Ông được {cung}. Theo [ND162 2.1], tăng 8% lên 3.132.000 đồng rồi cộng thêm 300.000 đồng.'),
                ('Vùng III, lương 95 triệu, em đóng thất nghiệp bao nhiêu?', 'tru_bhtn(95000000, 3)', 828000,
                 'Bạn đóng {cung}. Theo [VL 34.2], lương đóng chỉ tính tới 20 lần lương tối thiểu vùng (82,8 triệu đồng).')):
            steps = [{'ten': 'cung', 'la': 'khoản', 'tinh': sum_, 'kq': value, 'don_vi': 'đồng'}]
            text, models = self.solve(ask, manh=[(.05, {**answer(said), 'phep': steps})])
            self.assertIn(said.split('}')[1][-25:], text or '', self.logs)
            self.assertEqual(models.count('manh'), 1)
        wrong = said.replace('82,8', '88,2')
        text, _ = self.solve(ask, manh=[(.05, {**answer(wrong), 'phep': steps})])
        self.assertNotIn('88,2', text or '')

    def test_a_rise_written_as_a_factor_and_the_pay_ceiling_are_known_numbers(self):
        steps = [{'ten': 'tang', 'la': 'sau khi tăng', 'tinh': '4100000 * 1.08', 'kq': 4428000, 'don_vi': 'đồng'}]
        text, models = self.solve('Hưu tháng 6/2026 của mẹ em 4,1 triệu, nghỉ từ 2015. Tăng 8% thì được bao nhiêu?', manh=[(.05, {**answer('Mẹ bạn được {tang}, theo [ND162 2.1].'), 'phep': steps})])
        self.assertIn('4.428.000 đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1)
        steps = [{'ten': 'tru', 'la': 'bị trừ', 'tinh': 'tru_luong(71000000, 2530000, 2)', 'kq': 6023000, 'don_vi': 'đồng'}]
        text, models = self.solve('Lương em 71 triệu, vùng II, tháng 12/2026 bị trừ bảo hiểm bao nhiêu?', manh=[(.05, {**answer('Bạn bị trừ {tru}, theo [BHXH 31.1.đ]; phần bảo hiểm xã hội chỉ tính tới trần 50.600.000 đồng.'), 'phep': steps})])
        self.assertIn('50.600.000 đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1)

    def test_what_the_asker_said_is_not_taken_for_a_number_of_emily(self):
        # 16,4 × 1.000.000 trong máy ra 16399999,999999998; 38 năm là 36 năm cộng 2 năm đóng thêm.
        turns = [('Em là nam, đủ tuổi thì có 36 năm đóng, em đóng thêm đúng 2 năm rồi nghỉ. Bình quân 15 triệu.', 'Bạn có 38 năm đóng, lương hưu là 11.250.000 đồng.'),
                 ('Bình quân chốt lại là 16,4 triệu.', 'Lương hưu là 12.300.000 đồng, bằng 75% của 16.400.000 đồng.')]
        steps = [{'ten': 'huu', 'la': 'lương hưu', 'tinh': "luong_huu('nam', 38*12, 16400000, 0)", 'kq': 12300000, 'don_vi': 'đồng'}]
        said = 'Lương hưu mỗi tháng vẫn là {huu}. Theo [BHXH 66.1.b], 38 năm đóng đã đạt tối đa 75% của 16.400.000 đồng.'
        text, models = self.solve('Em xem lại, tháng nghỉ là tháng 11 chứ không phải tháng 10. Lương hưu mỗi tháng bao nhiêu?', turns, manh=[(.05, {**answer(said), 'phep': steps})])
        self.assertIn('12.300.000 đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1, self.logs)

    def test_every_insurance_asked_about_is_answered(self):
        ask = 'Em làm hai nơi, ký với quán trước rồi tới kho. Em đóng BHXH, BHYT và BHTN theo nơi nào?'
        half = {'tinh': True, 'ho_so': '', 'ly_le': '', 'phep': [], 'tra_loi': 'Bạn đóng BHXH và BHTN theo hợp đồng với quán vì ký trước, theo [BHXH 2.5.a] và [VL 31.1].'}
        whole = {**half, 'tra_loi': 'Bạn đóng cả BHXH, BHYT và BHTN theo hợp đồng với quán vì ký trước, theo [BHXH 2.5.a] và [VL 31.1].'}
        text, models = self.solve(ask, manh=[(0, half), (.05, whole)])
        self.assertIn('BHYT', text or '', self.logs)
        self.assertEqual(models.count('manh'), 2, self.logs)
        text, models = self.solve('Lương em 10 triệu, BHXH, BHYT, BHTN trừ đủ rồi. Công ty nợ BHXH thì em có được chốt sổ không?', manh=[(0, half)])
        self.assertEqual(models.count('manh'), 1, self.logs)

    def test_a_list_sharing_one_unit_is_what_the_asker_said(self):
        steps = [{'ten': 'bq', 'la': 'bình quân', 'tinh': '(7000000 + 9000000 + 11000000 + 14000000) / 4', 'kq': 10250000, 'don_vi': 'đồng'}]
        text, models = self.solve('Bốn tháng lương em lần lượt 7, 9, 11 và 14 triệu. Bình quân bao nhiêu?', manh=[(.05, {**answer('Bình quân là {bq}, theo [BHXH 72.1].'), 'phep': steps})])
        self.assertIn('10.250.000 đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1, self.logs)

    def test_years_rounded_for_a_withdrawal_may_be_said(self):
        steps = [{'ten': 'rut', 'la': 'rút một lần', 'tinh': 'rut_mot_lan(3*12+2, 3*12+2, 8000000)', 'kq': 92000000, 'don_vi': 'đồng'}]
        said = 'Bạn được {rut}. Theo [BHXH 70.3], 2 tháng lẻ chuyển sang phần sau 2014 nên phần ấy tính là 3,5 năm.'
        text, models = self.solve('Em đóng 38 tháng trước 2014, 38 tháng từ 2014, bình quân 8 triệu. Rút một lần được bao nhiêu?', manh=[(.05, {**answer(said), 'phep': steps})])
        self.assertIn('3,5 năm', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1, self.logs)

    def test_not_retiring_early_is_not_retiring_early(self):
        steps = [{'ten': 'huu', 'la': 'lương hưu', 'tinh': "luong_huu('nu', 372, 10000000, 0)", 'kq': 7500000, 'don_vi': 'đồng'}]
        reply = {**answer('Dì bạn được {huu}, theo [BHXH 66.1.a].'), 'phep': steps, 'ho_so': 'Dì (nữ), đóng 31 năm, bình quân 10.000.000 đồng, không nghỉ sớm.'}
        text, models = self.solve('Dì em nghỉ đúng tuổi, đóng 31 năm, bình quân 10 triệu. Lương hưu bao nhiêu?', manh=[(.05, reply)])
        self.assertIn('7.500.000 đồng', text or '', self.logs)
        self.assertEqual(models.count('manh'), 1, self.logs)

    def test_the_cap_on_a_direct_refund_has_no_function_to_call(self):
        steps = [{'ten': 'tran', 'la': 'trần', 'tinh': '0.5 * 2530000', 'kq': 1265000, 'don_vi': 'đồng'},
                 {'ten': 'cung', 'la': 'được hoàn', 'tinh': 'min(quy_tra(5000000, 80), tran)', 'kq': 1265000, 'don_vi': 'đồng'}]
        ask = 'Em tự vào nằm viện nơi không có hợp đồng bảo hiểm y tế, hết 5 triệu, thẻ 80%. Được hoàn bao nhiêu?'
        text, models = self.solve(ask, manh=[(.05, {**answer('Bạn được hoàn {cung}, theo [ND188 57.1].'), 'phep': steps})])
        self.assertIn('1.265.000 đồng', text or '')
        self.assertEqual(models.count('manh'), 1)

    def test_a_number_explained_in_the_answer_is_not_a_mistake_of_the_strong_model(self):
        ask = 'Đợt này viện phí trong phạm vi 40 triệu, thẻ 80%, đủ 5 năm liên tục, trước đó em đã cùng chi trả 12 triệu. Em trả bao nhiêu?'
        said = 'Bạn chỉ phải trả {cung}. Theo [YT 22.1.d], bạn cùng trả cho đủ 6 lần mức tham chiếu (15.180.000 đồng) trong năm rồi quỹ trả hết.'
        steps = [{'ten': 'thieu', 'la': 'còn thiếu', 'tinh': 'con_thieu_6_thang(12000000, 2530000, 2530000)', 'kq': 3180000, 'don_vi': 'đồng'},
                 {'ten': 'cung', 'la': 'người bệnh cùng trả', 'tinh': 'cung_tra_du_5_nam(40000000, 80, thieu)', 'kq': 3180000, 'don_vi': 'đồng'}]
        text, models = self.solve(ask, manh=[(.05, {**answer(said), 'phep': steps})])
        self.assertIn('15.180.000 đồng', text)
        self.assertEqual(models.count('manh'), 1)
        text, _ = self.solve(ask, manh=[(.05, {**answer(said.replace('15.180.000', '15.810.000')), 'phep': steps})])
        self.assertNotIn('15.810.000', text or '')

    def test_a_certain_mistake_of_the_strong_model_is_sent_back(self):
        wrong = answer('Bạn được 99.000.000 đồng, theo [LD 47.1].')
        text, models = self.solve(manh=[(0, wrong), (.05, {'tra_loi': 'Bạn được {a} (sửa), theo [LD 47.1].'})])
        self.assertIn('108.000.000 đồng (sửa)', text)
        self.assertIn('Bản mạnh bị trả lại', self.logs)

    def test_a_doubt_is_dropped_when_the_strong_model_stands_by_its_answer(self):
        # 77 không ai nói: chỉ là điều đáng ngờ. Mô hình đọc lý do rồi vẫn giữ thì nghe theo nó.
        doubtful = answer('Bạn được {a}, theo [LD 47.1].', '54000000*77/77*2', 108000000)
        text, models = self.solve(manh=[(0, doubtful), (.05, doubtful)])
        self.assertIn('108.000.000 đồng', text)
        self.assertEqual(models.count('manh'), 2)

    def test_two_first_readings_with_the_same_doubt_prove_nothing(self):
        # Gửi thêm lượt thứ hai vì chậm: cùng mô hình nên hay sai giống nhau, chưa bản nào được đọc lý do.
        doubtful = answer('Bạn được {a}, theo [LD 47.1].', '54000000*77/77', 54000000)
        text, _ = self.solve(manh=[(.35, doubtful), (.05, doubtful), (.05, right('sửa')), (.05, right('sửa'))])
        self.assertIn('sửa', text)

    def test_a_doubtful_strong_answer_does_not_wait_for_silent_light_models(self):
        doubtful, changed = (answer('Bạn được {a}, theo [LD 47.1].', f'54000000*{by}/{by}*{times}', 54000000 * times) for by, times in ((77, 2), (79, 3)))
        text, _ = self.solve(manh=[(0, doubtful), (0, changed), (0, answer('Bạn được {a}, theo [LD 47.1].', '54000000*83/83*4', 216000000))])
        self.assertIsNotNone(text)
        self.assertLess(self.took, .7)

    def test_a_doubt_is_dropped_when_a_light_model_agrees(self):
        doubtful = answer('Bạn được {a}, theo [LD 47.1].', '54000000*77/77*2', 108000000)
        text, _ = self.solve(manh=[(0, doubtful)], nhe1=[(.1, right('nhẹ'))])
        self.assertIn('108.000.000 đồng', text)
        self.assertLess(self.took, .3)

    def test_a_doubtful_strong_answer_beats_nothing(self):
        doubtful = answer('Bạn được {a}, theo [LD 47.1].', '54000000*77/77*2', 108000000)
        text, _ = self.solve(manh=[(0, doubtful)])
        self.assertIn('108.000.000 đồng', text)

    def test_a_certain_mistake_is_never_said(self):
        wrong = answer('Bạn được 99.000.000 đồng, theo [LD 47.1].')
        text, _ = self.solve(manh=[(0, wrong)] * 5)
        self.assertIsNone(text)

    @patch('solver.NOTHING_S', .2, create=True)
    def test_a_general_question_does_not_wait_out_a_slow_strong_model(self):
        # Đo 24/12: hỏi "hồ sơ gồm những gì" mà bản mạnh chậm 7 giây thì lời đáp viết sẵn phải nằm chờ.
        slow = dict(manh=[(.45, NOTHING), (.45, NOTHING)], nhe1=[(.02, NOTHING)], nhe2=[(.02, NOTHING)])
        self.assertIsNone(self.solve('Hồ sơ hưởng lương hưu gồm những gì?', **slow)[0])
        self.assertLess(self.took, .35)
        # Hỏi con số, hoặc chỉ một bản nhẹ bảo không có gì để tính, thì vẫn đợi bản mạnh.
        for ask, nhe2 in ((ASK, NOTHING), ('Em bị sa thải thì có được trợ cấp thôi việc không?', right('nhẹ'))):
            text, _ = self.solve(ask, manh=[(.4, right('mạnh')), (1.4, None)], nhe1=[(.02, NOTHING)], nhe2=[(.02, nhe2)])
            self.assertIsNotNone(text)
            self.assertIn('mạnh', text)

    def test_the_strong_model_says_there_is_nothing_to_work_out(self):
        text, _ = self.solve(manh=[(.05, NOTHING)], nhe1=[(0, right('nhẹ'))])
        self.assertIsNone(text)
        self.assertLess(self.took, .3)

    def test_time_already_spent_looking_up_the_law_counts(self):
        text, _ = self.solve(late=.4, nhe1=[(0, right('nhẹ'))], nhe2=[(0, right('nhẹ'))])
        self.assertIn('nhẹ', text)
        self.assertLess(self.took, .3)

    def test_the_log_says_who_answered_and_how_long_it_took(self):
        self.solve(manh=[(.05, right('mạnh'))])
        self.assertRegex(self.logs, r'Lời đáp của manh sau \d+\.\d giây')


if __name__ == '__main__':
    unittest.main()
