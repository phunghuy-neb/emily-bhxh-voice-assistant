import json
import threading
import time
import unittest

import solver
from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock, patch

from law_sheet import CODE, KNOWN, LAWS, SHEET, cite, excerpts
from law_sums import evaluate
from solver import coded_laws, named_laws, problems, solve

TODAY = date(2026, 12, 24)


def step(name, sum_, value, unit='đồng'):
    return {'ten': name, 'la': 'khoản', 'tinh': sum_, 'kq': value, 'don_vi': unit}


class Llm:
    """Trả lần lượt các bản giải soạn sẵn và giữ lại lời hỏi."""

    def __init__(self, *replies):
        self.replies, self.asked, self.options = list(replies), [], []
        self.chat = self.completions = self

    def create(self, messages, **options):
        self.asked.append(messages)
        self.options.append(options)
        # Bản soạn dạng hàm dành cho lượt làm lại; máy bận thì lượt làm lại có thể vào trước lượt giải thứ hai.
        again = 'ban_giai_truoc' in messages[-1]['content']
        reply = self.replies.pop(next((index for index, item in enumerate(self.replies) if callable(item) == again), 0))
        if callable(reply):  # Lượt gọi lại về sau hai lượt đầu, như ngoài đời.
            time.sleep(.1)
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        return {'choices': [{'message': {'content': reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)}}]}


def run(question, *replies, turns=(), twins=1):
    llm = Llm(*replies)
    return solve(question, turns, llm, lambda *_: nullcontext(), TODAY, twins=twins), llm


def reply(text, *steps, **more):
    return {'tinh': True, 'ho_so': '', 'ly_le': '', 'phep': list(steps), 'tra_loi': text, **more}


