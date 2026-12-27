"""Lỗi tìm ra khi chạy 60 câu khó qua hệ thống thật ngày 23/12."""
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG, drop_fact_label, one_paragraph, right_basis
from accident_facts import work_accident_fact
from benefit_facts import (disability_pension_fact, pension_rate_fact, pension_rate_rule_fact, pension_shortfall_fact,
                           survivor_fact, voluntary_support_fact, withdraw_once_fact)
from maternity_facts import father_leave_fact, maternity_contribution_fact, maternity_recovery_fact
from sickness_facts import sickness_rate_fact
from money import vnd
from question_text import clean_question
from retirement_age import asks_when, retirement_fact
from unemployment_fact import unemployment_fact

TODAY = date(2026, 12, 23)


class SexOnlyReplyTests(unittest.TestCase):

    def test_time_of_retirement_asks_for_the_year(self):
        self.assertTrue(asks_when('thời điểm đủ điều kiện nghỉ hưu của lao động nam sinh năm 2004'))
        self.assertFalse(asks_when('mức lương hưu tại thời điểm nghỉ hưu là bao nhiêu'))


class AnswerTextTests(unittest.TestCase):
    def test_label_in_brackets_after_a_word(self):
        self.assertEqual(drop_fact_label('Theo phần [DỮ KIỆN TÍNH SẴN THEO LUẬT], bạn được nghỉ vào năm 2027.'),
                         'Bạn được nghỉ vào năm 2027.')

    def test_lines_become_one_paragraph(self):
        self.assertEqual(one_paragraph('Theo Điều 66, được 65%.\n\nMức này tính trên bình quân.\n  Bạn hỏi gì thêm không?'),
                         'Theo Điều 66, được 65%. Mức này tính trên bình quân. Bạn hỏi gì thêm không?')


class FactWordingTests(unittest.TestCase):
    def test_early_pension_conclusion_starts_with_the_final_rate(self):
        fact = disability_pension_fact('tôi là nam tròn 57 tuổi, suy giảm khả năng lao động 61%, đóng 25 năm, nghỉ hưu bây giờ '
                                       'được bao nhiêu phần trăm', today=TODAY)
        self.assertRegex(fact.split('Như vậy, ')[1], r'^nghỉ hưu trước tuổi năm 2026 thì tỷ lệ lương hưu còn 46%')

    def test_short_paid_time_names_the_clause(self):
        self.assertIn('điểm b khoản 1 Điều 38', unemployment_fact('tôi mới đóng bảo hiểm thất nghiệp 10 tháng thì có được trợ cấp thất nghiệp không'))

    def test_known_birth_month_tells_when_the_pension_starts(self):
        fact = retirement_fact('nữ sinh tháng 12 năm 1969 thì tháng mấy năm nào được nghỉ hưu', TODAY)
        self.assertIn('tháng 12/2026', fact)
        self.assertIn('Điều 3 Nghị định số 135/2020/NĐ-CP', fact)
        self.assertIn('từ tháng 1/2027', fact)

    def test_uninsured_wife_answer_is_short(self):
        fact = father_leave_fact('vợ tôi không đi làm không đóng bảo hiểm, tôi có đóng 2 năm, vợ sinh con thì nhà tôi có được '
                                 'trợ cấp gì không')
        self.assertIn('5.060.000 đồng', fact)
        self.assertLess(len(fact.split()), 170)


class RateRuleTests(unittest.TestCase):
    """Câu demo 22/12 "phải đóng bao nhiêu năm, hưởng bao nhiêu phần trăm": chưa có số năm đóng thì nêu mức theo số năm."""
    def test_both_sexes(self):
        fact = pension_rate_rule_fact('tôi sinh năm 2004 thì phải đóng bao nhiêu năm, được hưởng bao nhiêu phần trăm và nghỉ hưu năm nào')
        for part in ('khoản 1 Điều 66', '45%', '40%', '75%', '30 năm', '35 năm', '15 năm'):
            self.assertIn(part, fact)

    def test_one_sex(self):
        fact = pension_rate_rule_fact('tôi là nam, muốn hưởng lương hưu bao nhiêu phần trăm thì phải đóng mấy năm')
        self.assertIn('35 năm', fact)
        self.assertNotIn('lao động nữ', fact)

    def test_not_for_other_questions(self):
        for text in ('từ tháng 7 năm nay lương hưu tăng bao nhiêu phần trăm', 'nam đóng 25 năm thì lương hưu bao nhiêu phần trăm',
                     'suy giảm khả năng lao động bao nhiêu phần trăm thì được nghỉ hưu sớm', 'ốm đau hưởng bao nhiêu phần trăm',
                     'nghỉ hưu trước tuổi bị trừ bao nhiêu phần trăm lương hưu',
                     'người hưởng lương hưu được bảo hiểm y tế trả bao nhiêu phần trăm'):
            with self.subTest(text=text):
                self.assertIsNone(pension_rate_rule_fact(text))


