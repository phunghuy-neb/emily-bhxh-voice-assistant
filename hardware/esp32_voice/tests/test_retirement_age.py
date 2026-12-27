import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from retirement_age import retirement_age, retirement_fact

TODAY = date(2026, 11, 27)


class RetirementAgeTests(unittest.TestCase):
    def test_roadmap_values_from_article_169(self):
        self.assertEqual(retirement_age('nam', 2021), (60, 3))
        self.assertEqual(retirement_age('nam', 2026), (61, 6))
        self.assertEqual(retirement_age('nu', 2026), (57, 0))
        self.assertEqual(retirement_age('nam', 2030), (62, 0))
        self.assertEqual(retirement_age('nu', 2030), (58, 4))
        self.assertEqual(retirement_age('nu', 2035), (60, 0))
        self.assertEqual(retirement_age('nu', 2040), (60, 0))

    def test_before_2021_uses_old_ages(self):
        self.assertEqual(retirement_age('nam', 2019), (60, 0))
        self.assertEqual(retirement_age('nu', 2019), (55, 0))

    def test_fact_for_year_question(self):
        fact = retirement_fact('Tuổi nghỉ hưu năm 2026 là bao nhiêu?', TODAY)
        self.assertIn('khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14', fact)
        self.assertIn('năm 2026', fact)
        self.assertIn('61 tuổi 6 tháng', fact)
        self.assertIn('đủ 57 tuổi', fact)
        self.assertIn('điều kiện lao động bình thường', fact)

    def test_fact_for_2030(self):
        fact = retirement_fact('Tuổi nghỉ hưu năm 2030 là bao nhiêu?', TODAY)
        self.assertIn('đủ 62 tuổi với lao động nam', fact)
        self.assertIn('đủ 58 tuổi 4 tháng với lao động nữ', fact)

    def test_personal_age_without_year_uses_today(self):
        fact = retirement_fact('Tôi là nữ 56 tuổi, đã đóng bảo hiểm xã hội 16 năm, '
                               'tôi có được hưởng lương hưu không?', TODAY)
        self.assertIn('năm 2026', fact)
        self.assertIn('đủ 57 tuổi', fact)

    def test_age_and_year_in_question(self):
        fact = retirement_fact('Tôi nam 61 tuổi năm 2026 đã nghỉ hưu được chưa?', TODAY)
        self.assertIn('61 tuổi 6 tháng', fact)

    def test_birth_year_and_document_year_are_not_retirement_year(self):
        fact = retirement_fact('Tôi sinh năm 1966, theo Luật 41/2024/QH15 thì tuổi nghỉ hưu là bao nhiêu?', TODAY)
        # Năm sinh không phải năm hỏi: người sinh 1966 được tính năm đủ tuổi của chính mình (từ 22/12, cả nam và nữ).
        self.assertIn('vào năm 2027 hoặc năm 2028, tùy tháng sinh', fact)
        self.assertNotIn('Trong năm 1966', fact)

    def test_no_fact_without_retirement_age_topic(self):
        self.assertIsNone(retirement_fact('Mức đóng bảo hiểm xã hội tự nguyện?', TODAY))
        self.assertIsNone(retirement_fact(
            'Cần đóng bảo hiểm xã hội tối thiểu bao nhiêu năm để được hưởng lương hưu?', TODAY))
        self.assertIsNone(retirement_fact(
            'Bà tôi 76 tuổi có được hưởng trợ cấp hưu trí xã hội không?', TODAY))



