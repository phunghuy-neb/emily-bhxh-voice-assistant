"""Cách nói đời thường ("lãnh", "nhiêu", "lấy một cục", "đẻ đôi"): bộ tính phải ra cùng kết quả như cách nói chuẩn."""
import re
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG
from question_text import clean_question, plain_wording

TODAY = date(2026, 12, 23)

# (câu hỏi, các kết quả lời đáp bắt buộc có); con số tính tay theo điều luật ghi trong từng dòng.
CASES = (
    # Điều 66: nữ 45% + 2% × 10 năm; nam 45% + 2% × 12 năm = 69% × 8 triệu.
    ('nữ đủ tuổi hưu có 25 năm bảo hiểm thì hưởng bao nhiêu %', '65%'),
    ('ba tôi đủ tuổi rồi, đóng được 32 năm, lương bình quân 8 triệu thì lãnh lương hưu bao nhiêu một tháng', '69%', '5.520.000 đồng'),
    # 21 năm 6 tháng tính là 21,5 năm: 45% + 13% = 58% × 6 triệu.
    ('mẹ em đủ tuổi nghỉ hưu đóng 21 năm rưỡi lương bình quân 6 triệu, mỗi tháng lĩnh được bao nhiêu lương hưu', '3.480.000 đồng'),
    ('lương hưu của tôi được nhiêu nếu tôi là nữ đủ tuổi đóng 28 năm bình quân 7 triệu', '4.970.000 đồng'),
    ('nam 60 tuổi suy giảm khả năng lao động 62%, đóng 30 năm, lương bình quân 10 triệu, nghỉ hưu sớm được bao nhiêu tiền một tháng',
     '62%', '6.200.000 đồng'),
    # Phụ lục I Nghị định 135/2020.
    ('tôi sinh ngày 2 tháng 9 năm 1968, nam, bao giờ đủ tuổi hưu', '2030'),
    ('nữ sinh năm 1975 mấy tuổi thì về hưu', '60 tuổi'),
    # Điều 70: 02 tháng mỗi năm từ 2014, 1,5 tháng mỗi năm trước 2014.
    ('em đóng bảo hiểm được 3 năm từ 2021, lương 6 triệu, giờ muốn lấy một cục thì được bao nhiêu', '36.000.000 đồng'),
    ('đóng 2 năm trước 2014 với 9 năm sau 2014 lương bình quân 5 triệu lãnh bảo hiểm một lần bao nhiêu tiền', '105.000.000 đồng'),
    # Điều 39 Luật Việc làm: 60%; 30 tháng đóng thì hưởng 3 tháng.
    ('em đóng bhtn được 4 năm, bình quân lương 9 triệu, nghỉ việc thì lãnh thất nghiệp mỗi tháng bao nhiêu và mấy tháng',
     '4 tháng', '5.400.000 đồng'),
    ('làm được 2 năm rưỡi có đóng thất nghiệp thì lĩnh được mấy tháng thất nghiệp', '3 tháng'),
    ('lương đóng bảo hiểm 12 triệu, tiền thất nghiệp hàng tháng được nhiêu', '7.200.000 đồng'),
    # Điều 45: 8 triệu × 75% / 24 × 3 ngày.
    ('em bị ốm xin nghỉ 3 ngày, lương đóng bảo hiểm 8 triệu thì được bảo hiểm trả bao nhiêu', '750.000 đồng'),
    # Điều 59, Điều 58: 6 tháng × 8 triệu + 2 × 2.530.000; sinh đôi 7 tháng × 10 triệu + 4 × 2.530.000.
    ('em sinh con, lương bình quân 6 tháng là 8 triệu thì tiền thai sản được bao nhiêu', '48.000.000 đồng', '5.060.000 đồng'),
    ('em đẻ đôi lương bình quân 10 triệu thì được nhận tổng bao nhiêu tiền thai sản', '70.000.000 đồng', '80.120.000 đồng'),
    ('vợ em đẻ mổ thì em được nghỉ mấy ngày', '07 ngày'),
    ('vợ sinh con chồng có được trợ cấp gì không, vợ ở nhà nội trợ', '5.060.000 đồng'),
    # Điều 48, 49 Luật An toàn, vệ sinh lao động: 5 + 5 × 0,5 = 7,5 lần; 30% + 14 × 2% = 58%.
    ('em bị tai nạn lao động giám định 10% thì được trợ cấp bao nhiêu', '18.975.000 đồng'),
    ('tai nạn lao động mất 45% sức lao động thì mỗi tháng được bao nhiêu', '1.467.400 đồng'),
    # 10,5%; 21,5%; tự nguyện 22% (khoản 1 Điều 36).
    ('lương 9 triệu rưỡi thì mỗi tháng trừ bao nhiêu bảo hiểm', '997.500 đồng'),
    ('một tháng em phải nộp bao nhiêu bảo hiểm với mức lương 6 triệu', '630.000 đồng'),
    ('công ty đóng cho em bao nhiêu tiền bảo hiểm nếu lương 7 triệu', '1.505.000 đồng'),
    ('thu nhập 5 triệu đóng bảo hiểm tự nguyện một tháng hết bao nhiêu', '1.100.000 đồng'),
    ('muốn đóng tự nguyện mức 3 triệu thì một tháng bao nhiêu tiền', '660.000 đồng'),
    ('đóng bảo hiểm xã hội tự nguyện theo mức 4 triệu rưỡi thì mỗi tháng nộp bao nhiêu', '990.000 đồng'),
    # Nam 35 năm: 75% × 12 triệu; 4 năm từ 2020: 8 tháng × 5 triệu.
    ('anh trai tôi đủ tuổi, có 35 năm đóng bảo hiểm, bình quân 12 triệu, hưu được bao nhiêu tiền', '75%', '9.000.000 đồng'),
    ('nghỉ việc rồi muốn rút hết bảo hiểm xã hội, đóng 4 năm từ 2020 lương 5 triệu thì cầm về bao nhiêu tiền', '40.000.000 đồng'),
    # 12 triệu × 75% / 24 × 2 ngày; 9,6 triệu × 75% / 24 × 5 ngày.
    ('em bị sốt nghỉ 2 ngày có giấy bệnh viện, lương 12 triệu, bảo hiểm trả mấy đồng', '750.000 đồng'),
    ('nghỉ ốm 5 ngày lương 9 triệu 6 được bao nhiêu tiền', '1.500.000 đồng'),
    ('chồng em được nghỉ mấy bữa khi em sinh thường', '05 ngày'),
    ('em sinh bé đầu thì được nghỉ mấy tháng', '06 tháng'),
    ('sinh bé thứ hai được nghỉ mấy tháng', '07 tháng'),
    ('bà 76 tuổi không có lương hưu thì được trợ cấp bao nhiêu một tháng', '500.000 đồng'),
    ('đóng bảo hiểm được 12 năm thì còn thiếu mấy năm nữa mới có lương hưu', '3 năm'),
    ('sẩy thai 8 tuần được nghỉ mấy ngày', '20 ngày'),
)


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class EverydayWordingTests(unittest.TestCase):

    def test_father_is_a_man(self):
        said = ' '.join(facts('ba tôi đủ tuổi rồi, đóng được 32 năm, lương bình quân 8 triệu thì lãnh lương hưu bao nhiêu một tháng'))
        self.assertNotIn('lao động nữ có tỷ lệ', said)

    def test_asking_unemployment_money_does_not_bring_the_contribution(self):
        said = ' '.join(facts('em đóng bhtn được 4 năm, bình quân lương 9 triệu, nghỉ việc thì lãnh thất nghiệp mỗi tháng bao nhiêu'))
        self.assertNotIn('10,5%', said)

    def test_husband_retiring_is_not_paternity_leave(self):
        self.assertNotIn('Điều 53', ' '.join(facts('chồng em được nghỉ hưu chưa, sinh năm 1965')))

    def test_under_a_limit_belongs_to_the_band_below(self):
        # Khoản 1 Điều 52: dưới 05 tuần 10 ngày; từ đủ 05 đến dưới 13 tuần 20 ngày; từ đủ 13 đến dưới 22 tuần 40 ngày.
        for weeks, days in (('dưới 5 tuần', '10 ngày'), ('chưa đủ 5 tuần', '10 ngày'), ('5 tuần', '20 ngày'), ('dưới 13 tuần', '20 ngày'),
                            ('13 tuần', '40 ngày'), ('từ đủ 5 tuần đến dưới 13 tuần', '20 ngày'), ('chưa đến 22 tuần', '40 ngày')):
            with self.subTest(weeks):
                self.assertIn(f'nên được nghỉ tối đa {days}', ' '.join(facts(f'sảy thai khi thai {weeks} được nghỉ bao nhiêu ngày')))


    def test_sick_pay_stops_at_the_yearly_limit(self):
        # 312.500 đồng một ngày; dưới 15 năm tối đa 30 ngày, nghề nặng nhọc 40 ngày (khoản 1 Điều 43).
        said = ' '.join(facts('nghỉ ốm 40 ngày đóng 10 năm lương 10 triệu được bao nhiêu tiền'))
        self.assertIn('9.375.000 đồng', said)
        self.assertNotIn('12.500.000 đồng', said)
        self.assertIn('12.500.000 đồng', ' '.join(facts('làm nghề nặng nhọc nghỉ ốm 40 ngày đóng 10 năm lương 10 triệu được bao nhiêu tiền')))
        self.assertIn('12.500.000 đồng', ' '.join(facts('nghỉ ốm 40 ngày đóng 16 năm lương 10 triệu được bao nhiêu tiền')))
        unknown = ' '.join(facts('nghỉ ốm 40 ngày lương 10 triệu được bao nhiêu tiền'))
        self.assertNotIn('12.500.000 đồng', unknown)
        self.assertIn('30 ngày một năm nếu đã đóng dưới 15 năm', unknown)

    def test_disabled_worker_short_of_twenty_years(self):
        question = 'nữ 55 tuổi suy giảm 61% đóng 19 năm nghỉ hưu sớm được không'
        said = ' '.join(facts(question))
        self.assertIn('chưa được nghỉ hưu sớm vì đã đóng 19 năm, còn thiếu 1 năm để đủ 20 năm', said)

    def test_triplets_and_region_next_to_the_salary(self):
        self.assertIn('nghỉ thai sản 8 tháng', ' '.join(facts('sinh ba thì mẹ được nghỉ mấy tháng')))
        # 60% × 60 triệu = 36 triệu, vượt 5 lần lương tối thiểu vùng.
        self.assertNotIn('số tiền trước khi áp trần', ' '.join(facts('lương 60 triệu vùng 1 đóng thất nghiệp 4 năm được bao nhiêu một tháng')))


    def test_years_paid_are_not_years_on_a_pension(self):
        said = ' '.join(facts('em tôi đóng bảo hiểm 5 năm thì mất, tuất một lần được bao nhiêu, bình quân 5 triệu'))
        self.assertNotIn('đã hưởng 5 năm', said)
        self.assertIn('trước 2014', said)

    def test_withdrawal_of_years_paid_only_before_2014(self):
        # 5 năm × 1,5 tháng × 5 triệu; 9 năm × 02 tháng × 5 triệu.
        for question, value in (('rút một lần, đóng 5 năm trước năm 2014, bình quân 5 triệu được bao nhiêu', '37.500.000 đồng'),
                                ('đóng 5 năm trước 2014 bình quân 5 triệu rút bảo hiểm một lần được bao nhiêu', '37.500.000 đồng'),
                                # 10 × 1,5 + 8 × 2 = 31 tháng × 27,3 triệu; 5 × 1,5 + 1 × 2 = 9,5 tháng × 28,4 triệu.
                                ('rút bảo hiểm một lần, đóng tròn 10n trước 2014 và 8 nam từ 2014, bình quân 27.300.000 đồng thì nhận bao nhiêu',
                                 '846.300.000 đồng'),
                                ('rút bảo hiểm một lần, đóng tròn 5n trước 2014 và 1 lăm từ 2014, bình quân 28.400.000 đồng thì nhận bao nhiêu',
                                 '269.800.000 đồng'),
                                ('đóng 9 năm sau 2014 bình quân 5 triệu rút bảo hiểm một lần được bao nhiêu', '90.000.000 đồng')):
            with self.subTest(question):
                self.assertIn(value, ' '.join(facts(question)))

    def test_a_period_without_its_length_is_not_taken_as_zero(self):
        said = ' '.join(facts('rút bảo hiểm một lần, đóng 5 năm trước 2014 và một thời gian từ 2014, bình quân 5 triệu được bao nhiêu'))
        self.assertNotIn('37.500.000', said)

    def test_starting_again_after_a_withdrawal_is_not_a_withdrawal(self):
        self.assertEqual(facts('đã rút một lần rồi giờ đi làm lại thì tính từ đầu không'), [])

    def test_voluntary_income_is_capped(self):
        # Trần 20 lần mức tham chiếu: 50.600.000 × 22%.
        said = ' '.join(facts('thu nhập 80 triệu đóng bảo hiểm xã hội tự nguyện mỗi tháng bao nhiêu'))
        self.assertIn('11.132.000 đồng', said)

    def test_other_words_are_left_alone(self):
        for text in ('Lãnh đạo công ty nợ bảo hiểm', 'người bảo lãnh', 'lĩnh vực bảo hiểm', 'đóng bao nhiêu',
                     'nộp hồ sơ bảo hiểm ở đâu', '25 năm bảo hiểm thất nghiệp', 'trợ cấp một lần khi sinh con',
                     'làm được 5 năm có đóng thất nghiệp 2 năm', 'vợ sinh ba em bé', 'nghỉ hưu được chưa', 'lương hưu được bao nhiêu',
                     'lương 9 triệu 5 ngày nghỉ'):
            self.assertEqual(plain_wording(text), text)


if __name__ == '__main__':
    unittest.main()