class WorkAccidentTests(unittest.TestCase):
    """Đáp số theo ví dụ 3, ví dụ 5 của Thông tư 28/2021 (hệ số giống nhau, chỉ khác mức lương cơ sở)."""
    def test_monthly(self):
        # Ví dụ 5: 0,3 + (40 - 31) x 0,02 = 0,48.
        fact = work_accident_fact('tôi bị tai nạn lao động suy giảm khả năng lao động 40% thì được trợ cấp hằng tháng bao nhiêu')
        self.assertIn('khoản 2 Điều 49 Luật An toàn, vệ sinh lao động số 84/2015/QH13', fact)
        self.assertIn('48% mức lương cơ sở', fact)
        self.assertIn(vnd(0.48 * 2_530_000), fact)

    def test_once(self):
        # Ví dụ 3: 5 + (20 - 5) x 0,5 = 12,5 lần.
        fact = work_accident_fact('bị tai nạn lao động suy giảm 20% thì được trợ cấp bao nhiêu tiền')
        self.assertIn('khoản 2 Điều 48', fact)
        self.assertIn('12,5 lần', fact)
        self.assertIn(vnd(12.5 * 2_530_000), fact)

    def test_limits(self):
        self.assertIn('30% mức lương cơ sở', work_accident_fact('tai nạn lao động suy giảm 31% được trợ cấp bao nhiêu').split('Như vậy,')[1])
        self.assertIn('5 lần', work_accident_fact('bệnh nghề nghiệp suy giảm 5% được trợ cấp bao nhiêu').split('Như vậy,')[1])
        self.assertIn('chưa đủ', work_accident_fact('tai nạn lao động suy giảm 4% được trợ cấp bao nhiêu'))

    def test_other_questions(self):
        for text in ('suy giảm khả năng lao động 61% nghỉ hưu sớm được bao nhiêu', 'tai nạn lao động thì hồ sơ gồm gì'):
            self.assertIsNone(work_accident_fact(text))


class ReadThroughTests(unittest.TestCase):
    """Đọc lại 60 lời đáp k5: số đúng nhưng căn cứ, cách giải thích hoặc thứ tự còn sai."""
    LUMP = ('Theo khoản 2 Điều 89 Luật Bảo hiểm xã hội số 41/2024/QH15, giảm 0,5 tháng mỗi tháng. Như vậy, bằng 44 tháng lương hưu. '
            'Cụ thể, số tiền là 220.000.000 đồng.')

    def test_wrong_article_for_the_computed_amount_is_corrected(self):
        self.assertEqual(
            right_basis('Theo khoản 2 Điều 110 Luật Bảo hiểm xã hội số 41/2024/QH15, tuất một lần là 220.000.000 đồng. Bạn cần gì thêm?',
                        [self.LUMP]),
            'Theo khoản 2 Điều 89 Luật Bảo hiểm xã hội số 41/2024/QH15, tuất một lần là 220.000.000 đồng. Bạn cần gì thêm?')

    def test_right_article_or_other_topic_is_untouched(self):
        two = 'Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, x. Theo Điều 68 Luật này, được 25.000.000 đồng.'
        for answer, fact in (
                ('Theo điểm b khoản 2 Điều 89 Luật Bảo hiểm xã hội số 41/2024/QH15, là 220.000.000 đồng.', self.LUMP),
                ('Theo Điều 85 Luật Bảo hiểm xã hội số 41/2024/QH15, mai táng là 25.300.000 đồng.', self.LUMP),
                ('Theo Điều 110 Luật Bảo hiểm xã hội số 41/2024/QH15, thân nhân được hưởng.', self.LUMP),
                ('Theo Điều 13 Nghị định số 158/2025/NĐ-CP, được 25.000.000 đồng.', two)):
            with self.subTest(answer=answer):
                self.assertEqual(right_basis(answer, [fact]), answer)

    def test_funeral_allowance_for_voluntary_payers(self):
        fact = survivor_fact('người đang đóng bảo hiểm 5 năm chết thì tiền mai táng được bao nhiêu', TODAY)
        self.assertIn('Điều 109', fact)
        self.assertIn('60 tháng', fact)

    def test_triplets_with_surgery_show_the_sum(self):
        fact = father_leave_fact('vợ tôi sinh ba phải phẫu thuật thì tôi được nghỉ mấy ngày')
        self.assertIn('14 ngày', fact)
        self.assertIn('03 ngày', fact)
        self.assertIn('17 ngày', fact)

    def test_paid_years_are_tied_to_their_own_article(self):
        fact = retirement_fact('tôi sinh năm 2004 thì phải đóng bao nhiêu năm, được hưởng bao nhiêu phần trăm và nghỉ hưu năm nào', TODAY)
        self.assertTrue(fact.startswith('Theo điểm a khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15, '), fact)
        self.assertNotIn('Luật Bảo hiểm xã hội này', fact)

    def test_pension_month_comes_right_after_the_retirement_month(self):
        fact = retirement_fact('nữ sinh tháng 12 năm 1969 thì tháng mấy năm nào được nghỉ hưu', TODAY)
        self.assertRegex(fact, r'đủ tuổi nghỉ hưu vào tháng 12/2026\. Lương hưu tính từ tháng 1/2027')