class EarlyRetirementWordingTests(unittest.TestCase):
    def test_early_retirement_mentions_ten_year_cases(self):
        # Rà soát 28/11: "sớm tối đa 5 tuổi" bỏ sót Điều 64, 65 Luật BHXH 2024 (thấp hơn tối đa 10 tuổi).
        from datetime import date
        from retirement_age import retirement_fact
        fact = retirement_fact('Tuổi nghỉ hưu của lao động nữ năm 2027 là bao nhiêu', date(2026, 11, 28))
        self.assertIn('thấp hơn tối đa 10 tuổi', fact)
        self.assertIn('Điều 64, Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15', fact)
        self.assertNotIn('sớm hoặc muộn hơn tối đa 5 tuổi', fact)

    def test_start_year_is_not_retirement_year(self):
        from datetime import date
        from retirement_age import retirement_fact
        fact = retirement_fact('Tôi bắt đầu đóng BHXH năm 2000, năm 2026 đủ tuổi nghỉ hưu chưa?', date(2026, 11, 28))
        self.assertIn('năm 2026', fact)
        self.assertIn('đủ 61 tuổi 6 tháng', fact)

    def test_cleaned_start_year_and_from_year(self):
        from datetime import date
        from retirement_age import retirement_fact
        today = date(2026, 11, 28)
        self.assertIn('năm 2026', retirement_fact('Tôi bắt đầu đóng bảo hiểm xã hội năm 2000, năm 2026 đủ tuổi nghỉ hưu chưa?', today))
        self.assertIn('đủ 62 tuổi với lao động nam', retirement_fact('Từ năm 2028 tuổi nghỉ hưu của nam là bao nhiêu?', today))

    def test_when_can_i_retire_without_age_word(self):
        # DT038 "tôi nghỉ hưu được chưa": vẫn nêu tuổi nghỉ hưu năm nay.
        from datetime import date
        from retirement_age import retirement_fact
        self.assertIn('năm 2026', retirement_fact('tôi nghỉ hưu được chưa', date(2026, 11, 28)))
        self.assertIsNone(retirement_fact('nghỉ hưu rồi có được đóng bảo hiểm y tế không', date(2026, 11, 28)))

    def test_verdict_when_person_is_younger_than_required(self):
        # DT041: Gemini có tuổi 61 tuổi 9 tháng mà vẫn trả "chưa đủ điều kiện để kết luận".
        fact = retirement_fact('năm 2027 tôi nam 60 tuổi thì nghỉ hưu được chưa', TODAY)
        self.assertIn('Như vậy, lao động nam 60 tuổi trong năm 2027 chưa đủ tuổi nghỉ hưu. Tuổi nghỉ hưu năm 2027 '
                      'trong điều kiện lao động bình thường là đủ 61 tuổi 9 tháng.', fact)
        # 2028 mới 61 tuổi, chưa đủ 62; 2029 tròn 62 tuổi.
        self.assertIn('vào khoảng năm 2029, khi đủ 62 tuổi', fact)

    def test_younger_person_gets_own_retirement_year_not_this_years_age(self):
        # C18 NT018: nữ 50 tuổi năm 2026 được nói "tuổi cần đạt là đủ 57 tuổi"; lộ trình tăng đến 60 tuổi năm 2035
        # nên người này đủ tuổi khoảng năm 2036, khi 60 tuổi.
        fact = retirement_fact('nữ 50 tuổi mới đóng bảo hiểm 10 năm thì sau này có lương hưu không', TODAY)
        self.assertNotIn('Tuổi cần đạt là đủ 57 tuổi', fact)
        self.assertIn('vào khoảng năm 2036, khi đủ 60 tuổi', fact)
        self.assertIn('đủ 15 năm', fact)

    def test_verdict_when_whole_years_cannot_decide(self):
        # S011: 61 tuổi năm 2026 có thể chưa tròn 61 tuổi 6 tháng.
        fact = retirement_fact('Tôi nam 61 tuổi năm 2026 đã nghỉ hưu được chưa?', TODAY)
        self.assertIn('Như vậy, lao động nam 61 tuổi trong năm 2026 đủ tuổi nghỉ hưu trong điều kiện lao động bình thường '
                      'khi tròn 61 tuổi 6 tháng', fact)

    def test_verdict_when_person_is_old_enough(self):
        fact = retirement_fact('tôi là nữ 58 tuổi nghỉ hưu được chưa', TODAY)
        self.assertIn('Như vậy, lao động nữ 58 tuổi trong năm 2026 đã đủ tuổi nghỉ hưu trong điều kiện lao động bình '
                      'thường. Tuổi cần đạt là đủ 57 tuổi.', fact)
        self.assertIn('đủ 15 năm', fact)

    def test_no_verdict_without_sex_or_with_country_name(self):
        for question in ('Tôi 60 tuổi nghỉ hưu được chưa', 'Người Việt Nam 60 tuổi nghỉ hưu được chưa',
                         'nam 60 tuổi hay nữ 55 tuổi thì được nghỉ hưu'):
            self.assertNotIn('tuổi trong năm', retirement_fact(question, TODAY), question)