class SolverTests(unittest.TestCase):
    ask = 'Em làm đủ 5 năm, đóng thất nghiệp 48 tháng, lương 54 triệu, công ty bỏ bộ phận. Được bao nhiêu?'

    def test_the_machine_fills_in_the_sum(self):
        text, llm = run(self.ask, reply('Bạn được {a}. Theo [LD 47.1], mỗi năm làm việc được một tháng lương nhưng ít nhất hai tháng.', step('a', 'mat_viec(54000000, 5*12, 48)', 108000000)))
        self.assertEqual(text, 'Bạn được 108.000.000 đồng. Theo khoản 1 Điều 47 Bộ luật Lao động số 45/2019/QH14, mỗi năm làm việc được một tháng lương nhưng ít nhất hai tháng.')
        self.assertEqual(len(llm.asked), 1)

    def test_a_unit_written_twice_is_said_once(self):
        text, _ = run(self.ask, reply('Bạn được {a} đồng, trong {b} tháng, theo [LD 47.1].', step('a', '2*54000000', 108000000), step('b', '4', 4, 'tháng')))
        self.assertTrue(text.startswith('Bạn được 108.000.000 đồng, trong 4 tháng, theo'), text)

    def test_a_slip_is_sent_back_once_with_the_reason(self):
        good = reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000))
        for bad in ('không phải JSON', reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*5400000', 10800000)),       # chép sai số
                    reply('Bạn được {a}, theo [LD 47.1].', step('a', 'mat_vie(54000000,60,48)', 1)),  # sai tên hàm
                    reply('Bạn được {b}, theo [LD 47.1].', step('a', '2*54000000', 108000000)),
                    reply('Bạn được 99.000.000 đồng, theo [LD 47.1].', step('a', '2*54000000', 108000000)),
                    reply('Bạn được {a}, theo [LD 999].', step('a', '2*54000000', 108000000)),
                    reply('Bạn được {a}.', step('a', '2*54000000', 108000000))):
            text, llm = run(self.ask, bad, good)
            self.assertIn('108.000.000 đồng', text or '', bad)
            self.assertEqual(len(llm.asked), 2)
        self.assertIn('bi_tra_lai_vi', llm.asked[1][-1]['content'])

    def test_a_right_number_written_inside_the_braces_is_accepted(self):
        for slot in ('{108.000.000}', '{108.000.000 đồng}', '{108.000.000} đồng'):
            text, llm = run(self.ask, reply(f'Bạn được {slot}, theo [LD 47.1].', step('a', '2*54000000', 108000000)))
            self.assertTrue(text.startswith('Bạn được 108.000.000 đồng, theo'), text)
            self.assertEqual(len(llm.asked), 1)
        wrong = reply('Bạn được {99.000.000 đồng}, theo [LD 47.1].', step('a', '2*54000000', 108000000))
        self.assertTrue(problems(wrong, [self.ask]))

    def test_a_whole_clause_or_article_of_the_sheet_may_be_cited(self):
        for code in ('[AT 49.2]', '[AT 49]', '[BHXH 66.1]'):
            self.assertEqual(problems(reply(f'Bạn được {{a}}, theo {code}.', step('a', '2*54000000', 108000000)), [self.ask]), [], code)
        for code in ('[AT 4]', '[BHXH 66.9]'):
            self.assertTrue(problems(reply(f'Bạn được {{a}}, theo {code}.', step('a', '2*54000000', 108000000)), [self.ask]), code)

    def test_a_rate_is_only_applied_through_a_function_of_the_law(self):
        said = ['khám hết 15 triệu trong phạm vi, thẻ 80%, lương 12 triệu, nghỉ 16 ngày, thai 12,5 tuần, năm nay đã nghỉ 28 ngày, đóng 14 năm 11 tháng']
        for sum_, value in (('12000000*0.6', 7200000), ('12000000*60/100', 7200000), ('12000000*50%', 6000000), ('12000000*0.75/24*16', 6000000), ('12000000*3/4', 9000000)):
            found = problems(reply('Trả {a}, theo [YT 22.1].', step('a', sum_, value)), said)
            self.assertTrue(any('hàm' in item for item in found), sum_)
        for sum_, value in (('cung_tra(15000000, 80)', 3000000), ('om_dau(12000000, 16, 179, 28, 1, 0)', 4250000), ('12000000/30*16', 6400000), ('12000000/24', 500000), ('ngay_nghi_mat_thai(12.5)', 20)):
            self.assertEqual(problems(reply('Trả {a}, theo [YT 22.1].', step('a', sum_, value)), said), [], sum_)

    def test_a_number_the_asker_has_corrected_is_not_used_again(self):
        said = ['em đóng 47 tháng, lương 54 triệu, làm 5 năm', 'em nhầm, 48 tháng mới đúng']
        used = reply('Bạn được {a}, theo [LD 46.1].', step('a', 'thoi_viec(54000000, 60, 47)', 40500000), da_sua=[{'cu': '47', 'moi': '48'}])
        self.assertTrue(any('47' in item for item in problems(used, said)))
        right = reply('Bạn được {a}, theo [LD 46.1].', step('a', 'thoi_viec(54000000, 60, 48)', 27000000), da_sua=[{'cu': '47 tháng', 'moi': '48 tháng'}])
        self.assertEqual(problems(right, said), [])

    def test_right_sums_with_wrong_words_are_only_reworded(self):
        first = reply('Không, bạn chỉ được {a}, theo [LD 47.1].', step('a', '2*54000000', 54000000))
        text, llm = run(self.ask, first, {'tra_loi': 'Bạn được {a}, theo [LD 47.1].'})
        self.assertTrue(text.startswith('Bạn được 108.000.000 đồng'), text)
        asked = json.loads(llm.asked[1][-1]['content'])
        self.assertEqual(asked['chi_viet_lai_loi_dap'], [{'ten': 'a', 'la': 'khoản', 'ket_qua': '108.000.000 đồng'}])

    def test_wrong_sums_are_worked_out_again(self):
        first = reply('Bạn được {a}, theo [LD 47.1].', step('a', '54000000*0.5', 27000000))
        text, llm = run(self.ask, first, reply('Bạn được {a}, theo [LD 47.1].', step('a', 'mat_viec(54000000, 60, 48)', 108000000)))
        self.assertTrue(text.startswith('Bạn được 108.000.000 đồng'), text)
        self.assertNotIn('chi_viet_lai_loi_dap', json.loads(llm.asked[1][-1]['content']))

    def test_two_failures_leave_it_to_the_old_way(self):
        bad = reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*5400000', 10800000))
        self.assertIsNone(run(self.ask, bad, bad, bad)[0])
        self.assertIsNone(run(self.ask, *[RuntimeError()] * 6)[0])

    def test_a_question_without_a_sum_is_not_answered_here(self):
        text, llm = run('Nộp hồ sơ ở đâu?', {'tinh': False})
        self.assertIsNone(text)
        self.assertEqual(len(llm.asked), 1)

    def test_numbers_may_come_from_any_turn_the_sheet_or_an_earlier_step(self):
        turns = [('Lương em 54 triệu', 'Bạn hỏi gì nhé?'), ('Đóng 14 năm 11 tháng, mẹ khám hết 8 triệu rưỡi', 'Tổng là 94.600.000 đồng.')]
        good = reply('{d} theo [LD 47.1].', step('a', 'con_om(54000000, 1)', 1687500), step('b', '179', 179, 'tháng'), step('c', '8500000 + 94600000', 103100000), step('d', '1687500*2', 3375000))
        self.assertEqual(problems(good, [said for turn in turns for said in turn]), [])
        wrong = reply('{a} theo [LD 47.1].', step('a', '54000000*255', 13770000000))
        self.assertIn('255', problems(wrong, ['lương 54 triệu'])[0])
        article = reply('{a} theo [LD 47.1].', step('a', '54000000*137', 7398000000))
        self.assertIn('137', problems(article, ['lương 54 triệu'])[0])  # Số của Điều 137, không phải số để tính.

    def test_spans_told_apart_may_be_added_up(self):
        said = ['Bố đóng 36 năm rồi làm thêm 2 năm nữa', 'à trước đó còn 5 tháng']
        for months in (456, 408, 461, 437):
            self.assertEqual(problems(reply('{a} theo [LD 47.1].', step('a', str(months), months, 'tháng')), said), [], months)
        self.assertTrue(problems(reply('{a} theo [LD 47.1].', step('a', '455', 455, 'tháng')), said))

    def test_a_slow_call_gets_a_second_one(self):
        good = reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000))
        gate, llm = threading.Event(), Llm(good, good)
        answer, calls = llm.create, []

        def create(**kwargs):
            calls.append(1)
            if len(calls) == 1:
                gate.wait(5)
            return answer(**kwargs)
        llm.create = create
        with patch('solver.HEDGE_S', 0.05):
            started = time.monotonic()
            text = solve(self.ask, (), llm, lambda *_: nullcontext(), TODAY, twins=1)
        self.assertLess(time.monotonic() - started, 2)
        gate.set()
        self.assertIn('108.000.000 đồng', text)
        self.assertEqual(len(calls), 2)

    def test_laws_written_out_in_full_are_read_back_as_codes(self):
        full = 'Theo điểm c khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15, còn hạn. Theo khoản 1 và khoản 2 Điều 39 Luật này, được 3 tháng.'
        self.assertEqual(coded_laws(full), 'Theo [VL 38.1.c], còn hạn. Theo [VL 39.1] và [VL 39.2], được 3 tháng.')
        self.assertEqual(named_laws(coded_laws(full)), full)
        self.assertEqual(coded_laws('Theo Điều 68 và khoản 1 Điều 89 Luật Bảo hiểm xã hội, có.'), 'Theo [BHXH 68] và [BHXH 89.1], có.')
        text, llm = run(self.ask, reply('Bạn được {a}. Theo khoản 1 Điều 47 Bộ luật Lao động, mất việc được mỗi năm một tháng lương.', step('a', '2*54000000', 108000000)),
                        turns=[('Hỏi trước', full)])
        self.assertIn('khoản 1 Điều 47 Bộ luật Lao động số 45/2019/QH14', text)
        self.assertEqual(len(llm.asked), 1)
        self.assertIn('[VL 38.1.c]', llm.asked[0][-1]['content'])

    def test_a_rate_the_machine_found_may_be_multiplied(self):
        said = ['bố đóng 38 năm, bình quân 12 triệu']
        for sum_ in ('12000000 * a / 100', '12000000 * 75 / 100'):
            self.assertEqual(problems(reply('Được {b}, tỷ lệ {a}, theo [BHXH 66.1].', step('a', 'ty_le_huu("nam", 456, 0)', 75, '%'), step('b', sum_, 9000000)), said), [], sum_)

    def test_a_multiple_behind_a_sum_may_be_told(self):
        good = reply('Được {a}, bằng 47,5 tháng lương hưu, theo [BHXH 89.2].', step('a', 'tuat_dang_huong_huu(3, 7200000)', 342000000))
        self.assertEqual(problems(good, ['chú mất tháng thứ 3, lương hưu 7,2 triệu']), [])

    def test_a_wrong_guess_is_not_carried_into_the_next_sum(self):
        carried = reply('Tổng {b}, theo [LD 47.1].', step('a', 'mat_viec(54000000, 60, 48)', 54000000), step('b', '54000000 + 94600000', 148600000))
        self.assertTrue(any('"a"' in item and '"b"' in item for item in problems(carried, [self.ask, 'thất nghiệp 94.600.000 đồng'])))
        named = reply('Tổng {b}, theo [LD 47.1].', step('a', 'mat_viec(54000000, 60, 48)', 108000000), step('b', 'a + 94600000', 202600000))
        self.assertEqual(problems(named, [self.ask, 'thất nghiệp 94.600.000 đồng']), [])

    def test_a_long_number_is_written_with_dots(self):
        text, _ = run(self.ask, reply('Bạn được 108000000 đồng, theo [LD 47.1].', step('a', '2*54000000', 108000000)))
        self.assertTrue(text.startswith('Bạn được 108.000.000 đồng, theo'), text)

    def test_a_side_sum_nobody_uses_is_left_out(self):
        good = step('a', 'mat_viec(54000000, 60, 48)', 108000000)
        for side in (step('lẻ', 'round(13/12*2)/9', 1), step('b', '54000000*0.5', 27000000), step('c', 'round((60 - 48)/12, 1)', 2)):
            text, llm = run(self.ask, reply('Bạn được {a}, theo [LD 47.1].', side, good))
            self.assertEqual(len(llm.asked), 1, side)
            self.assertIn('108.000.000', text)
        self.assertTrue(problems(reply('Bạn được {a}, theo [LD 47.1].', step('b', '54000000*0.5', 27000000), step('a', 'b * 4', 108000000)), [self.ask]))

    def test_a_near_miss_that_changes_no_comparison_is_let_through(self):
        said = ['tay nghề lương 14,4 triệu, suy giảm 81%, đóng 1 năm, em tưởng 5 triệu']
        sums = lambda guess: reply('Không, được {a}, theo [AT 49.2].', step('a', 'tai_nan_thang(81, 1, 14400000, 2530000)', guess))
        self.assertEqual(problems(sums(3137200), said), [])          # lệch chút, vẫn dưới 5 triệu
        self.assertTrue(problems(sums(5200000), said))                # nhẩm ra trên 5 triệu thì lời so sánh có thể ngược
        self.assertTrue(problems(sums(900000), said))                 # lệch xa là hiểu sai phép
        literal = reply('Được 3.137.200 đồng, theo [AT 49.2].', step('a', 'tai_nan_thang(81, 1, 14400000, 2530000)', 3137200))
        self.assertTrue(problems(literal, said))
        self.assertTrue(problems(reply('Không, chỉ được {a}, theo [VL 39.2].', step('a', 'thang_that_nghiep(48)', 3, 'tháng')), ['đóng 48 tháng']))

    def test_law_found_by_the_search_may_be_used_and_cited(self):
        found = [Mock(source_file='Nghị-định-374-2025-NĐ-CP.docx', dieu='Điều 19. Chấm dứt hưởng trợ cấp thất nghiệp', raw_text='Điều 19. Chấm dứt hưởng trợ cấp thất nghiệp 2. Trong thời hạn 03 ngày làm việc phải báo. a) Kèm bản sao.', spec=['source_file', 'dieu', 'raw_text']),
                 Mock(source_file='Luật-41-2024-QH15.docx', dieu='Điều 60. Dưỡng sức', raw_text='Điều 60. Dưỡng sức 4. Đi làm trước thì không được hưởng.', spec=['source_file', 'dieu', 'raw_text'])]
        good = {'tinh': True, 'phep': [], 'tra_loi': 'Không, bạn phải báo trong 3 ngày làm việc. Theo [ND374 19.2], quá hạn thì mất phần bảo lưu.'}
        llm = Llm(good)
        text = solve('Đợi có bản sao mới báo được không?', (), llm, lambda *_: nullcontext(), TODAY, found)
        self.assertIn('Theo khoản 2 Điều 19 Nghị định số 374/2025/NĐ-CP', text)
        self.assertIn('[BHXH 60.4]', llm.asked[0][0]['content'])
        unseen = {**good, 'tra_loi': good['tra_loi'].replace('ND374', 'ND283')}
        self.assertIsNone(solve('Đợi có bản sao mới báo được không?', (), Llm(unseen, unseen, unseen), lambda *_: nullcontext(), TODAY))

    def test_inner_names_never_reach_the_listener(self):
        for text in ('Được {a}, tính bằng hàm mat_viec, theo [LD 47.1].', 'Được {a}, theo phép tính trong [LD 47.1].'):
            self.assertTrue(problems(reply(text, step('a', '2*54000000', 108000000)), [self.ask]), text)

    def test_a_day_the_machine_found_may_be_told(self):
        good = reply('Bạn nghỉ đến hết ngày {a}, theo [BHXH 46.2].', step('a', 'ngay_cuoi("2026-12-28", 7)', '03/01/2027', 'ngày'))
        text, _ = run('Nghỉ 7 ngày từ 28/12 tới hôm nào?', good)
        self.assertTrue(text.startswith('Bạn nghỉ đến hết ngày 03/01/2027, theo'), text)
        for told in ('03/01/2027', '3/1/2027', 'ngày 3 tháng 1 năm 2027', 'năm 2027'):
            literal = reply(f'Bạn nghỉ đến hết {told}, theo [BHXH 46.2].', step('a', 'ngay_cuoi("2026-12-28", 7)', '03/01/2027', 'ngày'))
            self.assertEqual(problems(literal, ['Nghỉ 7 ngày từ 28/12 tới hôm nào?']), [], told)

    def test_a_rate_by_hand_is_let_through_the_second_time(self):
        by_hand = reply('Bạn đóng {a}, theo [BHXH 36.1].', step('a', '10000000 * 0.6', 6000000))
        text, llm = run('Lương 10 triệu, 60% là bao nhiêu?', by_hand, by_hand)
        self.assertEqual(len(llm.asked), 2)
        self.assertIn('6.000.000 đồng', text)

    def test_step_names_with_spaces_or_accents_still_work(self):
        text, llm = run(self.ask, reply('Bạn được {tiền công ty}, theo [LD 47.1].', step('tiền công ty', '2*54000000', 108000000)))
        self.assertIn('108.000.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_the_wrong_guess_may_not_stay_in_the_new_words(self):
        turns = [('Hiệu lực 19/10 thì sao?', 'Bạn nhận 12.000.000 đồng, bảo lưu 48 tháng.')]
        steps = [step('thang', 'thang_huong_thu("2026-08-20", "2026-10-21")', 2, 'tháng'), step('tien', '6000000 * thang', 12000000), step('giu', '72 - 12 * thang', 48, 'tháng')]
        first = reply('Không đổi, vẫn {tien} và {giu}, theo [VL 41.5].', *steps)
        stubborn = {'tra_loi': 'Không đổi, vẫn 12.000.000 đồng và 48 tháng, theo [VL 41.5].'}
        text, llm = run('Hiệu lực 21/10 thì sao? Em có 72 tháng, 6 triệu một tháng.', first, stubborn, {'tra_loi': 'Có đổi: bạn nhận {tien} và giữ {giu}, theo [VL 41.5].'}, turns=turns)
        self.assertTrue(text.startswith('Có đổi: bạn nhận 18.000.000 đồng và giữ 36 tháng'), text)

    def test_a_shortfall_is_told_without_the_minus(self):
        good = reply('Nhà bạn thiếu 1.273.000 đồng, theo [BHXH 95.1].', step('a', '2000000 - 473000 - 2800000', -1273000))
        self.assertEqual(problems(good, ['tiền 2 triệu, đóng 473.000 đồng và 2,8 triệu']), [])
        text, _ = run('tiền 2 triệu, đóng 473.000 đồng và 2,8 triệu', reply('Nhà bạn thiếu {a}, theo [BHXH 95.1].', step('a', '2000000 - 473000 - 2800000', -1273000)))
        self.assertTrue(text.startswith('Nhà bạn thiếu 1.273.000 đồng'), text)

    def test_rates_without_a_ceiling_may_be_multiplied(self):
        said = ['chọn mức 2,75 triệu, chuẩn nghèo 1,5 triệu, lương hưu 3,2 triệu, viện phí 3 triệu, thẻ 80%']
        for sum_, value in (('2750000*0.22', 605000), ('2750000*0.22 - 1500000*0.22*0.2', 539000), ('0.3*2530000', 759000), ('3000000*0.8', 2400000)):
            self.assertEqual(problems(reply('Được {a}, theo [BHXH 36.1].', step('a', sum_, value)), said), [], sum_)
        for sum_, value in (('3000000*0.8', 2400000), ('3000000*0.2', 600000)):
            self.assertTrue(problems(reply('Trả {a}, theo [YT 22.1].', step('a', sum_, value)), [*said, 'mẹ có 5 năm liên tục']), sum_)
        self.assertTrue(problems(reply('Trừ {a}, theo [BHXH 33.1].', step('a', '52000000*0.08', 4160000)), ['lương 52 triệu']))
        self.assertEqual(problems(reply('Trừ {a}, theo [BHXH 33.1].', step('a', '12000000*0.08', 960000)), ['lương 12 triệu']), [])

    def test_a_wrong_guess_behind_a_plain_sentence_needs_no_new_words(self):
        plain = reply('Cả nhà đóng {a}. Theo [ND188 6], người sau đóng ít dần.', step('a', 'bhyt_ho(1, 6, 2340000)', 317520))
        self.assertEqual(problems(plain, ['em tưởng phải tới 500 nghìn']), [])
        judged = reply('Không, cả nhà chỉ đóng {a}. Theo [ND188 6], người sau đóng ít dần.', step('a', 'bhyt_ho(1, 6, 2340000)', 317520))
        self.assertTrue(problems(judged, ['em tưởng phải tới 500 nghìn']))

    def test_a_result_told_before_is_worked_out_again(self):
        turns = [('Hưởng từ 20/8, hiệu lực 19/10, 72 tháng, 6 triệu một tháng', 'Bạn nhận 12.000.000 đồng, bảo lưu 48 tháng.')]
        good = reply('Có đổi: bạn nhận {tien}, theo [VL 41.5].', step('thang', 'thang_huong_thu("2026-08-20", "2026-10-21")', 3, 'tháng'), step('tien', '6000000 * thang', 18000000))
        for lazy in (reply('Không đổi, vẫn 12.000.000 đồng, theo [VL 41.5].'), reply('Không đổi, vẫn {a}, theo [VL 41.5].', step('a', '12000000', 12000000))):
            text, llm = run('À hiệu lực 21/10 cơ, đổi không?', lazy, good, turns=turns)
            self.assertTrue(text.startswith('Có đổi: bạn nhận 18.000.000 đồng'), text)
            self.assertIn('tính lại', llm.asked[1][-1]['content'])

    def test_months_between_two_dates_are_counted_by_the_machine(self):
        said = 'Hưởng từ 20/8/2026, hợp đồng hiệu lực 21/10/2026, 72 tháng, 6 triệu một tháng, nhận mấy tiền?'
        by_hand = reply('Bạn nhận {tien}, theo [VL 41.5].', step('tien', '6000000 * 2', 12000000))
        self.assertIn('thang_huong_thu', ' '.join(problems(by_hand, [said])))
        counted = reply('Bạn nhận {tien}, theo [VL 41.5].', step('thang', 'thang_huong_thu("2026-08-20", "2026-10-21")', 3, 'tháng'), step('tien', '6000000 * thang', 18000000))
        self.assertEqual(problems(counted, [said]), [])
        told = reply('Bạn nhận {tien}, theo [ND374 19.4].', step('tien', '6000000 * 2', 12000000))
        self.assertEqual(problems(told, ['Mỗi tháng 6 triệu, em đã nhận đủ 2 tháng, được bao nhiêu?']), [])

    def test_nothing_from_the_law_is_added_to_a_finished_function(self):
        twice = reply('Bà nhận {b}, theo [ND162 2.2].', step('a', 'huu_tang_7_2026(3300000, "co")', 3800000), step('b', 'a + 300000', 4100000))
        self.assertIn('đã gồm', ' '.join(problems(twice, ['bà nghỉ 1994, tháng 6 nhận 3,3 triệu'])))
        self.assertEqual(problems(twice, ['bà nghỉ 1994, tháng 6 nhận 3,3 triệu, con cho thêm 300 nghìn']), [])

    def test_the_salary_said_by_the_asker_is_not_a_copied_guess(self):
        both = reply('Tổng là {tong}, theo [LD 41.3].', step('em', '6000000 * thang', 12000000), step('anh', '12000000 * 5', 60000000), step('tong', 'em + anh', 72000000))
        both['phep'].insert(0, step('thang', 'thang_huong_thu("2026-08-20", "2026-10-21")', 3, 'tháng'))
        self.assertNotIn('tự nhẩm sai', ' '.join(problems(both, ['hưởng từ 20/8/2026, hiệu lực 21/10/2026, 6 triệu một tháng, lương anh 12 triệu'])))

    def test_sex_in_the_function_follows_the_person(self):
        aunt = reply('Cô bạn được {a}, theo [BHXH 66.1.a].', step('a', 'luong_huu("nam", 396, 10000000, 0)', 7100000))
        aunt['ho_so'] = 'Cô ruột đóng 33 năm, bình quân 10 triệu.'
        self.assertIn('nữ', ' '.join(problems(aunt, ['cô ruột em đóng 33 năm, bình quân 10 triệu'])))

    def test_a_ceiling_may_be_told_next_to_the_right_number(self):
        steps = step('t', '75 - 4', 75, '%')
        text, llm = run('Cô em 75% trừ 4% còn mấy, có đúng không?', reply('Không, còn {t}, theo [BHXH 66.3].', steps), {'tra_loi': 'Cô bạn còn {t}: tối đa 75% rồi giảm 4%, theo [BHXH 66.3].'})
        self.assertEqual(len(llm.asked), 2)
        self.assertTrue(text.startswith('Cô bạn còn 71%'), text)

    def test_quotes_inside_a_function_do_not_break_the_reply(self):
        from solver import parsed
        raw = '{"tinh": true, "phep": [{"ten": "a", "la": "lương", "tinh": "luong_huu("nu", 396, 10000000, 30)", "kq": 7000000, "don_vi": "đồng"}], "tra_loi": "Được {a}, theo [BHXH 66.1]."}'
        self.assertEqual(parsed(raw)['phep'][0]['tinh'], "luong_huu('nu', 396, 10000000, 30)")
        self.assertEqual(parsed('{"a": "b"} thừa'), {'a': 'b'})
        with self.assertRaises(ValueError):
            parsed('{"a": "b')

    def test_a_second_try_is_not_word_for_word_the_first(self):
        text, llm = run('Lương 10 triệu, 30% là bao nhiêu?', '{"tinh": true, "ho_so": "Lương', reply('Được {a}, theo [LD 47.1].', step('a', '10000000 * 0.3', 3000000)))
        self.assertIn('3.000.000 đồng', text)
        self.assertNotEqual(llm.options[0]['temperature'], llm.options[1]['temperature'])

    def test_a_passage_without_its_article_number_is_still_quoted(self):
        from types import SimpleNamespace as NS
        from law_sheet import excerpts
        way = NS(source_file='Luật-84-2015-QH13.doc', dieu='Chưa xác định', raw_text='2. Trường hợp người lao động bị tai nạn khi đi từ nơi ở đến nơi làm việc hoặc từ nơi làm việc về nơi ở theo tuyến đường và thời gian hợp lý, nếu do lỗi của người khác gây ra hoặc không xác định được người gây ra tai nạn thì người sử dụng lao động trợ cấp cho người lao động theo quy định tại khoản 5 Điều 38 của Luật này.')
        text, codes, _ = excerpts([way])
        self.assertIn('[AT 39.2]', codes)
        self.assertIn('tuyến đường và thời gian hợp lý', text)

    def test_a_passage_across_two_articles_is_split(self):
        from types import SimpleNamespace as NS
        from law_sheet import excerpts
        both = NS(source_file='Luật-84-2015-QH13.doc', dieu='Chưa xác định', raw_text='Trợ cấp phục vụ\nNgười lao động bị suy giảm khả năng lao động từ 81% trở lên mà bị liệt cột sống hoặc mù hai mắt hoặc cụt, liệt hai chi hoặc bị bệnh tâm thần thì ngoài mức hưởng quy định tại Điều 49 của Luật này, hằng tháng còn được hưởng trợ cấp phục vụ bằng mức lương cơ sở.\nTrợ cấp khi người lao động chết do tai nạn lao động, bệnh nghề nghiệp\nThân nhân người lao động được hưởng trợ cấp một lần bằng ba mươi sáu lần mức lương cơ sở tại tháng người lao động bị chết và được hưởng chế độ tử tuất theo quy định của Luật bảo hiểm xã hội khi thuộc một trong các trường hợp sau đây:')
        text, codes, _ = excerpts([both])
        self.assertTrue({'[AT 52]', '[AT 53]'} <= codes, codes)
        self.assertIn('ba mươi sáu lần', next(line for line in text.splitlines() if line.startswith('[AT 53]')))

    def test_turns_that_correct_or_suppose_are_marked(self):
        turns = [('Em làm 47 tháng', 'Vâng.'), ('À em nhìn nhầm, 48 tháng chứ không phải 47', 'Vâng.'), ('Giả sử làm 60 tháng thì sao?', 'Vâng.')]
        _, llm = run('Tính theo chuyện thật thôi, được mấy?', {'tinh': False}, turns=turns)
        said = json.loads(llm.asked[0][-1]['content'])['lich_su']
        self.assertNotIn('luu_y', said[0])
        self.assertIn('số mới', said[1]['luu_y'])
        self.assertIn('giả sử', said[2]['luu_y'])

    def test_a_corrected_date_is_not_used_again(self):
        stale = reply('Bạn nhận {a}, theo [VL 41.5].', step('a', 'thang_huong_thu("2026-08-20", "2026-10-19")', 2, 'tháng'), da_sua=[{'cu': '19/10', 'moi': '21/10'}])
        self.assertIn('đã sửa', ' '.join(problems(stale, ['hưởng từ 20/8/2026, hiệu lực 19/10', 'nhầm, 21/10 mới đúng'])))

    def test_two_readings_that_agree_are_told_at_once(self):
        good = reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000))
        text, llm = run(self.ask, good, reply('Mất việc thì được {b}, theo [LD 47.1].', step('b', 'mat_viec(54000000, 60, 48)', 108000000)), twins=2)
        self.assertIn('108.000.000 đồng', text)
        self.assertEqual(len(llm.asked), 2)

    def test_two_readings_that_differ_are_judged_by_a_third(self):
        good = reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000))
        other = reply('Bạn được {a}, theo [LD 46.1].', step('a', 'thoi_viec(54000000, 60, 48)', 27000000))
        for first, second in ((good, other), (other, good)):
            text, llm = run(self.ask, first, second, good, twins=2)
            self.assertIn('108.000.000 đồng', text)
            self.assertIn('hai_ban_giai', llm.asked[2][-1]['content'])

    def test_the_old_reference_level_is_not_used_for_something_later(self):
        mixed = 'Em ốm từ tháng 12/2025 sang tháng 1/2026. Ông em mất tháng 9/2026, mai táng được bao nhiêu?'
        for said, file, amount in (('Ông em mất tháng 9/2026, mai táng được bao nhiêu?', '', '25.300.000'), ('Ông em mất tháng 3/2026, mai táng được bao nhiêu?', '', '23.400.000'),
                                   (mixed, 'Ông mất tháng 9/2026.', '25.300.000'), (mixed, 'Ông mất tháng 2/2026.', '23.400.000')):
            text, _ = run(said, reply('Mai táng {a}, theo [BHXH 85.2].', step('a', '10*2340000', 23400000), ho_so=file))
            self.assertIn(amount, text, said)

    def test_a_replaced_number_may_still_belong_to_someone_else(self):
        ask = ['Người thứ ba và thứ tư mỗi người mua 5 tháng.', 'Em nhầm, người thứ tư mua 2 tháng, người thứ ba vẫn 5 tháng. Tổng bao nhiêu?']
        fixed = {'da_sua': [{'cu': '5 tháng', 'moi': '2 tháng'}]}
        steps = step('a', 'bhyt_ho(3, 5, 2530000)', 341550), step('b', 'bhyt_ho(4, 2, 2530000)', 113850), step('c', 'a + b', 455400)
        self.assertEqual(problems({**reply('Tổng {c}, theo [ND188 6].', *steps), **fixed}, ask), [])
        self.assertIn('đã sửa', ' '.join(problems({**reply('Tổng {a}, theo [ND188 6].', step('a', 'bhyt_ho(4, 5, 2530000)', 284625)), **fixed}, ask)))

    def test_years_and_months_put_together_are_not_an_unfamiliar_number(self):
        good = reply('Mẹ bạn được {a}, theo [BHXH 66.1.a].', step('a', "luong_huu('nu', 223, 10000000, 0)", 5300000))
        self.assertEqual(problems(good, ['Mẹ em đóng 18 năm 7 tháng, bình quân 10 triệu.']), [])

    def test_a_result_below_zero_is_not_told_as_an_amount(self):
        bad = reply('Bạn tự trả {a}, theo [YT 22.4].', step('a', "9000000 - 6000000 * the_trai_tuyen(80, 'noi_tru_chuyen_sau')", -183000000))
        self.assertIn('quy_tra_tu_di', ' '.join(problems(bad, ['hóa đơn 9 triệu, trong phạm vi 6 triệu, thẻ 80%'])))
        minus = reply('Bạn tự trả {a}, theo [YT 22.4].', step('a', '6000000 - 9000000', -3000000))
        self.assertIn('âm', ' '.join(problems(minus, ['hóa đơn 9 triệu, trong phạm vi 6 triệu'])))
        less = reply('Lương hưu giảm {a}, theo [BHXH 66.3].', step('a', '6000000 - 9000000', -3000000))
        self.assertEqual(problems(less, ['trước 9 triệu, giờ 6 triệu']), [])

    def test_every_sick_rate_that_was_used_is_told(self):
        ask = ['Đóng 31 năm, lương 12 triệu, bệnh dài ngày, đã nghỉ 58 ngày trong năm, nay nghỉ thêm 6 ngày, chắc chỉ được 65%?']
        sick = step('a', 'om_dau(12000000, 6, 31*12, 58, 1, 0)', 2050000)
        self.assertIn('75%', ' '.join(problems(reply('Không, cả đợt bạn hưởng mức 65%, được {a}, theo [BHXH 45.3].', sick), ask)))
        self.assertEqual(problems(reply('Không, 2 ngày đầu hưởng 75%, 4 ngày sau 65%, cộng {a}, theo [BHXH 45.3].', sick), ask), [])

    def test_half_a_year_is_not_told_as_a_whole_year(self):
        ask = ['Mẹ em đóng 18 năm 6 tháng, bình quân 10 triệu.']
        pension = step('a', "luong_huu('nu', 18*12+6, 10000000, 0)", 5200000)
        self.assertIn('18,5 năm', ' '.join(problems(reply('Mẹ bạn được {a}. Theo [BHXH 66.1.a], 18 năm 6 tháng tính tròn 19 năm.', pension), ask)))
        self.assertEqual(problems(reply('Mẹ bạn được {a}. Theo [BHXH 66.1.a], 18 năm 6 tháng tính là 18,5 năm.', pension), ask), [])

    def test_earlier_results_that_still_hold_are_marked_for_adding_up(self):
        turns = [('Lương 54 triệu, mất việc được mấy?', 'Bạn được 108.000.000 đồng.'), ('Em nhầm, lương 50 triệu.', 'Bạn được 100.000.000 đồng.'), ('Giả sử lương 60 triệu thì sao?', 'Khi đó được 120.000.000 đồng.')]
        self.assertEqual(run('Cộng hai lượt đó?', reply('Tổng {a}, theo [LD 47.1].', step('a', '100000000 + 5000000', 105000000)), turns=[('Lương 50 triệu, mất việc được mấy?', 'Bạn được 100.000.000 đồng.'), ('Bỏ giả sử đó đi, còn chị em?', 'Chị bạn được 5.000.000 đồng.')])[0][:21], 'Tổng 105.000.000 đồng')
        _, llm = run('Cộng thêm 2 triệu nữa là mấy?', reply('Tổng {a}, theo [LD 47.1].', step('a', '100000000 + 2000000', 102000000)), turns=turns)
        self.assertEqual([turn.get('con_dung') for turn in json.loads(llm.asked[0][-1]['content'])['lich_su']], [None, True, None])

    def test_two_readings_that_share_an_unfamiliar_number_are_believed(self):
        ask = 'Em sảy thai, lương bình quân 12 triệu, nghỉ mấy đợt theo giấy thì được bao nhiêu?'
        odd = reply('Bạn được {a}, theo [BHXH 59.3].', step('a', 'thai_san(12000000, 0, 41.7)', 16680000))
        other = reply('Số tiền là {b}, theo [BHXH 59.3].', step('b', 'thai_san(12000000, 0, 41.7)', 16680000))
        text, llm = run(ask, odd, other, lambda: reply('Bạn được {a}, theo [BHXH 59.3].', step('a', '12000000', 12000000)), twins=2)
        self.assertIn('16.680.000 đồng', text)
        self.assertGreater(len(run(ask, odd, other)[1].asked), 1)

    def test_a_rate_with_its_ceiling_written_out_is_accepted(self):
        ask = ['bình quân 45 triệu, vùng III, đóng 60 tháng', 'nhà 4 người mua thẻ hộ gia đình, người thứ tư mua 5 tháng']
        self.assertEqual(problems(reply('Bạn được {a}, theo [VL 39.1].', step('a', 'min(45000000 * 0.6, 5 * 4140000)', 20700000)), ask), [])
        self.assertEqual(problems(reply('Người thứ tư đóng {b}, theo [ND188 6].', step('a', '2530000 * 0.045', 113850), step('b', 'a * 0.5 * 5', 284625)), ask), [])

    def test_hours_of_a_sick_day_are_left_to_the_function(self):
        ask = ['em đóng 31 năm, lương 12 triệu, nghỉ ốm 17 ngày và thêm 3 giờ của ca 8 giờ']
        for days in ('17.375', '17 + 3/8'):
            good = reply('Bạn nghỉ 17,5 ngày được {a}, theo [BHXH 45.2].', step('a', f'om_dau(12000000, {days}, 31*12, 0, 0, 0)', 6562500))
            self.assertEqual(problems(good, ask), [], days)

    def test_a_sick_rate_worked_out_by_hand_is_answered_with_the_function_to_call(self):
        said = problems(reply('Bạn được {a}, theo [BHXH 45.3].', step('a', '12000000 * 0.65 / 24 * 5', 1625000)), ['em đóng 31 năm, lương 12 triệu, ốm dài ngày nghỉ 5 ngày'])
        self.assertIn('om_dau(', ' '.join(said))

    def test_codes_joined_in_one_bracket_are_read(self):
        text, _ = run(self.ask, reply('Bạn được {a}. Theo [LD 47.1, 47.2], mỗi năm một tháng lương.', step('a', '2*54000000', 108000000)))
        self.assertIn('Theo khoản 1 và khoản 2 Điều 47 Bộ luật Lao động', text)
        self.assertNotIn('[', text)

    def test_half_a_day_or_year_more_is_not_an_unfamiliar_number(self):
        good = reply('Bạn được {a}, theo [BHXH 45.2].', step('a', 'om_dau(12000000, 17.5, 31*12, 0, 0, 0)', 6562500))
        self.assertEqual(problems(good, ['em đóng 31 năm, lương 12 triệu, nghỉ ốm 17 ngày và thêm 2 giờ của ca 8 giờ']), [])

    def test_one_reading_that_sees_a_sum_is_enough(self):
        text, _ = run(self.ask, {'tinh': False}, reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000)), twins=2)
        self.assertIn('108.000.000 đồng', text)
        self.assertIsNone(run('Nộp hồ sơ ở đâu?', {'tinh': False}, {'tinh': False}, twins=2)[0])

    def test_a_clause_nobody_gave_falls_back_to_its_article(self):
        text, llm = run(self.ask, reply('Bạn được {a}. Theo [LD 47.9] và [LD 47.1.đ], mỗi năm một tháng lương.', step('a', '2*54000000', 108000000)))
        self.assertIn('Theo Điều 47 và khoản 1 Điều 47 Bộ luật Lao động', text)
        self.assertEqual(len(llm.asked), 1)
        text, llm = run(self.ask, reply('Bạn được {a}. Theo [LD 47.1] và [LD 999], mỗi năm một tháng lương.', step('a', '2*54000000', 108000000)))
        self.assertIn('Theo khoản 1 Điều 47 Bộ luật Lao động số 45/2019/QH14, mỗi năm', text)

    def test_a_law_cited_earlier_in_the_talk_may_be_cited_again(self):
        turns = [('Trừ lương tối đa bao nhiêu?', 'Tối đa 3.000.000 đồng, theo khoản 3 Điều 103 Bộ luật Lao động số 45/2019/QH14.')]
        text, llm = run('Cộng thêm 1 triệu là mấy?', reply('Tổng {a}, theo [LD 103.3].', step('a', '3000000 + 1000000', 4000000)), turns=turns)
        self.assertTrue(text.startswith('Tổng 4.000.000 đồng, theo khoản 3 Điều 103'), text)
        self.assertEqual(len(llm.asked), 1)

    def test_results_told_earlier_are_trusted_until_something_changes(self):
        turns = [('Lương 54 triệu, mất việc được mấy?', 'Bạn được 108.000.000 đồng.')]
        good = reply('Tổng {a}, theo [LD 47.1].', step('a', '108000000 + 2000000', 110000000))
        self.assertEqual(len(run('Cộng 2 triệu nữa là mấy?', good, turns=turns)[1].asked), 1)
        self.assertEqual(len(run('Em nhầm, lương 50 triệu. Cộng 2 triệu nữa là mấy?', good, reply('Tổng {a}, theo [LD 47.1].', step('a', '2*50000000 + 2000000', 102000000)), turns=turns)[1].asked), 2)

    def test_a_total_of_the_sums_may_be_told_without_its_own_sum(self):
        good = reply('Ba khoản là {a}, {b}, tổng 464.380.000 đồng, theo [AT 53].', step('a', '11600000*30 + 36*2530000', 439080000), step('b', '10*2530000', 25300000))
        self.assertEqual(problems(good, ['lương 11,6 triệu']), [])

    def test_years_are_not_given_as_months_to_the_accident_function(self):
        bad = reply('Quỹ trả {a}, theo [AT 48].', step('a', 'tai_nan_mot_lan(14, 36, 9000000, 2530000)', 123035000))
        self.assertIn('NĂM', ' '.join(problems(bad, ['đóng đúng 3 năm, suy giảm 14%, lương 9 triệu'])))

    def test_a_calendar_month_is_not_thirty_days(self):
        for bad in ('ngay_cuoi("2026-07-03", 6*30)', 'ngay_cuoi("2026-07-03", 180)'):
            said = problems(reply('Chị nghỉ tới {a}, theo [BHXH 56.1].', step('a', bad, '29/12/2026', 'ngày')), ['bé sinh 03/07/2026, nghỉ tới khi đủ 6 tháng'])
            self.assertIn('them_thang', ' '.join(said))
        self.assertEqual(problems(reply('Chị nghỉ tới {a}, theo [BHXH 56.1].', step('a', 'them_thang("2026-07-03", 6)', '03/01/2027', 'ngày')), ['bé sinh 03/07/2026']), [])
        self.assertEqual(problems(reply('Bạn nghỉ tới {a}, theo [BHXH 43.1].', step('a', 'ngay_cuoi("2026-07-03", 180)', '29/12/2026', 'ngày')), ['ốm nghỉ 180 ngày từ 03/07/2026']), [])

    def test_the_fund_share_is_not_told_as_the_patient_share(self):
        ask = ['viện phí 9,5 triệu trong phạm vi, thẻ 80%, đúng tuyến']
        steps = step('q', 'quy_tra(9500000, 80)', 7600000), step('c', 'cung_tra(9500000, 80)', 1900000)
        for good in ('Quỹ trả {q}, bạn tự trả {c}, theo [YT 22.1.e].', 'Bạn chỉ phải trả {c}, còn {q} do quỹ bảo hiểm y tế trả, theo [YT 22.1.e].', 'Bạn được quỹ trả {q} và cùng trả {c}, theo [YT 22.1.e].'):
            self.assertEqual(problems(reply(good, *steps), ask), [], good)
        for bad in ('Quỹ trả {c}, bạn tự trả {q}, theo [YT 22.1.e].', 'Bạn phải trả 7.600.000 đồng, còn quỹ trả 1.900.000 đồng, theo [YT 22.1.e].'):
            self.assertIn('quỹ', ' '.join(problems(reply(bad, *steps), ask)), bad)

    def test_sick_days_over_the_new_year_are_counted_by_year(self):
        ask = ['Tháng 12 em nghỉ ốm 6 ngày, tháng 1 nghỉ tiếp 3 ngày, lương 12 triệu, đóng 31 năm, năm cũ đã nghỉ 58 ngày, bệnh dài ngày']
        whole = reply('Bạn được {a}, theo [BHXH 45.2].', step('a', 'om_dau(12000000, 9, 31*12, 58, 1, 0)', 3025000))
        self.assertIn('từng năm', ' '.join(problems(whole, ask)))
        split = reply('Bạn được {c}, theo [BHXH 45.2].', step('a', 'om_dau(12000000, 6, 31*12, 58, 1, 0)', 2050000), step('b', 'om_dau(12000000, 3, 31*12, 0, 1, 0)', 1125000), step('c', 'a + b', 3175000))
        self.assertEqual(problems(split, ask), [])
        self.assertEqual(problems(reply('Riêng tháng 12 bạn được {a}, theo [BHXH 45.2].', step('a', 'om_dau(12000000, 6, 31*12, 58, 1, 0)', 2050000)), ask), [])

    def test_an_amount_misread_twice_is_not_believed(self):
        ask = 'Lương ba tháng của em là 8,1 triệu, 9,3 triệu và 11,7 triệu, đi khám thai 2 ngày được bao nhiêu?'
        wrong = reply('Bạn được {a}, theo [BHXH 59.2].', step('a', '(8100000 + 9300000 + 1170000) / 3 / 24 * 2', 515833))
        right = reply('Bạn được {a}, theo [BHXH 59.2].', step('a', '(8100000 + 9300000 + 11700000) / 3 / 24 * 2', 808333))
        text, _ = run(ask, wrong, wrong, right, right, twins=2)
        self.assertIn('808.333 đồng', text)

    def test_monthly_pays_are_divided_by_how_many_there_are(self):
        ask = ['Em mới đóng ba tháng: 8,1 triệu, 9,3 triệu và 11,7 triệu, khám thai 2 ngày.']
        self.assertIn('chia cho 3', ' '.join(problems(reply('Bạn được {a}, theo [BHXH 59.2].', step('a', '(8100000 + 9300000 + 11700000) / 6 / 24 * 2', 404167)), ask)))
        self.assertEqual(problems(reply('Bạn được {a}, theo [BHXH 59.2].', step('a', '(8100000 + 9300000 + 11700000) / 3 / 24 * 2', 808333)), ask), [])

    def test_a_sum_written_inside_the_answer_is_worked_out(self):
        text, llm = run('Cộng 425.000 đồng với 1,1 triệu giúp em.', reply('Tổng là {425000 + 1100000}, theo [BHXH 59.2].'))
        self.assertTrue(text.startswith('Tổng là 1.525.000 đồng'), text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_missing_sum_may_be_added_when_asked_again(self):
        bad = reply('Không, sàn một ngày là {san}, theo [LD 99.3].')
        good = reply('Không, sàn một ngày là {san}, theo [LD 99.3].', step('san', '25500*8', 204000))
        text, llm = run('Vùng I, làm 8 giờ một ngày, trả 180.000 đồng một ngày ngừng việc được không?', bad, good)
        self.assertIn('204.000 đồng', text)
        self.assertEqual(len(llm.asked), 2)

    def test_a_point_nobody_checked_is_cited_by_its_clause(self):
        from law_sheet import excerpts
        clause = Mock(spec=['source_file', 'dieu', 'raw_text'], source_file='Nghị-định-99-2030-NĐ-CP.docx', dieu='Điều 7. Chấm dứt', raw_text='2. Bị chấm dứt khi: đ) Không báo tìm việc; e) Ra nước ngoài định cư.')
        _, codes, _ = excerpts([clause])
        self.assertEqual(solver._known_codes('Theo [ND99 7.2.e], bạn bị chấm dứt.', KNOWN | codes), 'Theo [ND99 7.2], bạn bị chấm dứt.')

    def test_a_table_cut_off_from_its_clause_says_so(self):
        from law_sheet import excerpts
        table = Mock(spec=['source_file', 'dieu', 'raw_text'], source_file='Nghị-định-99-2030-NĐ-CP.docx', dieu='Điều 7. Mức', raw_text='[BẢNG] Từ 11% đến 20%: 4 tháng lương cơ sở')
        self.assertIn('chưa rõ cho trường hợp nào', excerpts([table])[0])

    def test_a_list_the_law_refers_to_is_quoted_but_a_form_is_not(self):
        from law_sheet import excerpts, is_form
        area = Mock(spec=['source_file', 'dieu', 'raw_text'], source_file='Nghị-định-293-2025-NĐ-CP.docx', dieu='Phụ lục. DANH MỤC ĐỊA BÀN ÁP DỤNG MỨC LƯƠNG TỐI THIỂU TỪ NGÀY', raw_text='Vùng II gồm các phường An Bình, Hòa Lạc')
        self.assertIn('Vùng II gồm các phường An Bình', excerpts([area])[0])
        self.assertEqual(excerpts([area])[1], set())
        for title, form in ((area.dieu, False), ('Phụ lục I. DANH MỤC BỆNH CẦN CHỮA TRỊ DÀI NGÀY', False), ('Phụ lục. CÁC BIỂU MẪU', True), ('Phụ lục II. MẪU HỢP ĐỒNG LIÊN KẾT', True), ('Mẫu số 03', True), ('Phụ lục', True), ('PHỤ LỤC I. DANH MỤC HỒ SƠ BẮT BUỘC', True), ('Điều 11. Mức hỗ trợ', False)):
            self.assertEqual(is_form(title), form, title)

    def test_solver_reads_the_rules_that_fit_the_question(self):
        llm = Llm({'tinh': False}, {'tinh': False})
        solve('Em mang sổ bảo hiểm xã hội đi cầm cố được không?', [], llm, lambda _: nullcontext(), TODAY)
        self.assertIn('[BHXH 9.9]', llm.asked[0][0]['content'])
        self.assertNotIn('{rules}', llm.asked[0][0]['content'])

    def test_a_code_after_a_paper_reads_as_one_list(self):
        self.assertEqual(named_laws('Theo Công văn 2792 của BHXH Việt Nam và [ND158 3.2], hộ này chưa phải đóng.'),
                         'Theo Công văn 2792 của BHXH Việt Nam và khoản 2 Điều 3 Nghị định số 158/2025/NĐ-CP, hộ này chưa phải đóng.')

    def test_pay_of_past_years_is_brought_up_to_date_and_its_paper_cited(self):
        ask = 'Em đóng từ tháng 1/2015 đến tháng 12/2019 lương 5 triệu, từ tháng 1/2020 đến tháng 12/2023 lương 8 triệu, giờ rút một lần được bao nhiêu?'
        good = reply('Bạn rút được khoảng {rut}, tính trên lương bình quân đã nhân trượt giá {bq} theo Công văn 340 của BHXH Việt Nam và [BHXH 70.3].',
                     step('bq', 'binh_quan_truot_gia("2015-01", "2019-12", 5000000, "2020-01", "2023-12", 8000000)', 7532222),
                     step('thang', 'so_thang("2015-01", "2019-12", "2020-01", "2023-12")', 108, 'tháng'),
                     step('rut', 'rut_mot_lan(0, thang, bq)', 135580000))
        text, _ = run(ask, good)
        self.assertIsNotNone(text)
        self.assertIn('135.580.000 đồng', text)
        self.assertIn('Công văn 340 của BHXH Việt Nam', text)

    def test_a_paper_without_a_code_is_cited_by_its_name(self):
        question = 'Giấy giới thiệu đi giám định y khoa của công ty có hạn bao lâu? Mình lấy từ 3 tháng trước'
        good = reply('Giấy giới thiệu có giá trị {a} tính từ ngày ký, theo Phụ lục Thông tư 25/2025.', step('a', '3', 3, 'tháng'))
        text, llm = run(question, good)
        self.assertIn('theo Phụ lục Thông tư 25/2025', text or '')
        self.assertEqual(len(llm.asked), 1)
        # Văn bản không có trong những gì vừa đọc thì vẫn không được dẫn.
        text, llm = run(question, reply('Giấy giới thiệu có giá trị {a}, theo Phụ lục Thông tư 99/2025.', step('a', '3', 3, 'tháng')), good)
        self.assertIn('Thông tư 25/2025', text or '')
        self.assertEqual(len(llm.asked), 2)

    def test_code_from_a_chosen_rule_may_be_cited(self):
        self.assertNotIn('[BHXH 9.9]', KNOWN)
        good = {'tinh': True, 'phep': [], 'tra_loi': 'Không được, luật cấm cầm cố sổ bảo hiểm xã hội [BHXH 9.9]. Bạn giữ sổ để sau này hưởng chế độ.'}
        answer = solve('Em mang sổ bảo hiểm xã hội đi cầm cố được không?', [], Llm(good, dict(good)), lambda _: nullcontext(), TODAY)
        self.assertIn('khoản 9 Điều 9', answer)

    def test_how_much_needs_an_amount_or_a_question(self):
        ask = 'Vậy quỹ trả thêm bao nhiêu tiền?'
        vague = reply('Quỹ trả thêm cho phần suy giảm tăng thêm. Theo [LD 47.1], mức hưởng tính theo chênh lệch.')
        good = reply('Quỹ trả thêm {a}. Theo [LD 47.1], mức hưởng tính theo chênh lệch.', step('a', '2*54000000', 108000000))
        text, llm = run(ask, vague, good, turns=[('Lương em 54 triệu', 'Vâng.')])
        self.assertIn('108.000.000 đồng', text)
        self.assertEqual(len(llm.asked), 2)
        for fine in ('Chưa tính được số tiền vì còn thiếu số tháng, bạn cho mình biết số tháng đóng nhé, theo [LD 47.1].', 'Bạn không được khoản này, theo [LD 47.1] thì phải làm đủ một năm.'):
            self.assertEqual(len(run(ask, reply(fine))[1].asked), 1, fine)

    def test_enough_facts_must_be_shown_by_the_sum(self):
        ask = 'Lương em 54 triệu, đã đủ dữ kiện để tính tiền chưa?'
        text, llm = run(ask, reply('Đã đủ dữ kiện để tính rồi, theo [LD 47.1] thì lấy lương nhân số năm.'), reply('Chưa đủ, bạn cho mình biết số năm làm việc nhé, theo [LD 47.1].'))
        self.assertTrue(text.startswith('Chưa đủ'), text)
        self.assertEqual(len(llm.asked), 2)

    def test_a_question_about_the_whole_gets_the_total(self):
        ask = 'Em đóng 31 năm, lương 12 triệu, ốm 3 ngày tháng trước và 5 ngày tháng này. Tính cả đợt giúp em.'
        steps = step('a', 'om_dau(12000000, 3, 31*12, 0, 0, 0)', 1125000), step('b', 'om_dau(12000000, 5, 31*12, 0, 0, 0)', 1875000)
        text, llm = run(ask, reply('Tháng trước được {a}, tháng này {b}, theo [BHXH 45.2].', *steps))
        self.assertTrue(text.startswith('Cả đợt được 3.000.000 đồng. Tháng trước được 1.125.000 đồng'), text)
        self.assertEqual(len(llm.asked), 1)
        text, _ = run(ask, reply('Không, bạn hưởng 75% cả đợt. Theo [BHXH 45.2], tháng trước được {a}, tháng này {b}.', *steps))
        self.assertTrue(text.startswith('Không, bạn hưởng 75% cả đợt. Cả đợt được 3.000.000 đồng. Theo khoản 2'), text)
        whole = reply('Cả đợt được {c}, gồm {a} và {b}, theo [BHXH 45.2].', *steps, step('c', 'a + b', 3000000))
        self.assertEqual(run(ask, whole)[0].count('3.000.000'), 1)
        jobless = reply('Mỗi tháng {a}, cả đợt {b}, theo [VL 39.1].', step('a', 'that_nghiep_thang(20000000, 4)', 12000000), step('b', 'a * 5', 60000000))
        self.assertNotIn('Cả đợt được', run('Bình quân 20 triệu, vùng 4, hưởng 5 tháng, cả đợt được bao nhiêu?', jobless)[0])

    def test_opposite_conclusions_are_not_the_same_answer(self):
        in_time, late = reply('Hồ sơ của bạn còn hạn nộp, theo [BHXH 45.2].'), reply('Hồ sơ của bạn đã quá hạn, theo [BHXH 45.2].')
        self.assertFalse(solver._same(in_time, late))
        self.assertTrue(solver._same(late, reply('Bạn nộp trễ hạn rồi, theo [BHXH 45.2].')))
        self.assertTrue(solver._same(late, reply('Hồ sơ không còn hạn nộp, theo [BHXH 45.2].')))

    def test_each_amount_asked_about_is_told(self):
        ask = 'Mức bình quân là 10,2 triệu chứ không phải 9,6 triệu. Hai khoản đổi thế nào?'
        steps = step('a', 'thai_san(10200000, 7)', 71400000), step('b', '2*2*2530000', 10120000), step('c', 'a + b', 81520000)
        only_total = reply('Bạn nhận tổng {c}. Theo [BHXH 59.1], mức bình quân mới làm tiền nghỉ thay đổi.', *steps)
        both = reply('Tiền nghỉ lên {a}, khoản một lần vẫn {b}. Theo [BHXH 59.1], mức bình quân chỉ đổi tiền nghỉ.', *steps)
        text, llm = run(ask, only_total, both)
        self.assertIn('71.400.000 đồng', text)
        self.assertEqual(len(llm.asked), 2)
        self.assertEqual(len(run('Cộng hai khoản đó lại là bao nhiêu, sinh con 7 tháng lương 10,2 triệu?', only_total)[1].asked), 1)

    def test_when_time_runs_out_a_plain_answer_beats_none(self):
        gate, first = threading.Event(), reply('Bạn được {a}.', step('a', '2*54000000', 108000000))
        llm = Llm(first, first)
        answer = llm.create

        def create(**kwargs):
            if llm.asked:
                gate.wait(5)
            return answer(**kwargs)
        llm.create = create
        with patch('solver.ANSWER_S', .5), patch('solver.REPAIR_S', .1):
            text = solve(self.ask, (), llm, lambda *_: nullcontext(), TODAY, twins=1)
        gate.set()
        self.assertEqual(text, 'Bạn được 108.000.000 đồng.')

    def test_the_reference_level_follows_the_day_of_the_event(self):
        # Vòng 7: "2 * 2340000" cho bé sinh 15/09/2026 vì trong lời kể còn có "đóng từ tháng 4".
        said = 'Em sinh bé ngày 15/09/2026. Em đóng BHXH bắt buộc từ tháng 4 đến hết tháng 9/2026. Trợ cấp một lần là bao nhiêu?'
        text, llm = run(said, reply('Bạn được {a}, theo [BHXH 58.4].', step('a', '2 * 2340000', 4680000), ho_so='Sinh con 15/09/2026, đóng từ tháng 4 đến hết tháng 9/2026.'))
        self.assertIn('5.060.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)
        text, _ = run('Năm 2023 em bị tai nạn 12%, tháng 10/2026 giám định lại 24%. Quỹ trả thêm bao nhiêu?',
                      reply('Bạn được thêm {a}, theo [TT28 10.2.a].', step('a', 'giam_dinh_lai(12, 24, 2340000)', 14040000), ho_so='Năm 2023 tai nạn 12%. Tháng 10/2026 kết luận 24%.'))
        self.assertIn('15.180.000 đồng', text)
        text, _ = run('Bố em mất tháng 3/2026, đang hưởng lương hưu. Mai táng bao nhiêu?', reply('Gia đình được {a}, theo [BHXH 85.2].', step('a', '10 * 2340000', 23400000), ho_so='Bố mất tháng 3/2026.'))
        self.assertIn('23.400.000 đồng', text)

    def test_years_given_to_a_function_of_months_are_turned_into_months(self):
        said = 'Sổ em có 3 năm 5 tháng trước 2014 và 8 năm 2 tháng từ 2014, bình quân 8,2 triệu. Rút một lần được bao nhiêu?'
        text, _ = run(said, reply('Bạn được {a}, theo [BHXH 70.3].', step('a', 'rut_mot_lan(3, 98 + 5, 8200000)', 155800000)))
        self.assertIn('184.500.000 đồng', text)

    def test_an_exception_needs_someone_to_have_said_it(self):
        said = 'Bố em mất ngày 10/08/2026, đang hưởng lương hưu. Em trai 16 tuổi vẫn do mẹ nuôi. Em trai được tuất tháng bao nhiêu?'
        bad = reply('Em trai bạn được {a}, theo [BHXH 87.1].', step('a', 'tuat_thang(0, 1, 2530000)', 1771000))
        good = reply('Em trai bạn được {a}, theo [BHXH 87.1].', step('a', 'tuat_thang(1, 0, 2530000)', 1265000))
        text, llm = run(said, bad, bad, good)
        self.assertIn('1.265.000 đồng', text)
        self.assertEqual(len(llm.asked), 3)
        text, llm = run('Bố mẹ em đều đã mất, bố mất tháng 8/2026 khi đang hưởng lương hưu. Em trai 16 tuổi được tuất tháng bao nhiêu?', bad)
        self.assertIn('1.771.000 đồng', text)

    def test_an_orphan_is_recognised_however_it_is_told(self):
        alone = reply('Bé được {a}, theo [BHXH 87.1].', step('a', 'tuat_thang(0, 1, 2530000)', 1771000))
        for told in ('Mẹ bé qua đời hồi năm ngoái. Tháng 9/2026 tới lượt cha bé mất, đóng bắt buộc 18 năm. Bé 10 tuổi',
                     'Chú thím em cùng mất tháng 9/2026, mỗi người đóng bắt buộc 17 năm. Bé 10 tuổi',
                     'Cha bé mất tháng 9/2026, đóng bắt buộc 18 năm, mẹ thì mất trước đó. Bé 10 tuổi'):
            text, llm = run(told + ' được tuất tháng bao nhiêu?', alone)
            self.assertIn('1.771.000 đồng', text, told)
            self.assertEqual(len(llm.asked), 1, told)

    def test_support_already_used_up_is_not_given_again(self):
        turns = [('Em đã được hỗ trợ 117 tháng tới hết tháng 7. Em đóng một lượt cho tháng 8 đến hết tháng 10, chuẩn nghèo 1,5 triệu.', 'Vâng.')]
        ask = 'Sang tháng 11 em vẫn chọn 4,4 triệu, diện dân tộc thiểu số. Em nộp bao nhiêu?'
        bad = reply('Bạn nộp {a}, theo [ND159 5.1].', step('a', 'tu_nguyen(4400000, 1, 30, 1500000)', 869000))
        good = reply('Bạn nộp {a}, theo [ND159 5.2].', step('a', 'tu_nguyen(4400000, 1, 30, 1500000, 117 + 3)', 968000))
        text, llm = run(ask, bad, good, turns=turns)
        self.assertIn('968.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)  # máy tự đếm tiếp tới tháng đang hỏi

    def test_leave_counts_the_years_at_the_company(self):
        said = 'Em làm nghề nặng nhọc ở công ty đã đủ 15 năm, năm nay làm trọn 12 tháng, nghỉ 9 ngày phép, lương ngày 620.000 đồng. Công ty trả tiền phép bao nhiêu?'
        good = reply('Công ty trả bạn {b}, theo [LD 113.3].', step('a', "phep_nam('nang', 12, 15) - 9", 8, 'ngày'), step('b', 'a * 620000', 4960000))
        for days in ('14 - 9', "phep_nam('nang', 12, 0) - 9"):
            text, _ = run(said, reply('Công ty trả bạn {b}, theo [LD 113.3].', step('a', days, 5, 'ngày'), step('b', 'a * 620000', 3100000)), good)
            self.assertIn('4.960.000 đồng', text, days)

    def test_a_company_is_fined_twice_the_personal_amount(self):
        said = 'Công ty em chậm đóng bảo hiểm xã hội 200 triệu đồng. Công ty bị phạt khoảng bao nhiêu?'
        bad = reply('Công ty bị phạt khoảng {a}, theo [ND283 43.3].', step('a', '200000000 * 0.12', 24000000))
        good = reply('Công ty bị phạt từ {a} đến {b}, theo [ND283 43.3].', step('a', 'phat_cong_ty(200000000 * 12 / 100, 75000000)', 48000000), step('b', 'phat_cong_ty(200000000 * 15 / 100, 75000000)', 60000000))
        text, _ = run(said, bad, good)
        self.assertIn('từ 48.000.000 đồng đến 60.000.000 đồng', text)

    def test_paying_into_both_kinds_follows_article_102(self):
        said = 'Em đóng 3 năm, gồm cả bắt buộc và tự nguyện, mới ngừng 11 tháng. Em rút một lần được chưa?'
        text, llm = run(said, reply('Chưa, bạn mới ngừng 11 tháng. Theo [BHXH 70.1], phải đủ 12 tháng.'), reply('Chưa, bạn mới ngừng 11 tháng. Theo [BHXH 102.1], phải đủ 12 tháng.'))
        self.assertIn('Điều 102', text)

    def test_a_rate_is_not_an_amount_of_money(self):
        text, llm = run('Vậy tỷ lệ lương hưu của em là bao nhiêu?', reply('Tỷ lệ lương hưu của bạn là {a}, theo [BHXH 66.1].', step('a', "ty_le_huu('nu', 26*12+6, 18)", 65, '%')), turns=[('Em là nữ, đóng 26 năm 6 tháng, nghỉ sớm 18 tháng.', 'Vâng.')])
        self.assertIn('65%', text)
        self.assertEqual(len(llm.asked), 1)

    def test_converted_months_are_worked_out(self):
        said = 'Em có 3 năm 5 tháng trước 2014 và 8 năm 2 tháng từ 2014. Năm tháng lẻ tính vào đâu và quy ra bao nhiêu tháng bình quân?'
        good = reply('Năm tháng lẻ chuyển sang giai đoạn từ 2014, quy ra {a}. Theo [BHXH 70.3].', step('a', 'thang_binh_quan(41, 98)', 22.5, 'tháng'))
        text, _ = run(said, reply('Năm tháng lẻ được chuyển sang giai đoạn từ 2014, mỗi năm 2 tháng. Theo [BHXH 70.3].'), good)
        self.assertIn('22,5 tháng', text)

    def test_twenty_four_are_days_not_hours(self):
        bad = reply('Chồng bạn được {a}. Theo [BHXH 59.2], lấy bình quân chia cho 24 giờ.', step('a', 'chong_nghi_sinh(13200000, 10)', 5500000))
        text, _ = run('Chồng em nghỉ 10 ngày khi vợ sinh, bình quân 13,2 triệu. Được bao nhiêu?', bad, {'tra_loi': 'Chồng bạn được {a}. Theo [BHXH 59.2], lấy bình quân chia cho 24 ngày.'})
        self.assertIn('24 ngày', text)

    def test_a_guess_written_as_a_sum_does_not_spoil_the_reply(self):
        for guess in ('12800000 * 0.66', '8,448,000', '66%'):
            text, llm = run('Bình quân 12,8 triệu, được 66%, lương hưu bao nhiêu?', '{"tinh": true, "hoi": [], "ho_so": "", "phep": [{"ten": "a", "la": "x", "tinh": "12800000 * 66 / 100", "kq": ' + guess + ', "don_vi": "đồng"}], "tra_loi": "Bạn được {a}, theo [BHXH 66.1]."}')
            self.assertIn('8.448.000 đồng', text, guess)
            self.assertEqual(len(llm.asked), 1)

    def test_a_clause_changing_a_replaced_law_is_not_read(self):
        chunk = Mock(source_file='Bộ-luật-45-2019-QH14.docx', text='Điều 219. Sửa đổi, bổ sung một số điều của các luật có liên quan đến lao động\n1. Người lao động nghỉ hưu sớm...', content='Điều 219. Sửa đổi, bổ sung một số điều của các luật có liên quan đến lao động\n1. Người lao động nghỉ hưu sớm...')
        with patch('law_sheet._pieces', return_value=[('Bộ-luật-45-2019-QH14.docx', 'Điều 219. Sửa đổi, bổ sung một số điều của các luật có liên quan đến lao động', '1. Người lao động nghỉ hưu sớm.')]):
            self.assertEqual(excerpts([chunk])[1], set())

    def test_a_percentage_times_money_is_divided_by_a_hundred(self):
        text, llm = run('Em là nữ, đóng 26 năm 6 tháng, nghỉ sớm 17 tháng, bình quân 12,8 triệu. Lương hưu bao nhiêu?', reply('Bạn được {b}, theo [BHXH 66.3].', step('a', "ty_le_huu('nu', 318, 17)", 66, '%'), step('b', 'a * 12800000', 8448000)))
        self.assertIn('8.448.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_months_early_come_from_the_machine(self):
        said = 'Tháng 9/2026 em nghỉ việc lúc 55 tuổi 6 tháng, em là nữ, đóng 26 năm 6 tháng, suy giảm 68%. Tỷ lệ lương hưu của em là bao nhiêu?'
        good = reply('Tỷ lệ của bạn là {b}, theo [BHXH 66.3].', step('a', "thang_nghi_som('nu', '2026-09', 55*12+6)", 18, 'tháng'), step('b', "ty_le_huu('nu', 318, a)", 65, '%'))
        text, llm = run(said, reply('Tỷ lệ của bạn là {b}, theo [BHXH 66.3].', step('b', "ty_le_huu('nu', 318, 48)", 60, '%')), good)
        self.assertIn('65%', text)
        self.assertIn('thang_nghi_som', llm.asked[1][-1]['content'])

    def test_months_of_support_said_in_the_question_reach_the_function(self):
        said = 'Em được hỗ trợ 40%, chuẩn nghèo 1,5 triệu, chọn 4,4 triệu, đã được hỗ trợ 117 tháng tới hết tháng 7. Đóng một lượt cho 3 tháng 8, 9, 10 là bao nhiêu?'
        text, llm = run(said, reply('Bạn nộp {a}, theo [ND159 5.2].', step('a', 'tu_nguyen(4400000, 3, 40, 1500000)', 2508000)))
        self.assertIn('2.508.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_ride_is_worked_out_by_its_function(self):
        said = 'Con em chuyển viện bằng xe bệnh viện, một chiều 45 km, giá xăng phổ biến 21.000 đồng, hóa đơn xăng 20.500 đồng một lít. Quỹ trả bao nhiêu?'
        text, _ = run(said, reply('Quỹ trả {a}, theo [ND188 14.4].', step('a', '45 * 20500 * 0.2', 184500)), reply('Quỹ trả {a}, theo [ND188 14.4].', step('a', "van_chuyen('xe_vien', 45, 21000, 20500)", 369000)))
        self.assertIn('369.000 đồng', text)

    def test_a_total_told_before_is_not_added_to_its_own_part(self):
        turns = [('Bình quân thai sản 10,2 triệu. Tiền nghỉ sinh bao nhiêu?', 'Bạn được 66.260.000 đồng, gồm 61.200.000 đồng cho 6 tháng và trợ cấp một lần 5.060.000 đồng.')]
        good = reply('Tổng là {b}, theo [BHXH 58.4].', step('a', '2 * 2530000', 5060000), step('b', '61200000 + a', 66260000))
        text, _ = run('Cộng thêm trợ cấp một lần thì tổng là bao nhiêu?', reply('Tổng là {b}, theo [BHXH 58.4].', step('a', '2 * 2530000', 5060000), step('b', '66260000 + a', 71320000)), good, turns=turns)
        self.assertIn('66.260.000 đồng', text)
        turns = [(turns[0][0], 'Tổng tiền thai sản là 66.260.000 đồng, đã gồm trợ cấp một lần khi sinh.')]
        named = lambda text, total, value: reply(text, {**step('a', '2 * 2530000', 5060000), 'la': 'Trợ cấp một lần'}, step('b', f'{total} + a', value))
        text, _ = run('Cộng thêm trợ cấp một lần thì tổng là bao nhiêu?', named('Tổng là {b}, theo [BHXH 58.4].', 66260000, 71320000), reply('Tổng là {b}, theo [BHXH 58.4].', step('a', '2 * 2530000', 5060000), step('c', '10200000 * 6', 61200000), step('b', 'c + a', 66260000)), turns=turns)
        self.assertIn('66.260.000 đồng', text)

    def test_saying_what_is_missing_may_come_after_the_conclusion(self):
        text, llm = run('Kết luận lên 33% thì quỹ trả một lần hay hằng tháng, đã đủ dữ kiện để tính chưa?', reply('Quỹ sẽ trả hằng tháng. Theo [TT28 10.2], chưa đủ dữ kiện để tính, bạn cho mình biết lương đóng và số năm đóng quỹ nhé.'))
        self.assertIn('hằng tháng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_the_answer_does_not_speak_of_its_own_data(self):
        text, _ = run('Lương năm 2016 nhân hệ số bao nhiêu?', reply('Không có sẵn hệ số năm 2016 trong dữ liệu. Theo Công văn 340 của BHXH Việt Nam, hệ số công bố hằng năm.'),
                      reply('Hệ số là {a}. Theo Công văn 340 của BHXH Việt Nam, hệ số này dùng trong năm 2026.', step('a', 'he_so_truot_gia(2016)', 1.32, '')))
        self.assertIn('1,32', text)

    def test_leave_by_the_day_uses_the_right_divisor(self):
        said = 'Bình quân lương đóng của em là 10,2 triệu, em nghỉ khám thai 2 ngày. Được bao nhiêu?'
        text, _ = run(said, reply('Bạn được {a}, theo [BHXH 59.2].', step('a', 'thai_san(10200000, 0, 2)', 680000)), reply('Bạn được {a}, theo [BHXH 59.2].', step('a', 'kham_thai(10200000, 2)', 850000)))
        self.assertIn('850.000 đồng', text)

    def test_past_pay_is_averaged_by_the_function(self):
        said = 'Em đóng từ tháng 1/2016 đến tháng 12/2018 lương 6 triệu, từ tháng 1/2021 đến tháng 12/2022 lương 9 triệu. Rút một lần được bao nhiêu?'
        by_hand = reply('Bạn được {c}, theo [BHXH 70.3].', step('h', 'he_so_truot_gia(2016)', 1.32, ''), step('k', 'he_so_truot_gia(2021)', 1.07, ''), step('b', '(36 * 6000000 * h + 24 * 9000000 * k) / 60', 8604000), step('c', 'rut_mot_lan(0, 60, b)', 86040000))
        good = reply('Bạn được {c}, theo [BHXH 70.3].', step('b', "binh_quan_truot_gia('2016-01', '2018-12', 6000000, '2021-01', '2022-12', 9000000)", 8646000), step('c', 'rut_mot_lan(0, 60, b)', 86460000))
        text, _ = run(said, by_hand, good)
        self.assertIn('86.460.000 đồng', text)

    def test_an_amount_of_nothing_is_asked_again(self):
        text, _ = run('Em lương 9 triệu, nghỉ 2 ngày khám thai. Quỹ trả bao nhiêu?', reply('Quỹ trả {0} cho bạn. Theo [BHXH 59.2], tiền không vượt quá mức của luật.', step('a', 'kham_thai(9000000, 2)', 750000)), reply('Quỹ trả {a} cho bạn. Theo [BHXH 59.2], mỗi ngày bằng bình quân chia 24.', step('a', 'kham_thai(9000000, 2)', 750000)))
        self.assertIn('750.000 đồng', text)

    def test_one_payment_for_many_months_is_one_call(self):
        said = 'Em được hỗ trợ 40%, chuẩn nghèo 1,5 triệu, chọn 4,4 triệu, đã được hỗ trợ 117 tháng tới hết tháng 7. Đóng một lượt cho 3 tháng 8, 9, 10 là bao nhiêu?'
        split = reply('Bạn nộp {d}, theo [ND159 5.2].', step('a', 'tu_nguyen(4400000, 1, 40, 1500000, 117)', 836000), step('b', 'tu_nguyen(4400000, 1, 0, 0, 119)', 968000), step('d', 'a * 2 + b', 2640000))
        text, _ = run(said, split, reply('Bạn nộp {a}, theo [ND159 5.2].', step('a', 'tu_nguyen(4400000, 3, 40, 1500000, 118)', 2508000)))
        self.assertIn('2.508.000 đồng', text)

    def test_odd_months_are_converted_by_the_function(self):
        said = 'Em có 3 năm 5 tháng trước 2014 và 8 năm 2 tháng từ 2014. Năm tháng lẻ trước 2014 tính vào đâu và quy ra bao nhiêu tháng bình quân?'
        text, _ = run(said, reply('Tháng lẻ chuyển sang giai đoạn từ 2014, tính bằng {a}. Theo [BHXH 70.3].', step('a', '5', 5, 'tháng')), reply('Tháng lẻ chuyển sang giai đoạn từ 2014, quy ra {a}. Theo [BHXH 70.3].', step('a', 'thang_binh_quan(41, 98)', 22.5, 'tháng')))
        self.assertIn('22,5 tháng', text)

    def test_a_slow_service_gets_a_little_more_time(self):
        class Slow(Llm):
            def create(self, messages, **options):
                time.sleep(.3)
                return super().create(messages, **options)
        llm = Slow(reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000)))
        with patch('solver.ANSWER_S', .1), patch('solver.LATEST_S', 1), patch('solver.REPAIR_S', .01):
            self.assertIn('108.000.000', solve(self.ask, (), llm, lambda *_: nullcontext(), TODAY, twins=1))

    def test_one_time_pay_is_not_worked_out_by_hand(self):
        said = 'Em có 3 năm 5 tháng trước 2014 và 8 năm 2 tháng từ 2014, bình quân 8,2 triệu. Rút một lần được bao nhiêu?'
        by_hand = reply('Bạn được {c}, theo [BHXH 70.3].', step('a', '(41 - 5) * 1.5 / 12', 4.5, 'tháng'), step('b', '(98 + 5) * 2 / 12', 17.17, 'tháng'), step('c', 'a * 8200000 + b * 8200000', 177666667))
        good = reply('Bạn được {c}, theo [BHXH 70.3].', step('c', 'rut_mot_lan(41, 98, 8200000)', 184500000))
        text, _ = run(said, by_hand, by_hand, good)
        self.assertIn('184.500.000 đồng', text)

    def test_the_fund_share_uses_the_fund_function(self):
        said = 'Thẻ 80%, chi phí trong phạm vi 4,5 triệu, trợ cấp thất nghiệp thực nhận 21,6 triệu. Quỹ trả cộng tiền thất nghiệp là bao nhiêu?'
        text, _ = run(said, reply('Tổng là {t}, theo [YT 22.1].', {**step('q', 'cung_tra(4500000, 80)', 3600000), 'la': 'Quỹ BHYT trả'}, step('t', '21600000 + q', 25200000)))
        self.assertIn('25.200.000 đồng', text)

    def test_a_corrected_bill_replaces_the_first_one(self):
        turns = [('Em khám hết 370.000 đồng, thẻ 80%.', 'Quỹ trả hết.'), ('Bệnh viện sửa hóa đơn thành đúng 379.500 đồng. Quỹ trả bao nhiêu?', 'Quỹ trả 303.600 đồng.'), ('Lượt khác ở trạm y tế hết 550.000 đồng.', 'Quỹ trả hết.')]
        old = reply('Quỹ trả {a}, theo [YT 22.1].', step('a', 'quy_tra(370000, 80) + 550000', 920000))
        text, llm = run('Ghi sổ hai lượt thật, tổng quỹ trả bao nhiêu?', old, reply('Quỹ trả {a}, theo [YT 22.1].', step('a', 'quy_tra(379500, 80) + 550000', 853600)), turns=turns)
        self.assertIn('853.600 đồng', text)

    def test_a_result_is_not_told_as_zero(self):
        said = 'Em bị tai nạn khi làm việc công ty giao, suy giảm 14%, lương 12,5 triệu, không có lỗi. Công ty bồi thường tối thiểu thế nào?'
        bad = reply('Công ty phải trả bạn tối thiểu {0}. Theo [AT 38.4], không bị giảm xuống 40%.', step('a', 'cong_ty_tai_nan(14, 12500000)', 38750000))
        text, _ = run(said, bad, {'tra_loi': 'Công ty phải trả bạn tối thiểu {a}. Theo [AT 38.4] số 84/2015/QH13, không bị giảm xuống 40%.'})
        self.assertIn('38.750.000 đồng', text)
        self.assertEqual(text.count('84/2015/QH13'), 1)

    def test_the_asker_is_not_called_me(self):
        text, _ = run('Em nghỉ 11 tháng, rút một lần được chưa?', reply('Mình chưa được rút bảo hiểm xã hội một lần. Theo [BHXH 70.1], phải nghỉ đủ 12 tháng.'))
        self.assertTrue(text.startswith('Bạn chưa được rút'), text)

    def test_a_long_illness_is_kept_in_mind(self):
        said = 'Em đóng đủ 30 năm, lương 14,4 triệu, bệnh dài ngày, năm 2025 đã nghỉ đủ 60 ngày. Tháng 12/2025 nghỉ thêm 4 ngày thì được bao nhiêu?'
        text, _ = run(said, reply('Bạn được {a}, theo [BHXH 45.3].', step('a', 'om_dau(14400000, 4, 30*12, 60, 0, 0)', 1560000)))
        self.assertIn('1.560.000 đồng', text)

    def test_a_plain_illness_stays_plain(self):
        from solver import _put_right
        said = 'Em không phải bệnh dài ngày, lương 14,4 triệu, nghỉ 4 ngày.'
        kept = _put_right(reply('', step('a', 'om_dau(14400000, 4, 360, 60, 0, 0)', 0)), said)
        self.assertEqual(kept['phep'][0]['tinh'], 'om_dau(14400000, 4, 360, 60, 0, 0)')

    def test_the_better_card_group_is_used(self):
        turns = [('Em làm công ty, vừa được công nhận thuộc hộ cận nghèo. Đóng BHYT theo nhóm nào?', 'Theo nhóm người lao động.')]
        wrong = reply('Quỹ trả {a}, theo [YT 22.1].', step('a', '6400000 * 0.8', 5120000))
        right = reply('Quỹ trả {a}, theo [YT 22.1].', step('a', 'quy_tra(6400000, 95)', 6080000))
        text, _ = run('Em nằm viện đúng quy định, 6,4 triệu thuộc phạm vi BHYT. Quỹ trả bao nhiêu?', wrong, right, turns=turns)
        self.assertIn('6.080.000 đồng', text)
        supposed = reply('Quỹ trả {a}, theo [YT 22.1].', step('a', 'quy_tra(6400000, 80)', 5120000))
        text, llm = run('Giả sử em không thuộc hộ cận nghèo, 6,4 triệu trong phạm vi thì quỹ trả bao nhiêu?', supposed, turns=turns)
        self.assertIn('5.120.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_guessed_number_in_the_text_is_put_right_by_the_machine(self):
        said = 'Em đóng đủ 30 năm, lương 14,4 triệu, bệnh dài ngày, năm 2025 đã nghỉ đủ 60 ngày. Tháng 12/2025 nghỉ thêm 4 ngày thì được bao nhiêu?'
        text, llm = run(said, reply('Bạn được 1.332.500 đồng, theo [BHXH 45.3].', step('a', 'om_dau(14400000, 4, 30*12, 60, 1, 0)', 1332500)))
        self.assertIn('1.560.000 đồng', text)
        self.assertNotIn('1.332.500', text)
        self.assertEqual(len(llm.asked), 1)

    def test_thinking_does_not_cut_the_answer_short(self):
        _, llm = run(self.ask, reply('Bạn được {a}, theo [LD 47.1].', step('a', '2*54000000', 108000000)))
        self.assertGreaterEqual(llm.options[0]['max_tokens'], 4096)

    def test_leave_still_counts_the_years_after_a_correction(self):
        turns = [('Em làm nghề nặng nhọc ở công ty đã đủ 15 năm, năm nay làm trọn 12 tháng, nghỉ 9 ngày phép, lương ngày 620.000 đồng. Công ty trả bao nhiêu?', 'Công ty trả bạn 4.960.000 đồng.')]
        good = reply('Công ty trả bạn {b}, theo [LD 113.3].', step('a', "phep_nam('nang', 12, 15) - 11", 6, 'ngày'), step('b', 'a * 620000', 3720000))
        for steps in ([step('b', '3 * 620000', 1860000)], [step('p', '14', 14, 'ngày'), step('a', 'p - 11', 3, 'ngày'), step('b', 'a * 620000', 1860000)]):
            text, _ = run('Em xem lại sổ thì đã nghỉ 11 ngày chứ không phải 9. Vậy còn bao nhiêu?', reply('Công ty trả bạn {b} cho ngày phép chưa nghỉ, theo [LD 113.3].', *steps), good, turns=turns)
            self.assertIn('3.720.000 đồng', text)

    def test_support_is_counted_on_to_the_month_asked(self):
        from solver import _put_right
        turns = 'Em đã được hỗ trợ 117 tháng tới hết tháng 7. Em đóng một lượt cho tháng 8 đến hết tháng 10. '
        ask = 'Sang tháng 11 em vẫn chọn 4,4 triệu, diện dân tộc thiểu số. Em nộp bao nhiêu?'
        for said in ('tu_nguyen(4400000, 1, 30, 1500000, 119)', 'tu_nguyen(4400000, 1, 30, 1500000)'):
            self.assertEqual(_put_right(reply('', step('a', said, 0)), turns + ask, ask)['phep'][0]['tinh'], 'tu_nguyen(4400000, 1, 30, 1500000, 120)')

    def test_the_price_factor_comes_from_the_table(self):
        text, _ = run('Lương năm 2016 của em được nhân hệ số trượt giá bao nhiêu?', reply('Lương năm 2016 được nhân {a}. Theo [BHXH 73.2], hệ số này theo chỉ số giá.', {**step('a', '1.33', 1.33, ''), 'la': 'Hệ số trượt giá năm 2016'}))
        self.assertIn('1,32', text)

    def test_another_person_has_no_years_to_count(self):
        turns = [('Em làm điều kiện bình thường đã đủ 10 năm cùng công ty, đủ 12 tháng, đã nghỉ 10 ngày phép, lương ngày 850.000 đồng. Công ty trả tiền phép bao nhiêu?', 'Công ty trả bạn 3.400.000 đồng.')]
        chi = {**reply('Chị bạn được {b}, theo [LD 113.3].', step('a', "phep_nam('thuong', 8, 0)", 8, 'ngày'), step('b', 'a * 620000', 4960000)), 'ho_so': 'Chị làm việc bình thường đủ 8 tháng rồi thôi việc, chưa nghỉ phép.'}
        text, llm = run('Chị em làm công ty khác đủ 8 tháng rồi thôi việc, chưa nghỉ phép ngày nào, lương ngày 620.000 đồng. Chị được bao nhiêu?', chi, turns=turns)
        self.assertIn('4.960.000 đồng', text)
        both = {**reply('Tổng là {c}, theo [LD 113.3].', step('a', "(phep_nam('thuong', 12, 10) - 10) * 850000", 3400000), step('b', "phep_nam('thuong', 8, 0) * 620000", 4960000), step('c', 'a + b', 8360000)), 'ho_so': 'Em làm 10 năm, chị làm 8 tháng.'}
        text, again = run('Cộng tiền phép của em với chị là bao nhiêu?', both, turns=[*turns, ('Chị em làm công ty khác đủ 8 tháng, lương ngày 620.000 đồng.', 'Chị bạn được 4.960.000 đồng.')])
        self.assertIn('8.360.000 đồng', text)
        self.assertEqual((len(llm.asked), len(again.asked)), (1, 1))

    def test_months_counted_one_by_one_share_the_support_left(self):
        turns = [('Em thuộc hộ cận nghèo, chuẩn nghèo 1,5 triệu, chọn 4,4 triệu.', 'Vâng.')]
        ask = 'Em đã được hỗ trợ 118 tháng tới hết tháng 7. Nếu đóng một lượt cho tháng 8 đến hết tháng 10 thì nộp bao nhiêu?'
        split = reply('Bạn nộp {d}, theo [ND159 5.2].', *(step(name, 'tu_nguyen(4400000, 1, 40, 1500000)', 836000) for name in 'abc'), step('d', 'a + b + c', 2508000))
        text, llm = run(ask, split, turns=turns)
        self.assertIn('2.640.000 đồng', text)  # chỉ còn 2 tháng được hỗ trợ
        self.assertEqual(len(llm.asked), 1)

    def test_leaving_early_is_taken_off_the_rate(self):
        said = 'Em nữ, 55 tuổi 6 tháng, tháng 9/2026 nghỉ hưu sớm do suy giảm 68%, đóng 26 năm 6 tháng. Tỷ lệ lương hưu bao nhiêu?'
        bad = {**reply('Tỷ lệ là {a}, theo [BHXH 66.3].', step('a', "ty_le_huu('nu', 318, 0)", 68, '%')), 'ho_so': 'Nữ, nghỉ hưu sớm trước tuổi, suy giảm 68%.'}
        good = reply('Tỷ lệ là {b}, theo [BHXH 66.3].', step('a', "thang_nghi_som('nu', '2026-09', 55*12+6)", 18, 'tháng'), step('b', "ty_le_huu('nu', 318, a)", 65, '%'))
        text, _ = run(said, bad, good)
        self.assertIn('65%', text)

    def test_the_closing_sum_keeps_the_number_already_settled(self):
        turns = [('Trợ cấp thất nghiệp 5 tháng, 7,2 triệu một tháng. Em bị tạm dừng cả tháng thứ hai lẫn thứ ba, tháng thứ tư và thứ năm nhận đủ. Tổng tiền là bao nhiêu?', 'Tổng tiền bạn nhận là 21.600.000 đồng.')]
        bad = reply('Tổng hai khoản là {c}, theo [VL 39.4].', step('a', '7200000 * 4', 28800000), step('b', 'quy_tra(4500000, 80)', 3600000), step('c', 'a + b', 32400000))
        good = reply('Tổng hai khoản là {c}, theo [VL 39.4].', step('a', '7200000 * 3', 21600000), step('b', 'quy_tra(4500000, 80)', 3600000), step('c', 'a + b', 25200000))
        text, _ = run('Cộng tiền thất nghiệp thực nhận với phần quỹ trả cho lượt khám 4,5 triệu trong phạm vi, thẻ 80%. Tổng bao nhiêu?', bad, good, turns=turns)
        self.assertIn('25.200.000 đồng', text)

    def test_support_months_counted_on_are_not_strange_numbers(self):
        said = 'Em được hỗ trợ 40%, chuẩn nghèo 1,5 triệu, chọn 4,4 triệu, đã được hỗ trợ 117 tháng tới hết tháng 7. Đóng một lượt cho tháng 8 đến hết tháng 10 là bao nhiêu?'
        text, llm = run(said, reply('Bạn nộp {a} vì các tháng thứ 118, 119 và 120 vẫn được hỗ trợ, theo [ND159 5.2].', step('a', 'tu_nguyen(4400000, 3, 40, 1500000)', 2508000)))
        self.assertIn('2.508.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_accident_pay_by_years_is_worked_out_by_the_function(self):
        said = 'Giám định lại 35%, đóng quỹ đúng 3 năm, lương đóng quỹ 10 triệu. Quỹ trả bao nhiêu một tháng?'
        by_hand = reply('Quỹ trả {c} mỗi tháng, theo [AT 49.2].', step('a', '(0.3 + (35 - 31) * 0.02) * 2530000', 961400), step('b', '(0.005 + 3 * 0.003) * 10000000', 140000), step('c', 'a + b', 1101400))
        good = reply('Quỹ trả {a} mỗi tháng, theo [AT 49.2].', step('a', 'tai_nan_thang(35, 3, 10000000, 2530000)', 1071400))
        text, _ = run(said, by_hand, by_hand, good)
        self.assertIn('1.071.400 đồng', text)

    def test_a_story_about_someone_else_is_not_mine(self):
        # 24/12: bệnh dài ngày, hộ cận nghèo của chị không áp cho người đang hỏi.
        turns = [('Chị em mắc bệnh dài ngày và thuộc hộ cận nghèo.', 'Vâng.')]
        text, llm = run('Còn em viêm họng, đã hết 30 ngày ốm trong năm, đóng 10 năm, lương 12 triệu, nghỉ thêm 2 ngày thì được bao nhiêu?', {**reply('Bạn không được trả thêm: {a}. Theo [BHXH 43.1], hết số ngày thì thôi.', step('a', 'om_dau(12000000, 2, 120, 30, 0, 0)', 0)), 'ho_so': 'Viêm họng, đã nghỉ 30 ngày.'}, turns=turns)
        self.assertNotIn('500.000', text)
        text, llm = run('Hóa đơn của em 2 triệu trong phạm vi, thẻ theo công ty. Quỹ trả bao nhiêu?', {**reply('Quỹ trả {a}, theo [YT 22.1].', step('a', 'quy_tra(2000000, 80)', 1600000)), 'ho_so': 'Thẻ theo công ty.'}, turns=turns)
        self.assertIn('1.600.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_total_of_several_months_is_divided_by_the_months(self):
        said = 'Tổng lương ba tháng đầu là 42 triệu, tổng ba tháng sau là 48 triệu, vùng I. Trợ cấp thất nghiệp mỗi tháng bao nhiêu?'
        text, llm = run(said, reply('Bạn được {b}, theo [VL 39.1].', step('a', '(42000000 + 48000000) / 6', 15000000), step('b', 'that_nghiep_thang(a, 1)', 9000000)))
        self.assertIn('9.000.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_another_benefit_on_the_same_level_is_not_a_recount(self):
        turns = [('Bố em mất tháng 10/2026, mai táng bao nhiêu?', 'Tiền mai táng là 25.300.000 đồng.')]
        text, llm = run('Cộng thêm trợ cấp do bố mất vì tai nạn lao động thì tổng bao nhiêu?', reply('Tổng là {c}, theo [AT 53].', step('a', '36 * 2530000', 91080000), step('b', '2530000 * 36', 91080000), step('c', 'a + 25300000', 116380000)), turns=turns)
        self.assertIn('116.380.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_months_paid_since_are_not_the_month_asked(self):
        from solver import _put_right
        ask = 'Em đã được hỗ trợ 117 tháng tới hết tháng 7, đã đóng thêm đủ tháng 8, 9, 10. Riêng tháng 11 em nộp bao nhiêu?'
        self.assertEqual(_put_right(reply('', step('a', 'tu_nguyen(4400000, 1, 40, 1500000, 120)', 0)), ask, ask)['phep'][0]['tinh'], 'tu_nguyen(4400000, 1, 40, 1500000, 120)')

    def test_the_lowest_pension_is_not_forgotten(self):
        said = 'Em nữ, làm toàn thời gian theo hợp đồng, đóng bắt buộc đủ 20 năm từ 2006, nghỉ đúng tuổi tháng 10/2026, bình quân 4 triệu. Lương hưu bao nhiêu?'
        low = reply('Bạn được {a}, theo [BHXH 66.1].', step('a', "luong_huu('nu', 240, 4000000, 0)", 2200000))
        text, _ = run(said, low, reply('Bạn được {a}, theo [BHXH 141.11].', step('a', "max(luong_huu('nu', 240, 4000000, 0), 2530000)", 2530000)))
        self.assertIn('2.530.000 đồng', text)

    def test_the_region_told_is_the_region_used(self):
        said = 'Bình quân 6 tháng của em là 40 triệu, tháng đóng cuối ở vùng IV. Trợ cấp thất nghiệp mỗi tháng bao nhiêu?'
        text, _ = run(said, reply('Bạn được {a}, theo [VL 39.1].', step('a', 'that_nghiep_thang(40000000, 1)', 24000000)), reply('Bạn được {a}, theo [VL 39.1].', step('a', 'that_nghiep_thang(40000000, 4)', 18500000)))
        self.assertIn('18.500.000 đồng', text)

    def test_a_dot_between_thousands_is_not_a_decimal_point(self):
        said = 'Căn cứ bồi thường là 13,5 triệu, suy giảm 37%, không do lỗi của em. Công ty bồi thường tối thiểu bao nhiêu?'
        text, _ = run(said, reply('Công ty bồi thường {a}, theo [AT 38.4].', step('a', '13.500000 * (1.5 + (37 - 10) * 0.4)', 166050000)), twins=1)
        self.assertIn('166.050.000 đồng', text)

    def test_two_sick_rates_are_named_without_asking_again(self):
        said = 'Em đóng 16 năm, bệnh dài ngày, năm 2026 đã nghỉ 38 ngày, lương 14,4 triệu. Riêng bốn ngày nghỉ thêm được bao nhiêu?'
        text, llm = run(said, reply('Bốn ngày đó bạn được {a}. Theo [BHXH 45.3], bạn đóng 16 năm nên phần vượt hưởng 55%.', step('a', 'om_dau(14400000, 4, 192, 38, 1, 0)', 1560000)))
        self.assertIn('1.560.000 đồng', text)
        self.assertIn('75%', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_sick_rate_that_was_not_used_is_sent_back(self):
        said = 'Em đóng 16 năm, bệnh dài ngày, ba ngày nghỉ đầu năm mới, lương 14,4 triệu, được bao nhiêu?'
        bad = reply('Ba ngày đó bạn được {a}. Theo [BHXH 45.3], bạn hưởng mức 55%.', step('a', 'om_dau(14400000, 3, 192, 0, 1, 0)', 1350000))
        text, _ = run(said, bad, {'tra_loi': 'Ba ngày đó bạn được {a}. Theo [BHXH 45.2], mức hưởng là 75%.'})
        self.assertIn('75%', text)
        self.assertNotIn('55%', text)

    def test_months_kept_are_counted_from_months_received(self):
        turns = [('Em có 51 tháng đóng chưa dùng, được mấy tháng trợ cấp?', 'Bạn được 4 tháng.'), ('Em bắt đầu hưởng 19/08/2026, hợp đồng mới có hiệu lực 16/10, dừng hưởng thì nhận bao nhiêu?', 'Bạn nhận 2 tháng.')]
        bad = reply('Bạn còn {a} để dành, theo [ND374 8.6].', step('a', '51 - 4 * 12', 3, 'tháng'))
        good = reply('Bạn còn {a} để dành, theo [ND374 8.6].', step('a', 'thang_bao_luu(51, 2)', 27, 'tháng'))
        text, _ = run('Vậy em còn tổng bao nhiêu tháng đóng để dành lần sau?', bad, bad, good, turns=turns)
        self.assertIn('27 tháng', text)

    def test_what_is_left_to_pay_for_has_its_own_functions(self):
        from law_sums import evaluate
        self.assertEqual(evaluate('thoi_viec_con_lai(12400000, 5)', {}), 3100000)
        self.assertEqual(evaluate('mat_viec_con_lai(12400000, 5)', {}), 24800000)
        for part in ('thoi_viec_con_lai(', 'mat_viec_con_lai(', 'thang_bao_luu(', 'ND159 11.1'):
            self.assertIn(part, SHEET)

    def test_sums_by_hand_become_the_function_when_the_shape_is_known(self):
        from solver import _put_right
        for by_hand, right in (('13500000 * (1.5 + (37 - 5) * 0.4)', 'cong_ty_tai_nan(37, 13500000)'), ('(1.5 + 0.4 * (51 - 10)) * 13500000 * 0.4', 'cong_ty_tai_nan(51, 13500000) * 0.4'),
                               ('om_dau(14400000, 4, 192, 38, 1, 0) * (55 / 75)', 'om_dau(14400000, 4, 192, 38, 1, 0)'), ('om_dau(14400000, 4, 192, 38, 1, 0) * 0.55', 'om_dau(14400000, 4, 192, 38, 1, 0)')):
            self.assertEqual(_put_right(reply('', step('a', by_hand, 0)), '')['phep'][0]['tinh'], right)

    def test_a_pension_is_never_worked_out_with_a_rate_from_memory(self):
        said = 'Bố em đủ tuổi hưu tháng 11/2026, có 120 tháng bắt buộc bình quân 9,6 triệu và 60 tháng tự nguyện bình quân 3,6 triệu. Mỗi tháng được bao nhiêu?'
        average = step('b', '(120 * 9600000 + 60 * 3600000) / (120 + 60)', 7600000)
        bad = reply('Bố bạn được {a}, theo [ND159 11.3].', average, {**step('a', 'b * 45 / 100', 3420000), 'la': 'Lương hưu hằng tháng'})
        text, _ = run(said, bad, bad, reply('Bố bạn được {a}, theo [ND159 11.3].', average, step('a', "luong_huu('nam', 180, b, 0)", 3040000)))
        self.assertIn('3.040.000 đồng', text)

    def test_each_part_of_a_sick_spell_is_told_in_days(self):
        said = 'Em đóng 16 năm, bệnh dài ngày, năm 2026 đã nghỉ 38 ngày, lương 14,4 triệu. Riêng bốn ngày nghỉ thêm được bao nhiêu?'
        text, _ = run(said, reply('Bốn ngày đó bạn được {a}. Theo [BHXH 45.3], phần vượt hưởng 55%.', step('a', 'om_dau(14400000, 4, 192, 38, 1, 0)', 1560000)))
        self.assertIn('2 ngày còn trong hạn của năm hưởng 75%, 2 ngày vượt hạn hưởng 55%', text)

    def test_the_first_part_of_company_compensation_covers_five_to_ten_percent(self):
        said = 'Căn cứ bồi thường là 13,5 triệu, suy giảm 37%, không do lỗi của em. Công ty bồi thường tối thiểu bao nhiêu?'
        text, _ = run(said, reply('Công ty bồi thường {a}. Theo [AT 38.4], được 1,5 tháng lương cho 5% đầu tiên và thêm 0,4 tháng cho mỗi 1% tiếp theo.', step('a', 'cong_ty_tai_nan(37, 13500000)', 166050000)))
        self.assertIn('1,5 tháng lương cho mức suy giảm từ 5% đến 10%', text)
        self.assertNotIn('5% đầu', text)

    def test_half_a_day_is_a_count_not_a_rate(self):
        said = 'Em đóng 18 năm, trước đợt này đã hưởng 29 ngày ốm. Đợt này nghỉ hôm 2 tiếng, hôm đúng 4 tiếng, ca 8 tiếng. Hai hôm đó được tính mấy ngày ốm?'
        text, llm = run(said, reply('Hai hôm đó được tính {a}. Theo [BHXH 45.5], dưới nửa ngày tính nửa ngày, từ nửa ngày tính một ngày.', step('a', '0.5 + 1', 1.5, 'ngày')))
        self.assertIn('1,5 ngày', text)
        self.assertEqual(len(llm.asked), 1)
        text, llm = run('Hôm 4 tiếng trùng phép năm thì đã đủ số ngày để xét dưỡng sức chưa?', reply('Chưa, bạn mới có 29,5 ngày, theo [BHXH 46.1].'), turns=[(said, 'Hai hôm đó được tính 1,5 ngày.')])
        self.assertIn('29,5 ngày', text)
        self.assertEqual(len(llm.asked), 1)

    def test_no_brace_is_left_around_an_amount(self):
        text, _ = run('Suy giảm 31%, đóng 3 năm, lương 11,6 triệu, ra viện tháng 8/2026. Quỹ trả mỗi tháng bao nhiêu?', reply('Quỹ trả {{a}} mỗi tháng, theo [AT 49.2].', step('a', 'tai_nan_thang(31, 3, 11600000, 2530000)', 886600)))
        self.assertIn('Quỹ trả 886.600 đồng mỗi tháng', text)

    def test_the_level_already_settled_is_kept(self):
        turns = [('Em bị tai nạn tháng 6/2026, tháng 8 ra viện, suy giảm 30%, đóng quỹ 3 năm, lương tháng 5 là 11,6 triệu. Quỹ trả một lần bao nhiêu?', 'Quỹ trả bạn 57.035.000 đồng.'),
                 ('Lương bồi thường 14,2 triệu, công ty trả bao nhiêu?', 'Công ty bồi thường 134.900.000 đồng.')]
        text, _ = run('Cộng hai khoản lại là bao nhiêu?', {**reply('Tổng là {c}, theo [AT 48].', step('a', 'tai_nan_mot_lan(30, 3, 11600000, 2340000)', 53710000), step('b', 'cong_ty_tai_nan(30, 14200000)', 134900000), step('c', 'a + b', 188610000)), 'ho_so': 'Tai nạn tháng 6/2026.'}, turns=turns)
        self.assertIn('191.935.000 đồng', text)

    def test_the_one_who_asks_is_not_called_the_husband(self):
        said = 'Vợ em không tham gia BHXH, sinh đôi ngày 10/09/2026, em đóng đủ 6 tháng. Trợ cấp một lần ai nhận, được bao nhiêu?'
        text, _ = run(said, reply('Chồng bạn nhận {a}. Theo [BHXH 58.1], khoản này của chồng bạn.', step('a', '2 * 2530000 * 2', 10120000)))
        self.assertTrue(text.startswith('Bạn nhận 10.120.000 đồng'), text)
        self.assertNotIn('chồng bạn', text)

    def test_a_hired_car_capped_by_the_receipt_needs_no_function(self):
        said = 'Con em 4 tuổi nội trú chuyển viện, nhà tự thuê xe, 85 km một chiều, giá xăng phổ biến 24.000 đồng, hóa đơn 550.000 đồng. Hoàn bao nhiêu?'
        text, llm = run(said, reply('Nhà bạn được hoàn {b}, theo [ND188 14.5].', step('a', '85 * 0.2 * 24000', 408000), step('b', 'min(a, 550000)', 408000)))
        self.assertIn('408.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_no_greeting_before_the_answer(self):
        text, _ = run('Đóng 35 tháng thì hưởng mấy tháng thất nghiệp?', reply('Chào bạn, bạn được {a}, theo [VL 39.2].', step('a', 'thang_that_nghiep(35)', 3, 'tháng')))
        self.assertTrue(text.startswith('Bạn được 3 tháng'), text)

    def test_the_accident_level_follows_the_month_of_leaving_hospital(self):
        from solver import _put_right
        said = 'Em bị tai nạn tháng 6/2026, không do lỗi của em. Tháng 8 em điều trị ổn định, ra viện, suy giảm 30%.'
        right = lambda asked, sum_: _put_right({**reply('', step('a', sum_, 0)), 'ho_so': 'Tai nạn tháng 6/2026.'}, asked, asked)['phep'][0]['tinh']
        self.assertEqual(right(said, 'tai_nan_mot_lan(30, 3, 11600000, 2340000)'), 'tai_nan_mot_lan(30, 3, 11600000, 2530000)')
        self.assertEqual(right(said.replace('Tháng 8', 'Cuối tháng 6'), 'tai_nan_thang(31, 3, 11600000, 2530000)'), 'tai_nan_thang(31, 3, 11600000, 2340000)')
        self.assertEqual(right('Em bị tai nạn ngày 20/05/2026, ra viện ngày 03/07/2026.', 'tai_nan_mot_lan(30, 3, 11600000, 2340000)'), 'tai_nan_mot_lan(30, 3, 11600000, 2530000)')
        self.assertEqual(right('Em bị tai nạn tháng 6/2026, tháng 7/2025 từng ra viện vì bệnh khác.', 'tai_nan_mot_lan(30, 3, 11600000, 2340000)'), 'tai_nan_mot_lan(30, 3, 11600000, 2340000)')

    def test_days_of_one_spell_are_added_up(self):
        said = 'Em nghỉ một hôm 2 tiếng, hôm khác đúng 4 tiếng, ca 8 tiếng. Hai hôm đó em được tính mấy ngày ốm?'
        text, _ = run(said, reply('Hôm đầu được tính {a}, hôm sau {b}. Theo [BHXH 45.5], dưới nửa ngày tính nửa ngày.', step('a', '0.5', 0.5, 'ngày'), step('b', '1', 1, 'ngày')))
        self.assertTrue(text.startswith('Tổng cộng được 1,5 ngày.'), text)

    def test_a_decimal_is_written_the_vietnamese_way(self):
        text, _ = run('Em có 29 ngày ốm, thêm nửa ngày nữa thì đủ số ngày xét dưỡng sức chưa?', reply('Chưa, bạn mới có 29.5 ngày, theo [BHXH 46.1].'))
        self.assertIn('29,5 ngày', text)

    def test_the_husband_asking_is_always_called_you(self):
        said = 'Vợ em không tham gia BHXH, sinh đôi ngày 10/09/2026, em đóng đủ 6 tháng. Trợ cấp một lần ai nhận, được bao nhiêu?'
        text, _ = run(said, reply('Chồng sẽ nhận {a}. Theo [BHXH 58.1], vợ không đủ điều kiện nhưng chồng đủ thì chồng nhận; vợ chồng không nhận hai lần.', step('a', '2 * 2530000 * 2', 10120000)))
        self.assertTrue(text.startswith('Bạn sẽ nhận'), text)
        self.assertIn('nhưng bạn đủ thì bạn nhận; vợ chồng không', text)

    def test_the_lump_sum_is_the_mothers_when_she_qualifies(self):
        told = 'Vợ em đóng bắt buộc đều ba năm nay, sinh một bé ngày 12/09/2026. Em cũng đóng đều, bình quân 9,6 triệu. '
        bad = reply('Bạn nhận {c}, theo [BHXH 53.2] và [BHXH 58.1].', step('a', 'chong_nghi_sinh(9600000, 5)', 2000000), step('b', '2 * 2530000', 5060000), step('c', 'a + b', 7060000))
        good = reply('Bạn nhận {a}, theo [BHXH 53.2].', step('a', 'chong_nghi_sinh(9600000, 5)', 2000000))
        text, llm = run(told + 'Em được bao nhiêu?', bad, good)
        self.assertIn('2.000.000 đồng', text)
        self.assertIn('vợ đủ điều kiện thì vợ nhận', str(llm.asked[1]))
        # Vợ không đóng thì chồng nhận thay, không trả lại.
        text, llm = run(told.replace('Vợ em đóng bắt buộc đều ba năm nay', 'Vợ em không đóng bảo hiểm') + 'Em được tổng cộng bao nhiêu?', bad)
        self.assertIn('7.060.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)
        # Chữ "đóng" đứng gần chữ "vợ" nhưng nói về chồng.
        text, llm = run('Vợ em không tham gia bảo hiểm, sinh một bé ngày 12/09/2026. Lúc vợ sinh em đang đóng bắt buộc được hai năm, bình quân 9,6 triệu. Em được tổng cộng bao nhiêu?', bad)
        self.assertIn('7.060.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)
        # Vợ có đóng nhưng không đủ tháng thì cũng là chồng nhận.
        short = {**bad, 'ho_so': 'Vợ mới đóng 4 tháng, chưa đủ điều kiện.'}
        text, llm = run(told.replace('đều ba năm nay', 'được 4 tháng') + 'Em được tổng cộng bao nhiêu?', short)
        self.assertIn('7.060.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_couple_gets_the_lump_sum_once(self):
        told = 'Vợ em đóng bắt buộc đều, bình quân 8 triệu, sinh một bé ngày 12/09/2026. Em cũng đóng đều, bình quân 9,6 triệu. Hai vợ chồng nhận tổng cộng bao nhiêu?'
        steps = [step('a', 'thai_san(8000000, 6, 0)', 48000000), step('b', '2 * 2530000', 5060000), step('c', 'chong_nghi_sinh(9600000, 5)', 2000000)]
        bad = reply('Hai vợ chồng nhận {t}, theo [BHXH 53.2] và [BHXH 58.1].', *steps, step('d', '2 * 2530000', 5060000), step('t', 'a + b + c + d', 60120000))
        good = reply('Hai vợ chồng nhận {t}, theo [BHXH 53.2] và [BHXH 58.1].', *steps, step('t', 'a + b + c', 55060000))
        text, llm = run(told, bad, good)
        self.assertIn('55.060.000 đồng', text)
        self.assertEqual(len(llm.asked), 2)
        text, llm = run(told, good)
        self.assertEqual(len(llm.asked), 1)

    def test_years_over_the_top_are_counted_not_guessed(self):
        turns = [('Tháng 9/2025 bố em đủ tuổi hưu, có đúng 36 năm đóng, đóng thêm một năm, bình quân 12,6 triệu. Trợ cấp một lần vì đóng vượt bao nhiêu?', 'Bố bạn nhận 31.500.000 đồng.')]
        bad = reply('Bố bạn có 1 năm vượt trước tuổi hưu hệ số 0,5 và 1 năm sau tuổi hưu hệ số 2, theo [BHXH 68.2].')
        good = reply('Chỉ có {b} được tính, dùng hệ số 2, theo [BHXH 68.2].', step('a', '35 - 35', 0, 'năm'), step('b', '1', 1, 'năm'))
        text, _ = run('Giả sử lúc đủ tuổi bố mới có đúng 35 năm, rồi đóng thêm đúng một năm. Có mấy năm được tính trợ cấp vượt và dùng hệ số nào?', bad, good, turns=turns)
        self.assertIn('Chỉ có 1 năm', text)

    def test_exact_products_of_told_numbers_are_not_strange(self):
        turns = [('Bình quân 13,2 triệu, lương hưu bao nhiêu, trợ cấp một lần bao nhiêu?', 'Bố bạn nhận 9.900.000 đồng mỗi tháng và 33.000.000 đồng một lần.')]
        text, llm = run('Cộng 3 tháng lương hưu với trợ cấp một lần là bao nhiêu?', reply('Tổng là {a}, theo [BHXH 68.2].', step('a', '29700000 + 33000000', 62700000)), turns=turns)
        self.assertIn('62.700.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)
        text, llm = run('Bố em có 36 năm đóng, làm tiếp và đóng thêm đúng một năm, bình quân 12,6 triệu. Lương hưu bao nhiêu?', reply('Bố bạn được {a}, theo [BHXH 66.1.b].', step('a', "luong_huu('nam', 444, 12600000, 0)", 9450000)))
        self.assertIn('9.450.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_the_right_count_of_years_over_the_top_is_not_sent_back(self):
        text, llm = run('Giả sử lúc đủ tuổi bố mới có đúng 35 năm, rồi đóng thêm đúng một năm. Có mấy năm được tính trợ cấp vượt và dùng hệ số nào?', reply('Bố bạn có 1 năm được tính và năm đó dùng hệ số 2, theo [BHXH 68.2].'))
        self.assertIn('hệ số 2', text)
        self.assertEqual(len(llm.asked), 1)
        text, llm = run('Bố em có 36 năm lúc đủ tuổi, đóng thêm một năm, bình quân 13,2 triệu. Lương hưu bao nhiêu?', reply('Bố bạn được {a}, theo [BHXH 66.1.b].', step('a', "luong_huu('nam', 37*12, 13200000, 0)", 9900000)))
        self.assertIn('9.900.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_a_unit_follows_the_sum_not_the_label(self):
        text, _ = run('Đóng 50 tháng thì hưởng mấy tháng thất nghiệp?', reply('Bạn được hưởng {a}, theo [VL 39.2].', step('a', 'thang_that_nghiep(50)', 4, 'đồng')))
        self.assertIn('hưởng 4 tháng', text)

    def test_a_second_examination_worked_by_hand_is_taken_as_the_rule(self):
        text, llm = run('Năm 2023 em bị tai nạn lao động, giám định 12%, đã nhận một lần. Tháng 10/2026 giám định lại ra 24%. Quỹ trả thêm bao nhiêu?',
                        reply('Quỹ trả thêm cho bạn {them}, theo [TT28 10.2].', step('chenh', '24 - 12', 12, '%'), step('them', 'chenh * 0.5 * 2530000', 15180000)))
        self.assertIn('15.180.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_the_rate_in_the_words_follows_the_pension_sum(self):
        # Vòng 11 (24/12): tiền tính đúng 66% mà lời nói 65%, câu sau cộng theo 65%.
        ask = 'Anh ruột em đóng 32 năm, suy giảm 70%, nghỉ sớm 1 năm 8 tháng, bình quân 15 triệu. Được bao nhiêu một tháng?'
        text, _ = run(ask, reply('Anh bạn được {b}. Theo [BHXH 66.3], tỷ lệ hưởng là {a} (đã cộng theo số năm đóng và trừ 4% do nghỉ sớm 2 năm) nhân với bình quân lương.',
                                 step('a', '45 + (32 - 20) * 2 - 2 * 2', 65, '%'), step('b', "luong_huu('nam', 32*12, 15000000, 20)", 9900000)))
        self.assertIn('9.900.000 đồng', text)
        self.assertIn('tỷ lệ hưởng là 66%', text)
        self.assertIn('trừ 3% do nghỉ sớm 1 năm 8 tháng', text)
        text, _ = run('Em là nữ, đóng 26 năm, suy giảm 65%, nghỉ sớm 2 năm 6 tháng, bình quân 12,5 triệu. Hưu bao nhiêu?',
                      reply('Bạn được {b}. Theo [BHXH 66.3], mức hưởng tính bằng tỷ lệ 65% nhân với bình quân lương, đã trừ do nghỉ sớm.', step('b', "luong_huu('nu', 312, 12500000, 30)", 7750000)))
        self.assertIn('tỷ lệ 62%', text)

    def test_the_rate_before_the_cut_is_the_full_one(self):
        text, _ = run('Em là nữ, đóng 26 năm, suy giảm 65%, nghỉ sớm 2 năm 5 tháng, bình quân 12 triệu. Hưu bao nhiêu?',
                      reply('Bạn được {b}. Theo [BHXH 66.3], tỷ lệ hưởng 26 năm đóng là {a} trừ 4% do nghỉ sớm 2 năm, còn lại 63% nhân với bình quân lương.',
                            step('a', '45 + (26 - 15) * 2 - 2 * 2', 63, ''), step('b', "luong_huu('nu', 312, 12000000, 29)", 7560000)))
        self.assertIn('là 67% trừ 4% do nghỉ sớm 2 năm, còn lại 63%', text)

    def test_a_pension_worked_by_hand_is_done_by_the_function(self):
        ask = 'Em là nữ, đóng 26 năm, suy giảm 65%, nghỉ sớm 2 năm 6 tháng, bình quân 12,5 triệu. Hưu bao nhiêu?'
        text, llm = run(ask, reply('Bạn được {b}. Theo [BHXH 66.3], tỷ lệ hưởng là 61% sau khi trừ 6% do nghỉ sớm 2 năm 6 tháng.', step('t', '3 * 2', 6, '%'), step('r', '67 - 6', 61, '%'), step('b', '12500000 * 61 / 100', 7625000),
                                   ho_so='Nữ, điều kiện bình thường, nghỉ năm 2026, đóng BHXH 26 năm, suy giảm 65%, nghỉ sớm 2 năm 6 tháng, bình quân lương 12,5 triệu đồng'))
        self.assertIn('7.750.000 đồng', text)
        self.assertIn('tỷ lệ hưởng là 62% sau khi trừ 5%', text)
        self.assertEqual(len(llm.asked), 1)

    def test_an_unclear_file_is_not_turned_into_the_function(self):
        from solver import _pension_by_function
        for file in ('Nữ, đóng bắt buộc 11 năm, đóng tự nguyện 5 năm', 'Nam, 36 năm đóng BHXH, đóng thêm 1 năm', 'Nam, đóng 30 năm, hầm lò, nghỉ sớm 5 năm không bị trừ', 'Nữ đóng 26 năm, nam đóng 32 năm'):
            data = reply('Được {b}, theo [BHXH 66.1].', step('b', '12500000 * 61 / 100', 7625000), ho_so=file)
            self.assertEqual(_pension_by_function(data), data, file)

    def test_twelve_weeks_and_six_days_is_not_thirteen_weeks(self):
        ask = 'Em bị sảy thai lúc 12 tuần 6 ngày, bác sĩ cho nghỉ 23 ngày. Tính mấy ngày?'
        good = reply('Bạn được {a}, theo [BHXH 52.1].', step('a', 'min(23, ngay_nghi_mat_thai(12))', 20, 'ngày'))
        text, llm = run(ask, reply('Bạn được 23 ngày, vì thai từ đủ 13 tuần được tối đa 40 ngày, theo [BHXH 52.1].', step('a', 'min(23, ngay_nghi_mat_thai(13))', 23, 'ngày')), good)
        self.assertIn('20 ngày', text)
        self.assertEqual(len(llm.asked), 2)

    def test_forty_percent_is_taken_once(self):
        text, _ = run('Em bị tai nạn trên đường đi làm do người khác, suy giảm 14%, bình quân 10 triệu. Công ty trợ cấp ít nhất bao nhiêu?',
                      reply('Công ty trợ cấp ít nhất {a}, theo [AT 39.2].', step('a', "cong_ty_tai_nan(14, 10000000, 'co') * 0.4", 4960000)), reply('Công ty trợ cấp ít nhất {a}, theo [AT 39.2].', step('a', "cong_ty_tai_nan(14, 10000000, 'co')", 12400000)))
        self.assertIn('12.400.000 đồng', text)

    def test_a_rate_said_at_the_end_of_the_clause_is_put_right_too(self):
        text, _ = run('Chồng em đủ tuổi hưu, đóng 16 năm, bình quân 7.125.000 đồng. Lương hưu bao nhiêu?',
                      reply('Chồng bạn được {b}. Theo [BHXH 66.1.b], tỷ lệ hưởng lương hưu của nam với tổng thời gian 16 năm là 37% tính trên mức bình quân.', step('b', "luong_huu('nam', 192, 7125000, 0)", 2921250)))
        self.assertIn('16 năm là 41% tính', text)

    def test_who_first_paid_after_july_2025_cannot_withdraw_by_waiting(self):
        ask = 'Em họ em đóng bắt buộc lần đầu tháng 7/2025, đóng đúng tháng đó rồi nghỉ hẳn. Giờ đã hơn 12 tháng, nó rút theo diện chờ được không?'
        text, _ = run(ask, reply('Em họ bạn hoàn toàn có thể rút một lần, theo [BHXH 70.1].'), reply('Không, em họ bạn chưa được rút theo diện chờ vì không có thời gian đóng trước 01/07/2025, theo [BHXH 70.1].'))
        self.assertTrue(text.startswith('Không'), text)

    def test_both_kinds_of_years_count_for_a_pension(self):
        ask = 'Em đủ tuổi nghỉ hưu, có 11 năm bắt buộc và 4 năm tự nguyện. Đã đủ năm để hưởng hưu chưa?'
        total = step('t', '11 * 12 + 4 * 12', 180, 'tháng')
        text, _ = run(ask, reply('Không, bạn chưa đủ điều kiện vì thời gian bắt buộc mới có 11 năm, chưa đạt 15 năm, theo [BHXH 64.1].', total), reply('Bạn đã đủ năm vì hai loại được cộng lại, theo [ND159 11.1].', total))
        self.assertTrue(text.startswith('Bạn đã đủ'), text)

    def test_a_right_rate_is_left_alone(self):
        text, _ = run('Em là nữ, đóng 26 năm, suy giảm 65%, nghỉ sớm 2 năm 6 tháng, bình quân 12 triệu. Hưu bao nhiêu?',
                      reply('Bạn được {b}. Theo [BHXH 66.3], tỷ lệ 62% đã trừ 5% do nghỉ sớm 2 năm 6 tháng, tỷ lệ suy giảm khả năng lao động 65%.', step('b', "luong_huu('nu', 312, 12000000, 30)", 7440000)))
        self.assertIn('tỷ lệ 62% đã trừ 5% do nghỉ sớm 2 năm 6 tháng, tỷ lệ suy giảm khả năng lao động 65%', text)

    def test_correcting_ones_own_number_leaves_the_brothers_alone(self):
        turns = [('Em hỏi hộ anh ruột. Anh ấy đóng 32 năm, nghỉ sớm 1 năm 8 tháng, bình quân 15 triệu, được bao nhiêu?', 'Anh bạn được 9.900.000 đồng.'),
                 ('Về phần em, bình quân lương của em mới chốt lại là 12,5 triệu. Giờ hưu của em là bao nhiêu?', 'Bạn được 7.750.000 đồng.')]
        text, llm = run('Cộng mức hưu của em với anh ruột thì cả hai được bao nhiêu?', reply('Hai người được {a}, theo [BHXH 66.1].', step('a', '7750000 + 9900000', 17650000)), turns=turns)
        self.assertIn('17.650.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)

    def test_two_clauses_joined_by_together_with_read_as_one_list(self):
        self.assertEqual(named_laws('Theo [BHXH 66.1.b] cùng [BHXH 68.1], mức là 75%.'), named_laws('Theo [BHXH 66.1.b] và [BHXH 68.1], mức là 75%.'))
        self.assertNotIn('cùng, theo', named_laws('Theo [ND159 11.3] cùng với [BHXH 66.1], mức là 41%.'))

    def test_wages_told_by_period_are_raised_before_averaging(self):
        ask = 'Em làm công ty, đóng từ tháng 1/2016 đến tháng 12/2018 với lương 6 triệu, rồi từ tháng 1/2021 đến tháng 12/2022 với lương 9 triệu. Rút một lần thì được bao nhiêu, có tính trượt giá không?'
        bad = reply('Bạn được {b} và có tính trượt giá, theo [BHXH 70.3].', step('a', '(36 * 6000000 + 24 * 9000000) / 60', 7200000), step('b', 'rut_mot_lan(0, 60, a)', 72000000))
        good = reply('Bạn được khoảng {b}, có tính trượt giá, theo [BHXH 70.3].', step('a', 'binh_quan_truot_gia("2016-01", "2018-12", 6000000, "2021-01", "2022-12", 9000000)', 8646000), step('b', 'rut_mot_lan(0, 60, a)', 86460000))
        text, llm = run(ask, bad, bad, good)
        self.assertNotIn('72.000.000', text or '')
        self.assertIn('86.460.000 đồng', text)
        text, llm = run('Em đóng 36 tháng lương 6 triệu và 24 tháng lương 9 triệu, đều là số đã điều chỉnh. Rút một lần được bao nhiêu?', bad)
        self.assertIn('72.000.000', text)
        self.assertEqual(len(llm.asked), 1)

    def test_support_is_taken_from_the_contribution_the_asker_gives(self):
        ask = 'Em chọn mức 6 triệu/tháng, hộ cận nghèo. Nơi thu báo mức đóng theo chuẩn hộ nghèo nông thôn dùng để tính hỗ trợ là 330 nghìn/tháng. Mỗi tháng em tự nộp bao nhiêu?'
        for sum_ in ("6000000 * 0.22 - 0.22 * 330000 * 0.40", "tu_nguyen(6000000, 1, 40, 330000, 0)", "6000000 * 0.22 - 330000 * 0.22 * 0.4"):
            text, _ = run(ask, reply('Mỗi tháng bạn tự nộp {a}, theo [ND159 5.1].', step('a', sum_, 1290960)))
            self.assertIn('1.188.000 đồng', text)
        self.assertAlmostEqual(evaluate('tu_nguyen(6000000, 1, 40, 1500000, 0)', {}), 1188000)

    def test_father_leave_only_has_to_start_within_sixty_days(self):
        ask = 'Vợ em sinh bé thứ hai tháng 9/2026, đợt đầu em nghỉ 4 ngày. Đợt hai em nghỉ 6 ngày, bắt đầu ngày thứ 59 tính từ ngày vợ sinh, mấy ngày cuối rơi ra ngoài 60 ngày. Có được tính hết 6 ngày không?'
        text, _ = run(ask, reply('Không, bạn không được tính hết 6 ngày vì có ngày rơi ra ngoài 60 ngày, theo [BHXH 53.3].'), reply('Có, bạn được tính đủ 6 ngày vì đợt cuối bắt đầu trong 60 ngày đầu, theo [BHXH 53.3].'))
        self.assertTrue(text.startswith('Có'), text)
        text, llm = run(ask.replace('ngày thứ 59', 'ngày thứ 63'), reply('Không, bạn không được tính 6 ngày này vì đợt cuối bắt đầu sau 60 ngày, theo [BHXH 53.3].'))
        self.assertTrue(text.startswith('Không'), text)

    def test_a_sum_asked_for_two_children_is_said(self):
        ask = 'Chồng em mất tháng 10/2026, đủ 15 năm đóng. Hai bé 9 tuổi và 4 tuổi do em chăm. Hai bé được từ khi nào, cộng mỗi tháng bao nhiêu?'
        each = step('a', 'tuat_thang(1, 0, 2530000)', 1265000)
        text, _ = run(ask, reply('Hai bé được hưởng từ tháng 11/2026, mỗi bé nhận {a} mỗi tháng. Theo [BHXH 87.1], mức này bằng 50% mức tham chiếu.', each))
        self.assertIn('1.265.000 đồng', text)
        self.assertIn('2.530.000 đồng', text)
        text, _ = run('Chồng em mất, hai bé do em chăm. Mỗi bé được bao nhiêu một tháng?', reply('Mỗi bé nhận {a} mỗi tháng, theo [BHXH 87.1].', each))
        self.assertNotIn('2.530.000 đồng', text)

    def test_one_of_two_people_retiring_early_does_not_touch_the_other(self):
        ask = 'Bố em đủ tuổi, đóng 35 năm 7 tháng, bình quân 10 triệu. Mẹ em đóng 24 năm, về trước tuổi 3 năm 7 tháng, bình quân 8 triệu. Hai người cộng lại mỗi tháng bao nhiêu?'
        file = 'Bố đóng 35 năm 7 tháng, đủ tuổi. Mẹ đóng 24 năm, nghỉ sớm 3 năm 7 tháng.'
        steps = [step('bo', "luong_huu('nam', 427, 10000000, 0)", 7500000), step('me', "luong_huu('nu', 288, 8000000, 43)", 4480000), step('tong', 'bo + me', 11980000)]
        text, llm = run(ask, reply('Cả hai được {tong} mỗi tháng, theo [BHXH 66.1].', *steps, ho_so=file))
        self.assertIn('11.980.000 đồng', text)
        self.assertEqual(len(llm.asked), 1)
        forgot = [steps[0], step('me', "luong_huu('nu', 288, 8000000, 0)", 5040000), steps[2]]
        self.assertEqual(len(run(ask, reply('Cả hai được {tong} mỗi tháng, theo [BHXH 66.1].', *forgot, ho_so=file), reply('Cả hai được {tong} mỗi tháng, theo [BHXH 66.1].', *steps, ho_so=file))[1].asked), 2)

    def test_paying_past_retirement_age_is_not_made_up(self):
        ask = 'Bố em về đúng tuổi, đóng tổng 37 năm 2 tháng, bình quân 10 triệu. Trợ cấp một lần do đóng vượt là bao nhiêu?'
        made_up, right = (reply('Bố bạn được {a}, theo [BHXH 68.2].', step('a', sum_, value)) for sum_, value in (("tro_cap_vuot_huu('nam', 420, 26, 10000000)", 50000000), ("tro_cap_vuot_huu('nam', 446, 0, 10000000)", 12500000)))
        text, _ = run(ask, made_up, right)
        self.assertIn('12.500.000 đồng', text)
        text, llm = run('Bố em đủ tuổi khi có 35 năm, sau đó làm và đóng thêm 26 tháng, bình quân 10 triệu. Trợ cấp vượt bao nhiêu?', made_up)
        self.assertEqual(len(llm.asked), 1)

    def test_ways_people_say_money(self):
        for said, value in (('8tr5', 8500000), ('8,4 triệu', 8400000), ('1 tỷ 2', 1200000000), ('500k', 500000), ('11.200.000 đồng', 11200000), ('5 triệu 300 nghìn', 5300000), ('9 triệu rưỡi', 9500000),
                            ('2 năm 4 tháng', 28), ('38 năm', 456)):
            good = reply('{a} theo [LD 47.1].', step('a', str(value), value))
            self.assertEqual(problems(good, [said]), [], said)

    def test_laws_are_named_in_full_and_not_twice(self):
        self.assertEqual(named_laws('Theo [BHXH 44.1] và [BHXH 45.2], được 75%. Theo [TT12 5.3], không nhân đôi.'),
                         'Theo khoản 1 Điều 44 và khoản 2 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15, được 75%. Theo khoản 3 Điều 5 Thông tư số 12/2025/TT-BNV, không nhân đôi.')
        self.assertEqual(named_laws('Tỷ lệ tối đa là 75% [BHXH 66.1.b]. Được thêm trợ cấp [BHXH 68.1] [BHXH 68.2].'),
                         'Tỷ lệ tối đa là 75%, theo điểm b khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15. Được thêm trợ cấp, theo khoản 1 và khoản 2 Điều 68 Luật này.')

    def test_brackets_around_a_law_stay_in_pairs(self):
        for text in ('Gồm 5 đồng (theo [BHXH 56.1] và [BHXH 59.1]) và 3 đồng.', 'Được 5 đồng ([BHXH 56.1]) và 3 đồng.', 'Đủ điều kiện (từ 6 tháng theo [BHXH 50.2]), nên được.'):
            said = named_laws(text)
            self.assertEqual(said.count('('), said.count(')'), said)

    def test_every_code_in_the_sheet_has_a_law(self):
        self.assertGreater(len(KNOWN), 90)
        self.assertEqual({CODE.fullmatch(code)[1] for code in KNOWN} - set(LAWS), set())
        self.assertEqual(SHEET.count('['), len(CODE.findall(SHEET)))
        self.assertEqual(cite('[YT 22.1.d]'), ('điểm d khoản 1 Điều 22', LAWS['YT']))


if __name__ == '__main__':
    unittest.main()
