"""Lỗi thấy khi hỏi thật 100 câu mới và chạy thử kịch bản demo (23/12)."""
import unittest

from tests.test_wide_round_two import facts as _facts
from adaptive_rag import direct_answer, drop_fact_label, one_paragraph, right_document
from people import short_reply, with_known


def facts(text):
    said = _facts(text)
    return [said] if isinstance(said, str) else list(said)


class LabelInsideBasisTest(unittest.TestCase):
    def test_label_before_a_law_name(self):
        self.assertEqual(drop_fact_label('Có. Theo dữ kiện tính sẵn theo Luật Bảo hiểm xã hội số 41/2024/QH15, chủ hộ đóng 3%.'),
                         'Có. Theo Luật Bảo hiểm xã hội số 41/2024/QH15, chủ hộ đóng 3%.')

    def test_rules_in_the_label(self):
        self.assertEqual(drop_fact_label('Không đúng luật. Theo quy định tại phần dữ kiện tính sẵn, lao động nữ được nghỉ 6 tháng.'),
                         'Không đúng luật. Lao động nữ được nghỉ 6 tháng.')


class SentenceShapeTest(unittest.TestCase):
    def test_space_after_a_full_stop(self):
        self.assertEqual(one_paragraph('Được nghỉ sớm hơn tối đa 10 tuổi.Tuổi nghỉ hưu là 51 tuổi 6 tháng.'),
                         'Được nghỉ sớm hơn tối đa 10 tuổi. Tuổi nghỉ hưu là 51 tuổi 6 tháng.')
        self.assertEqual(one_paragraph('Ở TP.HCM, mức là 5.310.000 đồng.'), 'Ở TP.HCM, mức là 5.310.000 đồng.')


class RefusedThoughWorkedOutTest(unittest.TestCase):
    def test_direct_answer(self):
        question = 'em 17 tuổi thì một ngày làm nhiều nhất bao nhiêu giờ'
        said = direct_answer(question, facts(question))
        self.assertTrue(said.startswith('17 tuổi được làm tối đa 8 giờ một ngày'), said)
        self.assertIn('Căn cứ là khoản 2 Điều 146 Bộ luật Lao động', said)

    def test_nothing_worked_out(self):
        for question in ('hôm nay giá vàng bao nhiêu', 'cách nấu phở bò', 'nghỉ sinh có được cộng ngày phép năm không'):
            self.assertIsNone(direct_answer(question, []))


class WorkedOutNumberIsSaidTest(unittest.TestCase):
    question = 'bảo hiểm thất nghiệp mỗi tháng tối đa được bao nhiêu'


    def test_article_of_another_document(self):
        said = 'Mức tối đa bằng 5 lần lương tối thiểu vùng. Theo khoản 1 Điều 39 Nghị định số 374/2025/NĐ-CP, mức hưởng bằng 60% bình quân lương.'
        self.assertEqual(right_document(said, facts(self.question)),
                         'Mức tối đa bằng 5 lần lương tối thiểu vùng. Theo khoản 1 Điều 39 Luật Việc làm số 74/2025/QH15, mức hưởng bằng 60% bình quân lương.')
        kept = 'Theo khoản 2 Điều 11 Nghị định số 374/2025/NĐ-CP, được hỗ trợ học nghề.'
        self.assertEqual(right_document(kept, facts(self.question)), kept)


class FollowUpTest(unittest.TestCase):
    asked = 'Có thể được, nếu bạn là lao động nữ. Bạn đã đóng bảo hiểm xã hội được bao nhiêu năm?'

    def test_sex_said_with_the_years(self):
        full = short_reply('Nữ, đóng được 16 năm rồi.', 'Tôi 57 tuổi thì đã nghỉ hưu được chưa?', self.asked) or with_known(
            'Nữ, đóng được 16 năm rồi.', ['Tôi 57 tuổi thì đã nghỉ hưu được chưa?'])
        for part in ('nữ', '16 năm', '57 tuổi', 'nghỉ hưu'):
            self.assertIn(part, full.lower())
        self.assertIn('nữ', short_reply('nữ, 16 năm', 'Tôi 57 tuổi thì đã nghỉ hưu được chưa?', self.asked).lower())


class SurvivorClaimLateTest(unittest.TestCase):
    def test_years_later(self):
        said = ' '.join(facts('bố mất 5 năm rồi giờ mới biết có tiền tuất thì còn xin được không'))
        self.assertIn('khoản 1 Điều 92', said)
        self.assertIn('giải trình', said)
        self.assertIn('Như vậy, có', said)


if __name__ == '__main__':
    unittest.main()