class BirthMonthTests(unittest.TestCase):
    # Tầng A khung huu_nam_sinh: nữ sinh 8/1972 → 58 tuổi 4 tháng năm 2030 → tháng 12/2030; nữ 4/1970 → 8/2027.
    def test_retirement_month_from_birth(self):
        from datetime import date
        from retirement_age import retirement_fact
        fact = retirement_fact('Tôi là nữ sinh tháng 8/1972, làm việc bình thường thì tháng năm nào đủ tuổi nghỉ hưu?',
                               date(2026, 11, 29))
        self.assertIn('tháng 12/2030', fact)
        self.assertIn('58 tuổi 4 tháng', fact)
        fact = retirement_fact('nữ sinh tháng 4 năm 1970 bao giờ được nghỉ hưu', date(2026, 11, 29))
        self.assertIn('tháng 8/2027', fact)
        fact = retirement_fact('nam sinh 3/1966 khi nào nghỉ hưu', date(2026, 11, 29))
        self.assertIn('tháng 12/2027', fact)


    def test_birth_year_without_month(self):
        # Thử giọng 30/11: "nam sinh năm 1970" không có tháng → không tính sẵn, Gemini đáp "56 tuổi 6 tháng năm 2026".
        from datetime import date
        from retirement_age import retirement_fact
        fact = retirement_fact('nam sinh năm 1970 thì khi nào nghỉ hưu.', date(2026, 11, 30))
        self.assertIn('vào năm 2032', fact)
        self.assertIn('62 tuổi', fact)
        self.assertNotIn('56 tuổi', fact)
        # Nữ sinh 1974: tùy tháng sinh, đủ tuổi năm 2033 hoặc 2034.
        fact = retirement_fact('nữ sinh năm 1974 khi nào được nghỉ hưu', date(2026, 11, 30))
        self.assertIn('2033', fact)
        self.assertIn('2034', fact)
        self.assertIn('tùy tháng sinh', fact)