class OfficialSetTests(unittest.TestCase):
    """Câu của bộ đề 120 câu bị tụt trong lần đo d1 (23/12)."""

    def test_withdrawal_with_odd_months_after_2014(self):
        fact = withdraw_once_fact('tôi đóng 2 năm 7 tháng từ năm 2015, bình quân lương 6 triệu, rút bảo hiểm xã hội một lần được bao nhiêu')
        self.assertIn('36.000.000 đồng', fact)
        fact = withdraw_once_fact('tôi đóng 1 năm 6 tháng từ năm 2015, bình quân lương 6 triệu, rút bảo hiểm xã hội một lần được bao nhiêu')
        self.assertIn('18.000.000 đồng', fact)


class SecondHardRoundTests(unittest.TestCase):
    """Đợt câu xoáy thứ hai (23/12): đáp số tính tay từ luật."""
    def test_pension_with_lump_sum_asked_together(self):
        fact = pension_rate_fact('tôi là nam đủ tuổi, đóng 36 năm 4 tháng, bình quân lương 12 triệu, lương hưu với trợ cấp một lần '
                                 'khi nghỉ hưu là bao nhiêu', TODAY)
        self.assertIn('75%', fact)
        self.assertEqual(fact.count('9.000.000 đồng'), 2)  # 75% × 12 triệu; 1,5 năm vượt × 0,5 × 12 triệu

    def test_unemployment_cap_uses_the_region_that_was_said(self):
        fact = unemployment_fact('tôi làm ở vùng 1, bình quân lương 6 tháng cuối 50 triệu, đóng thất nghiệp 3 năm, mỗi tháng nhận '
                                 'trợ cấp thất nghiệp bao nhiêu', TODAY)
        self.assertIn('26.550.000 đồng', fact)
        self.assertIn('12/2026', fact)
        home = unemployment_fact('nhà tôi ở vùng 1, bình quân lương 50 triệu, đóng thất nghiệp 3 năm, mỗi tháng nhận trợ cấp thất '
                                 'nghiệp bao nhiêu', TODAY)
        self.assertNotIn('26.550.000', home)

    def test_sick_pay_for_one_day(self):
        self.assertIn('312.500 đồng', sickness_rate_fact('tôi ốm nghỉ 1 ngày, lương đóng bảo hiểm 10 triệu thì được trả bao nhiêu'))
        self.assertNotIn('312.500', sickness_rate_fact('tôi ốm, lương 10 triệu, được nghỉ bao nhiêu ngày'))

    def test_withdrawal_said_in_other_words(self):
        self.assertIn('120.000.000 đồng', withdraw_once_fact('tôi đóng 8 năm từ 2016, lương bình quân 7 triệu 500 nghìn, định cư ở Mỹ '
                                                              'thì rút được bao nhiêu'))
        self.assertIn('90.000.000 đồng', withdraw_once_fact('tôi đóng 10 năm trong đó 4 năm trước 2014, bình quân 5 triệu, rút một lần '
                                                             'được bao nhiêu tiền'))
        self.assertIn('90.000.000 đồng', withdraw_once_fact('tôi đóng 10 năm trong đó 6 năm từ 2014, bình quân 5 triệu, rút một lần '
                                                             'được bao nhiêu tiền'))
        self.assertNotIn('000.000', withdraw_once_fact('tôi đóng 3 năm trong đó 4 năm trước 2014, bình quân 5 triệu, rút một lần '
                                                       'được bao nhiêu tiền'))

    def test_recovery_leave_after_caesarean(self):
        fact = maternity_recovery_fact('tôi mổ đẻ xong còn yếu thì được nghỉ dưỡng sức mấy ngày, bao nhiêu tiền một ngày')
        self.assertIn('Sinh mổ thì được nghỉ tối đa 07 ngày', fact)
        self.assertIn('759.000 đồng', fact)

    def test_monthly_survivor_benefit_of_a_worker(self):
        fact = survivor_fact('chồng tôi đóng bảo hiểm 18 năm thì mất, con tôi 10 tuổi được tuất hằng tháng bao nhiêu', TODAY)
        self.assertIn('khoản 1 Điều 87', fact)
        self.assertIn('1.265.000 đồng', fact)
        fact = survivor_fact('chồng tôi đóng bảo hiểm 9 năm thì mất, con tôi 10 tuổi được tuất hằng tháng bao nhiêu', TODAY)
        self.assertIn('chưa đủ 15 năm', fact)
        self.assertNotIn('1.265.000', fact)


