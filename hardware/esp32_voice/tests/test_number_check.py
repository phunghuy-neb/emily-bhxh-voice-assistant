import unittest

from number_check import drop_strange, strange_numbers

LAW = 'Theo khoản 1 Điều 39, mức hưởng hằng tháng bằng 60% lương bình quân của 06 tháng gần nhất, tối đa 12 tháng. Mức tham chiếu là 2.530.000 đồng.'


class NumberCheckTests(unittest.TestCase):
    def test_number_nobody_gave_is_strange(self):
        self.assertEqual(strange_numbers('Bạn đóng 16 năm rồi và được 57.000.000 đồng.', [LAW, 'lương 9 triệu thì được nhiêu']), ['16', '57000000'])

    def test_numbers_from_the_law_or_the_question(self):
        self.assertEqual(strange_numbers('Mỗi tháng được 60% trong tối đa 12 tháng, tính từ 6 tháng gần nhất.', [LAW]), [])
        self.assertEqual(strange_numbers('Lương 9.000.000 đồng thì đủ.', ['lương chín triệu']), [])
        self.assertEqual(strange_numbers('Bạn đóng 2 năm 6 tháng.', ['đóng 30 tháng']), [])

    def test_simple_sums_are_allowed(self):
        self.assertEqual(strange_numbers('Mỗi tháng được 5.400.000 đồng.', [LAW, 'lương 9 triệu']), [])
        self.assertEqual(strange_numbers('Mai táng phí là 25.300.000 đồng.', ['bằng 10 lần mức tham chiếu 2.530.000 đồng']), [])
        self.assertEqual(strange_numbers('Mỗi tháng bạn đóng 1.050.000 đồng, bằng 10,5%.', ['người lao động đóng 8%, 1,5% và 1%', 'lương 10 triệu']), [])
        self.assertEqual(strange_numbers('Bạn còn thiếu 3 năm.', ['đóng đủ 15 năm', 'tôi đóng 12 năm']), [])

    def test_law_must_be_in_the_text_given(self):
        # 23/12: chuyện năm 2017 được trả lời bằng Luật 58/2014, văn bản không có trong kho.
        law = 'Nguồn: Luật Bảo hiểm xã hội số 41/2024/QH15. Điều 64. Người lao động đủ điều kiện hưởng lương hưu.'
        self.assertEqual(strange_numbers('Theo khoản 3 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15 thì được.', [law]), [])
        self.assertEqual(strange_numbers('Theo Điều 31 Luật Bảo hiểm xã hội số 58/2014/QH13 thì được.', [law]), ['58/2014/QH13', 'Điều 31'])

    def test_only_the_bad_sentence_goes(self):
        said = 'Mỗi tháng bạn được 60% lương bình quân. Như vậy bạn đã đóng 16 năm. Bạn nộp hồ sơ sớm nhé.'
        self.assertEqual(drop_strange(said, [LAW]), 'Mỗi tháng bạn được 60% lương bình quân. Bạn nộp hồ sơ sớm nhé.')

    def test_month_must_go_with_its_year(self):
        law = 'Bạn đủ tuổi vào tháng 7 năm 2027. Luật có hiệu lực từ ngày 01/7/2025.'
        self.assertEqual(strange_numbers('Từ 01/7/2025, bạn chờ tới tháng 7 năm 2027.', [law]), [])
        self.assertEqual(strange_numbers('Bạn chờ tới tháng 4 năm 2027.', [law]), ['202704'])


if __name__ == '__main__':
    unittest.main()