class EverydayRetirementQuestionTests(unittest.TestCase):
    """Buổi thử 22/12: hỏi tự nhiên thì không có dữ kiện tính sẵn nên lời đáp không ra năm nghỉ hưu."""
    TODAY = date(2026, 12, 22)

    def fact(self, question):
        return retirement_fact(question, self.TODAY) or ''

    def test_ways_to_ask_for_the_year(self):
        for ask in ('nghỉ hưu năm nào', 'nghỉ hưu vào năm nào', 'năm nào thì được nghỉ hưu', 'khi nào được về hưu',
                    'bao giờ thì về hưu', 'bao lâu nữa được nghỉ hưu', 'còn mấy năm nữa thì được về hưu',
                    'được nghỉ hưu năm bao nhiêu', 'bao nhiêu năm nữa mới được nghỉ hưu', 'bao nhiêu tuổi thì về hưu'):
            with self.subTest(ask=ask):
                self.assertIn('vào năm 2066', self.fact(f'tôi là nam sinh năm 2004 {ask}'))

    def test_questions_about_other_years_have_no_fact(self):
        for question in ('lương hưu tăng từ năm nào', 'đóng bao nhiêu năm thì được nghỉ hưu',
                         'đóng bao nhiêu năm thì được hưởng lương hưu', 'về hưu rồi có được đóng bảo hiểm y tế không',
                         'nghỉ hưu rồi thì năm nào được tăng lương hưu'):
            with self.subTest(question=question):
                self.assertEqual(self.fact(question), '')

    def test_birth_year_without_sex_gives_both(self):
        fact = self.fact('tôi sinh năm 2004 thì nghỉ hưu năm nào')
        self.assertIn('lao động nam sinh năm 2004', fact)
        self.assertIn('vào năm 2066', fact)
        self.assertIn('lao động nữ sinh năm 2004', fact)
        self.assertIn('vào năm 2064', fact)

    def test_age_without_sex_gives_both_years(self):
        fact = self.fact('tôi 50 tuổi thì bao giờ được nghỉ hưu')
        self.assertIn('vào khoảng năm 2038, khi đủ 62 tuổi', fact)
        self.assertIn('vào khoảng năm 2036, khi đủ 60 tuổi', fact)

    def test_underground_coal_miner(self):
        # Điểm c khoản 1 Điều 64: đủ 15 năm khai thác than trong hầm lò, thấp hơn tối đa 10 tuổi.
        fact = self.fact('tôi là nam thợ mỏ than hầm lò sinh năm 1976 làm 20 năm bao lâu nữa được nghỉ hưu')
        self.assertIn('điểm c khoản 1 Điều 64', fact)
        self.assertIn('sớm nhất vào năm 2027 hoặc năm 2028, tùy tháng sinh', fact)
        self.assertIn('51 tuổi 9 tháng đến 52 tuổi', fact)
        self.assertNotIn('vào năm 2037', fact)

    def test_miner_with_short_time_underground(self):
        fact = self.fact('nam sinh năm 1976 làm thợ lò than 10 năm khi nào được nghỉ hưu')
        self.assertIn('từ đủ 15 năm', fact)
        self.assertIn('vào năm 2038', fact)
        self.assertNotIn('sớm nhất vào năm', fact)

    def test_miner_who_gives_age(self):
        fact = self.fact('tôi là nam thợ lò than 45 tuổi khi nào được nghỉ hưu')
        self.assertIn('sớm nhất vào khoảng năm 2033, khi đủ 52 tuổi', fact)
        self.assertIn('điểm c khoản 1 Điều 64', fact)

    def test_plain_miner_is_told_the_rule_is_for_underground_coal(self):
        fact = self.fact('tôi là nam thợ mỏ sinh năm 1976 bao lâu nữa được nghỉ hưu')
        self.assertIn('chỉ dành cho người khai thác than trong hầm lò', fact)

    def test_heavy_job(self):
        # Khoản 3 Điều 169, bảng khoản 2 Điều 5 NĐ 135/2020: nam từ năm 2028 thấp nhất 57 tuổi.
        fact = self.fact('nam sinh năm 1975 làm nghề nặng nhọc độc hại 18 năm nghỉ hưu năm nào')
        self.assertIn('sớm nhất vào năm 2032', fact)
        self.assertIn('57 tuổi', fact)

    def test_job_that_is_not_heavy(self):
        fact = self.fact('nam sinh năm 1975 không làm nghề nặng nhọc nghỉ hưu năm nào')
        self.assertIn('vào năm 2037', fact)
        self.assertNotIn('sớm nhất', fact)


class ShortFactTests(unittest.TestCase):
    """Buổi thử 22/12: hỏi năm nghỉ hưu mà robot đọc cả ngoại lệ không ai hỏi."""
    def fact(self, question):
        return retirement_fact(question, date(2026, 12, 23))

    def test_known_birth_year_has_no_unasked_exceptions(self):
        for question in ('tôi sinh năm 2004 thì nghỉ hưu năm nào', 'nam sinh tháng 4/1966 bao giờ được nghỉ hưu',
                         'tôi là nữ 50 tuổi, bao giờ được nghỉ hưu'):
            with self.subTest(question=question):
                fact = self.fact(question)
                self.assertIn('khoản 2 Điều 169', fact)
                self.assertNotIn('chuyên môn, kỹ thuật cao', fact)
                self.assertNotIn('nặng nhọc', fact)
                self.assertLess(len(fact.split()), 130)

    def test_exceptions_stay_when_asked(self):
        self.assertIn('nặng nhọc', self.fact('tôi sinh năm 1970 là nam, có được nghỉ hưu sớm không, bao nhiêu tuổi'))


if __name__ == '__main__':
    unittest.main()