class SecondRoundWrongAnswerTests(unittest.TestCase):
    """Lời đáp sai đọc được trong lần đo b1 (23/12)."""
    def test_miner_with_disability_has_no_age_limit(self):
        # Điểm c khoản 1 Điều 65; mốc tuổi tính giảm thấp hơn 10 tuổi: điểm c khoản 2 Điều 13 Nghị định 158/2025.
        fact = disability_pension_fact('tôi vừa làm hầm lò 16 năm vừa suy giảm khả năng lao động 61%, là nam 48 tuổi thì nghỉ hưu '
                                       'được chưa', TODAY)
        self.assertIn('không giới hạn tuổi', fact)
        self.assertIn('từ đủ 20 năm', fact.split('Như vậy')[1])
        # 2026: 61 tuổi 6 tháng - 10 = 51 tuổi 6 tháng; nghỉ trước 3 năm 6 tháng giảm 7%; đóng 22 năm được 49%.
        fact = disability_pension_fact('tôi là nam 48 tuổi, đóng bảo hiểm 22 năm, làm hầm lò 16 năm, suy giảm khả năng lao động 61% thì '
                                       'lương hưu bao nhiêu phần trăm', TODAY)
        self.assertIn('còn 42%', fact)
        short = disability_pension_fact('tôi là nam 48 tuổi, đóng bảo hiểm 22 năm, làm hầm lò 9 năm, suy giảm khả năng lao động 61% thì '
                                        'lương hưu bao nhiêu phần trăm', TODAY)
        self.assertIn('chưa đủ điều kiện', short)

    def test_waiting_until_the_person_is_old_enough_for_the_early_rule(self):
        # Nam 55 tuổi suy giảm 61%: 2026 trước 6 năm 6 tháng, chưa được nghỉ; 2028 là 57 tuổi, trước đúng 5 năm giảm 10%.
        fact = disability_pension_fact('nam 55 tuổi suy giảm 61% đóng 24 năm chờ thêm 2 năm nữa mới nghỉ hưu thì được bao nhiêu phần trăm',
                                       TODAY)
        self.assertIn('đến năm 2028 mới nghỉ, thì tỷ lệ lương hưu là 43%', fact)
        self.assertIn('Nghỉ ngay năm 2026 thì chưa đủ điều kiện', fact)

    def test_two_people_get_their_own_retirement_month(self):
        # Nam 5/1966: 61 tuổi 9 tháng, tháng 2/2028 là năm 2028 phải đủ 62 tuổi nên tháng 5/2028. Nữ 5/1972: 58 tuổi 4 tháng, 9/2030.
        for text in ('nam sinh tháng 5 năm 1966 và vợ sinh tháng 5 năm 1972 bao giờ nghỉ hưu',
                     'tôi sinh tháng 5 năm 1966, vợ tôi sinh tháng 5 năm 1972, bao giờ hai vợ chồng được nghỉ hưu'):
            with self.subTest(text=text):
                fact = retirement_fact(text, TODAY)
                self.assertIn('nam sinh tháng 5/1966', fact)
                self.assertIn('tháng 5/2028', fact)
                self.assertIn('nữ sinh tháng 5/1972', fact)
                self.assertIn('tháng 9/2030', fact)

    def test_wife_or_father_already_tells_the_sex(self):
        fact = retirement_fact('vợ tôi sinh tháng 5 năm 1972 thì bao giờ được nghỉ hưu?', TODAY)
        self.assertIn('tháng 9/2030', fact)
        self.assertNotIn('lao động nam sinh', fact)
        fact = retirement_fact('bố tôi sinh năm 1967 bao giờ nghỉ hưu', TODAY)
        self.assertIn('2029', fact)
        self.assertNotIn('lao động nữ sinh', fact)
        # Nhắc tới vợ nhưng hỏi cho mình thì chưa biết giới tính của người được tính tuổi.
        fact = retirement_fact('vợ tôi hỏi là tôi sinh năm 1972 thì bao giờ nghỉ hưu', TODAY)
        self.assertIn('lao động nam sinh', fact)


class RewrittenQuestionTests(unittest.TestCase):
    """Dữ kiện tính trên câu Gemini viết lại hoặc câu nói tắt (đo c1, 23/12)."""
    def test_miner_in_the_rewritten_wording(self):
        fact = disability_pension_fact('Nam giới 48 tuổi, có 16 năm làm công việc khai thác than trong hầm lò và bị suy giảm khả năng lao '
                                       'động 61%, đã đủ điều kiện hưởng lương hưu chưa?', TODAY)
        self.assertIn('không giới hạn tuổi', fact)

    def test_short_way_to_say_disability(self):
        for said in ('suy giảm 61%', 'suy giảm sức khỏe 61%', 'suy giảm sức lao động 61%', 'suy giảm khả năng lao động 61%'):
            with self.subTest(said=said):
                fact = disability_pension_fact(f'tôi là nam 57 tuổi {said} đóng 24 năm nghỉ hưu bây giờ được bao nhiêu phần trăm', TODAY)
                self.assertIn('còn 44%', fact)

    def facts(self, question, rewritten=None, *before):
        engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
        return engine._facts(AdaptiveRAG._grounded_question(rewritten or question, question, before))

    def test_birth_year_of_a_wife_is_not_childbirth(self):
        self.assertIsNone(father_leave_fact('vợ tôi sinh tháng 5 năm 1972 thì bao giờ được nghỉ hưu?'))
        self.assertIsNone(father_leave_fact('chồng sinh 1967, vợ sinh năm 1971 thì bao giờ nghỉ hưu'))
        self.assertIsNotNone(father_leave_fact('vợ tôi sinh tháng 5 năm 2026 thì tôi được nghỉ mấy ngày'))

    def test_couple_when_the_wife_is_the_asker(self):
        fact = retirement_fact('chồng em sinh năm 1967 đã đóng 32 năm, em sinh năm 1971 đóng 27 năm, hai vợ chồng bao giờ được nghỉ '
                               'hưu', TODAY)
        self.assertIn('nam sinh năm 1967', fact)
        self.assertIn('nữ sinh năm 1971', fact)
        self.assertIn('năm 2028 hoặc năm 2029', fact)


class HealthCardGapTests(unittest.TestCase):
    """a5_44 23/12: ngắt 2 tháng mà bị trả lời là phải chờ 30 ngày."""
    def fact(self, text):
        engine = AdaptiveRAG.__new__(AdaptiveRAG)
        engine.today = lambda: date(2026, 12, 23)
        return ' '.join(engine._facts(text))

    def test_short_gap_is_usable_from_the_day_of_payment(self):
        for text in ('quên đóng bảo hiểm y tế 2 tháng rồi đóng lại thì thẻ có dùng ngay không',
                     'Thẻ bảo hiểm y tế của tôi hết hạn 1 tháng, đóng tiếp thì có phải chờ 30 ngày không?'):
            with self.subTest(text=text):
                self.assertIn('dùng được từ ngày đóng tiền', self.fact(text))
                self.assertIn('khoản 9 Điều 13 Nghị định số 188/2025/NĐ-CP', self.fact(text))

    def test_long_gap_waits_thirty_days(self):
        self.assertIn('sau 30 ngày', self.fact('tôi dừng đóng bảo hiểm y tế 4 tháng rồi mua lại thì bao giờ thẻ dùng được'))

    def test_five_years_running_is_still_its_own_question(self):
        self.assertIn('5 năm liên tục', self.fact('tôi quên đóng bảo hiểm y tế 2 tháng thì có mất 5 năm liên tục không'))

    def test_household_owner_gets_the_rule_for_owners(self):
        self.assertIn('khoản 4 Điều 33', self.fact('chủ hộ kinh doanh có được hưởng thai sản không'))


if __name__ == '__main__':
    unittest.main()
