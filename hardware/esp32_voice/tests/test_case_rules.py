"""Tính theo số liệu có tên. Điều luật và mức đã đối chiếu kho ngày 23/12/2026."""
import re
import unittest
from datetime import date

from case_rules import case_answer, cited, fits, follow_on
from understanding import Understood

TODAY = date(2026, 12, 23)


SUMS = {'tu_tuat': 'tu_tuat', 'huu_tri': 'luong_huu', 'om_dau': 'nghi_om', 'tai_nan_lao_dong': 'tai_nan', 'mot_lan': 'rut_mot_lan'}


def said(topic, *asks, happened='', person='bạn', other=None, sum=None, question='Câu hỏi?', **facts):
    sum = SUMS.get(topic, topic) if sum is None else sum
    found = case_answer(Understood('hoi', topic, question, [question], asks or ('tien',), happened, person, facts, other, sum), TODAY)
    return found.text if found else None


class CaseTests(unittest.TestCase):
    def test_a_newcomer_asking_when_gets_the_years_not_zero_months(self):
        # Bạn cùng nhóm hỏi 25/12: sinh 2004, năm nay bắt đầu đóng, bao giờ có lương hưu; Emily đáp "mới đóng 0 tháng, còn thiếu 15 năm".
        self.check(said('huu_tri', 'khi_nao', sinh='2004', dong_tu='2026'), '2066', '2064', '62 tuổi', '60 tuổi', 'nam hay nữ', without=('0 tháng',))
        for ask, facts in (('khi_nao', {}), ('dieu_kien', {}), ('dieu_kien', {'gioi': 'nam'}), ('khi_nao', {'gioi': 'nữ'})):
            self.assertNotIn(' 0 tháng', said('huu_tri', ask, sinh='2004', dong_thang=0, **facts))

    def check(self, text, *wanted, without=()):
        for item in wanted:
            self.assertIn(item, text)
        for item in without:
            self.assertNotIn(item, text)
        self.assertLessEqual(len(re.findall(r'[.?!](?=\s|$)', text)), 4, text)


class PensionTests(CaseTests):
    def test_amount_when_old_enough(self):
        self.check(said('huu_tri', gioi='nữ', tuoi=58, dong_thang=300, luong=8_000_000),
                   '5.200.000 đồng', '65%', 'khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15', without=('Chưa',))

    def test_too_young_is_said_before_the_amount(self):
        text = said('huu_tri', gioi='nữ', tuoi=45, dong_thang=300, luong=8_000_000)
        self.assertTrue(text.startswith('Chưa'), text)
        self.check(text, '2041', 'tuổi 60', 'Điều 169 Bộ luật Lao động', '5.200.000 đồng')

    def test_age_not_told_is_asked(self):
        text = said('huu_tri', gioi='nam', dong_thang=300, luong=10_000_000)
        self.check(text, '5.500.000 đồng', '55%', 'khi đủ')
        self.assertTrue(text.endswith('?'), text)

    def test_years_short_of_fifteen(self):
        text = said('huu_tri', gioi='nam', tuoi=63, dong_thang=144, luong=9_000_000)
        self.assertTrue(text.startswith('Chưa'), text)
        self.check(text, '12 năm', '15 năm', 'thiếu 3 năm', without=('%',))

    def test_men_between_fifteen_and_twenty_years(self):
        self.check(said('huu_tri', 'ty_le', gioi='nam', tuoi=63, dong_thang=204), '42%')
        self.check(said('huu_tri', 'ty_le', gioi='nam', tuoi=63, dong_thang=420), '75%')

    def test_odd_months_round_for_the_rate(self):
        # Khoản 6 Điều 5: lẻ 1 đến 6 tháng tính nửa năm, 7 đến 11 tháng tính một năm.
        self.check(said('huu_tri', 'ty_le', gioi='nữ', tuoi=58, dong_thang=20 * 12 + 4), '56%')
        self.check(said('huu_tri', 'ty_le', gioi='nữ', tuoi=58, dong_thang=20 * 12 + 8), '57%')

    def test_until_which_year(self):
        text = said('huu_tri', 'khi_nao', gioi='nam', sinh='1980', dong_tu='2000')
        self.check(text, '2042', 'tuổi 62', '2015', '15 năm')

    def test_late_starter_waits_for_the_years(self):
        self.check(said('huu_tri', 'khi_nao', gioi='nữ', sinh='1970', dong_tu='2020'), '2035', '15 năm')

    def test_sex_unknown_gives_both(self):
        text = said('huu_tri', 'khi_nao', sinh='1985', dong_tu='2010')
        self.check(text, '2047', '2045')
        self.assertTrue(text.endswith('?'))

    def test_impossible_numbers_are_questioned(self):
        text = said('huu_tri', 'khi_nao', gioi='nam', sinh='2005', dong_tu='2012')
        self.check(text, '2005', '2012', '15 tuổi', without=('2067',))
        self.assertTrue(text.endswith('?'))
        self.assertIn('15 tuổi', said('huu_tri', gioi='nữ', tuoi=30, dong_thang=240, luong=9_000_000))

    def test_paying_until_retirement(self):
        # 21 năm tới 2026, đủ 60 tuổi năm 2041: thêm 15 năm là 36 năm, chạm trần 75%.
        self.check(said('huu_tri', gioi='nữ', sinh='1981', dong_thang=252, luong=8_000_000, dong_toi_huu=True), '75%', '6.000.000 đồng', '2041')

    def test_start_year_gives_now_and_later(self):
        text = said('huu_tri', gioi='nam', sinh='1990', dong_tu='2005', luong=10_000_000)
        self.check(text, '21 năm', '4.700.000 đồng', '7.500.000 đồng', '2052')

    def test_two_private_periods_are_averaged(self):
        text = said('huu_tri', dong_thang=360, ky_dong=[{'thang': 180, 'luong': 10_000_000}, {'thang': 180, 'luong': 5_000_000}])
        self.check(text, '7.500.000 đồng', '4.875.000 đồng', '5.625.000 đồng', 'khoản 2 Điều 72')

    def test_public_then_private_uses_the_mixed_rule(self):
        text = said('huu_tri', sum='binh_quan', ky_dong=[{'thang': 120, 'khu_vuc': 'nha_nuoc'}, {'thang': 180, 'khu_vuc': 'tu_nhan'}])
        self.check(text, 'khoản 3 Điều 72', without=('khoản 1 Điều 72',))

    def test_hard_job_retires_five_years_earlier(self):
        self.check(said('huu_tri', 'khi_nao', gioi='nam', sinh='1975', nghe='nang_nhoc', nghe_thang=240, dong_thang=300), '2032', 'tuổi 57')
        self.check(said('huu_tri', 'khi_nao', gioi='nam', sinh='1975', nghe='nang_nhoc', nghe_thang=96, dong_thang=300), '2037', '15 năm')

    def test_eligibility_question_opens_with_yes_or_no(self):
        self.assertTrue(said('huu_tri', 'dieu_kien', gioi='nữ', tuoi=58, dong_thang=240).startswith('Có'))
        self.assertTrue(said('huu_tri', 'dieu_kien', gioi='nam', tuoi=55, dong_thang=240).startswith('Chưa'))

    def test_rate_question_opens_with_the_rate(self):
        text = said('huu_tri', 'ty_le', gioi='nam', sinh='1990', dong_thang=252, luong=10_000_000)
        self.assertTrue(text.startswith('Đóng 21 năm'), text)
        self.check(text, '47%', '4.700.000 đồng', '2052', without=('Chưa',))

    def test_birth_month_decides(self):
        text = said('huu_tri', 'dieu_kien', gioi='nam', tuoi=61, dong_thang=300)
        self.check(text, 'tùy tháng sinh', '2027')
        self.assertTrue(text.endswith('sinh tháng mấy?'), text)

    def test_two_people(self):
        bo = Understood('hoi', 'huu_tri', '', [], ('dieu_kien',), '', 'bố bạn', {'gioi': 'nam', 'tuoi': 59, 'dong_thang': 384})
        text = said('huu_tri', 'dieu_kien', person='mẹ bạn', other=bo, gioi='nữ', tuoi=58, dong_thang=240)
        self.check(text, 'Mẹ bạn', 'bố bạn')
        self.assertEqual(text.count('Điều 169'), 1)


class UnemploymentTests(CaseTests):
    def test_amount_and_length(self):
        self.check(said('that_nghiep', dong_thang=30, luong=11_000_000), '6.600.000 đồng', '3 tháng', 'Điều 39', 'Luật Việc làm số 74/2025/QH15')
        self.check(said('that_nghiep', dong_thang=60, luong=11_000_000), '5 tháng')

    def test_under_twelve_months(self):
        text = said('that_nghiep', dong_thang=9, luong=9_000_000)
        self.assertTrue(text.startswith('Chưa'), text)
        self.check(text, '9 tháng', '12 tháng', without=('5.400.000',))

    def test_too_late_to_file(self):
        for facts in ({'nghi_viec': '2026-05'}, {'nghi_viec_thang': 7}):
            text = said('that_nghiep', dong_thang=30, luong=10_000_000, **facts)
            self.assertTrue(text.startswith('Không'), text)
            self.check(text, '3 tháng', without=('6.000.000',))

    def test_cap(self):
        # 5 lần lương tối thiểu vùng I là 26.550.000, vùng IV là 18.500.000.
        self.check(said('that_nghiep', dong_thang=30, luong=60_000_000), '26.550.000 đồng', 'vùng', without=('36.000.000',))

    def test_nothing_known_asks_for_pay(self):
        text = said('that_nghiep')
        self.check(text, '60%', '12 tháng', '3 tháng')
        self.assertTrue(text.endswith('?'))


class SickTests(CaseTests):
    def test_ordinary_days(self):
        self.check(said('om_dau', ngay_nghi=6, luong=9_000_000), '1.687.500 đồng', '75%', '24', 'khoản 2 và khoản 5 Điều 45', without=('50%',))

    def test_pay_unknown(self):
        text = said('om_dau', ngay_nghi=5)
        self.check(text, '75%')
        self.assertTrue(text.endswith('?'))

    def test_more_days_than_a_year_allows(self):
        self.check(said('om_dau', ngay_nghi=45, luong=9_600_000, dong_thang=60), '30 ngày', '9.000.000 đồng')


class MaternityTests(CaseTests):
    def test_mother_money(self):
        self.check(said('thai_san', gioi='nữ', luong=10_000_000, dong_truoc_sinh=9, sinh_con='2027-03'),
                   '65.060.000 đồng', '60.000.000 đồng', '5.060.000 đồng', 'Điều 59')

    def test_mother_short_of_months(self):
        text = said('thai_san', gioi='nữ', luong=10_000_000, dong_truoc_sinh=4)
        self.assertTrue(text.startswith('Chưa'), text)
        self.check(text, '4 tháng', '6 tháng', without=('60.000.000',))

    def test_prescribed_rest_needs_only_three(self):
        self.check(said('thai_san', 'dieu_kien', gioi='nữ', dong_thang=30, dong_truoc_sinh=4, duong_thai=True), 'Có', '3 tháng', 'khoản 3 Điều 50')

    def test_window_is_counted_from_the_dates(self):
        text = said('thai_san', 'dieu_kien', gioi='nữ', dong_tu='2025-01', dong_den='2026-10', sinh_con='2027-03')
        self.check(text, 'Có', '8 tháng')

    def test_window_counts_every_spell(self):
        text = said('thai_san', 'dieu_kien', gioi='nữ', sinh_con='2027-09', cac_dot=[{'den': '2026-09'}, {'tu': '2026-11', 'den': '2027-03'}])
        self.check(text, 'Có', '6 tháng')

    def test_months_left_after_stopping(self):
        # Đóng 6 tháng rồi nghỉ, 8 tháng sau mới sinh: trong 12 tháng trước khi sinh chỉ còn 4 tháng.
        self.check(said('thai_san', 'dieu_kien', dong_thang=6, nghi_truoc_sinh=8), 'Chưa', '4 tháng', 'khoản 2 Điều 50')
        self.check(said('thai_san', 'dieu_kien', dong_thang=6, nghi_viec_thang=8, sinh_con='2027-11'), 'Chưa', '4 tháng')
        self.check(said('thai_san', 'dieu_kien', dong_truoc_sinh=6, nghi_truoc_sinh=8), 'Chưa', '4 tháng')
        self.check(said('thai_san', 'dieu_kien', dong_thang=30, nghi_truoc_sinh=5), 'Có', '7 tháng')

    def test_husband_asking_about_himself(self):
        self.assertTrue(said('thai_san', 'thoi_gian', person='vợ bạn', gioi='nam', mo=True).startswith('Bạn được'))

    def test_second_child_from_july_2026(self):
        self.check(said('thai_san', 'thoi_gian', gioi='nữ', con_thu=2), '7 tháng', '113/2025/QH15')
        self.check(said('thai_san', 'thoi_gian', gioi='nữ', con_thu=1), '6 tháng')

    def test_father_days(self):
        for facts, days in (({'mo': True}, '7 ngày'), ({'so_con': 2}, '10 ngày'), ({'so_con': 2, 'mo': True}, '14 ngày'),
                            ({'con_thu': 2}, '10 ngày'), ({'so_con': 3}, '13 ngày')):
            with self.subTest(facts=facts):
                self.check(said('thai_san', 'thoi_gian', gioi='nam', **facts), days)
        self.check(said('thai_san', 'thoi_gian', gioi='nam'), '5 ngày', '7 ngày', '10 ngày')

    def test_father_money(self):
        self.check(said('thai_san', gioi='nam', mo=True, luong=12_000_000), '3.500.000 đồng', '7 ngày')

    def test_voluntary(self):
        self.check(said('thai_san', gioi='nữ', loai_dong='tu_nguyen', dong_truoc_sinh=8), '2.000.000 đồng', 'Điều 95')


class AccidentTests(CaseTests):
    def test_fund_and_company_are_apart(self):
        # Quỹ: 12,5 × 2.530.000 + 1,7 × 8.000.000 = 45.225.000. Công ty: 5,5 tháng lương = 44.000.000, lỗi mình 17.600.000.
        self.check(said('tai_nan_lao_dong', suy_giam=20, dong_thang=60, luong=8_000_000),
                   '45.225.000 đồng', '44.000.000 đồng', '17.600.000 đồng', 'Quỹ', 'Công ty', 'Điều 48', 'Điều 38')

    def test_monthly_from_thirty_one(self):
        # 0,34 × 2.530.000 + 0,026 × 10.000.000 = 1.120.200
        self.check(said('tai_nan_lao_dong', suy_giam=33, dong_thang=96, luong=10_000_000), '1.120.200 đồng', 'mỗi tháng', 'Điều 49')

    def test_below_five_percent(self):
        self.assertTrue(said('tai_nan_lao_dong', suy_giam=4, luong=8_000_000).startswith('Không'))

    def test_on_the_road_company_pays_only_when_others_caused_it(self):
        text = said('tai_nan_lao_dong', suy_giam=20, dong_thang=60, luong=8_000_000, tren_duong=True)
        self.check(text, '45.225.000 đồng', '17.600.000 đồng', without=('44.000.000',))

    def test_drinking_is_not_a_listed_reason(self):
        self.check(said('tai_nan_lao_dong', 'dieu_kien', suy_giam=31, dong_thang=48, luong=10_000_000, tren_duong=True, dac_biet='say rượu'),
                   'Có thể', 'Điều 40')


class ContributionTests(CaseTests):
    def test_what_is_taken_from_pay(self):
        self.check(said('muc_dong', luong=10_000_000), '1.050.000 đồng', '10,5%', '800.000 đồng', '150.000 đồng', '100.000 đồng', 'Điều 33')

    def test_shop_owner_pays_a_quarter_of_the_chosen_level(self):
        self.check(said('muc_dong', luong=5_000_000, question='Mình là chủ hộ kinh doanh có đăng ký, chọn mức 5 triệu thì mỗi tháng đóng bao nhiêu?'),
                   '1.250.000 đồng', '25%', 'điểm a khoản 4 Điều 33', without=('525.000', '10,5%'))
        self.assertIsNone(said('muc_dong', luong=1_000_000, question='Mình đăng ký hộ kinh doanh, chọn mức 1 triệu thì đóng bao nhiêu?'))
        self.check(said('muc_dong', luong=10_000_000, question='Mình làm thuê, nhân viên của chủ hộ kinh doanh, lương 10 triệu bị trừ bao nhiêu?'), '1.050.000 đồng')

    def test_company_part(self):
        self.check(said('muc_dong', luong=10_000_000, ben_dong='cong_ty'), '2.150.000 đồng', '21,5%', '1.750.000 đồng', '300.000 đồng', 'Điều 34')
        self.assertIsNone(said('muc_dong', luong=60_000_000))
        self.assertIsNone(said('muc_dong'))


class EarlyRetirementTests(CaseTests):
    def test_hard_work_needs_the_list_and_fifteen_years(self):
        text = said('huu_tri', 'dieu_kien', gioi='nam', tuoi=57, dong_thang=240, nghe='nang_nhoc')
        self.check(text, 'Có, nếu nghề này nằm trong danh mục', 'được nghỉ hưu từ bây giờ', '15 năm', '45%', 'khoản 1 Điều 64')
        self.assertNotIn('đã làm đủ', said('huu_tri', 'dieu_kien', gioi='nam', tuoi=57, dong_thang=240, nghe='nang_nhoc', nghe_thang=240))


class FitsTests(unittest.TestCase):
    PENSION = 'Bạn được 75% lương bình quân, khi đủ tuổi nghỉ hưu. Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, nữ đóng đủ 30 năm được tối đa 75%.'
    LAW = 'Điều 68. Khoản 1. Nữ có thời gian đóng cao hơn 30 năm thì mỗi năm được 0,5 tháng lương. Mức 55% áp dụng khi đóng 20 năm.'

    def ok(self, answer, text=PENSION, question='Tôi là nữ, đóng 32 năm, lương hưu thế nào?'):
        return fits(answer, text, question, text + ' ' + self.LAW)

    def test_same_result_in_other_words(self):
        self.assertTrue(self.ok('Bạn nhận 75% lương bình quân. Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, đóng đủ 30 năm là mức tối đa.'))
        self.assertFalse(self.ok('Bạn nhận 75% lương. Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, 20 năm đầu được 55%.'))
        self.assertFalse(self.ok('Bạn nhận 75% lương bình quân.'))

    def test_every_amount_must_be_said(self):
        two = ('Quỹ trả 45.225.000 đồng. Công ty trả 44.000.000 đồng, hoặc 17.600.000 đồng nếu lỗi do bạn. Theo Điều 48 Luật số 84/2015/QH13, tính theo lương.')
        self.assertTrue(self.ok('Quỹ trả 45.225.000 đồng, công ty trả 44 triệu đồng hoặc 17.600.000 đồng. Theo Điều 48.', two, 'Tôi bị tai nạn?'))
        self.assertFalse(self.ok('Quỹ trả 45.225.000 đồng, công ty trả 44.000.000 đồng. Theo Điều 48.', two, 'Tôi bị tai nạn?'))

    def test_another_matter_answered_from_the_law(self):
        self.assertTrue(self.ok('Bạn được thêm 1 tháng lương cho 2 năm đóng dư. Theo Điều 68 Luật A số 1/2024/QH15, mỗi năm dư được 0,5 tháng.'))

    def test_another_number_for_the_same_result(self):
        self.assertFalse(self.ok('Bạn được 55% lương bình quân. Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, đó là mức của bạn.'))

    def test_refusing_verdict_keeps_its_figures(self):
        # j1_21 23/12: "Chưa, ... cần đủ 6 tháng" mà không nói người hỏi mới có 4 tháng.
        short = 'Chưa, trong 12 tháng trước khi sinh bạn chỉ có 4 tháng đóng. Theo Điều 68 Luật A số 1/2024/QH15, cần đủ 6 tháng.'
        asked = 'Tôi đóng 6 tháng rồi nghỉ, 8 tháng sau sinh thì có được không?'
        self.assertFalse(self.ok('Chưa, bạn chưa đủ điều kiện. Theo Điều 68 Luật A số 1/2024/QH15, cần đủ 6 tháng trong 12 tháng.', short, asked))
        self.assertTrue(self.ok('Chưa, bạn mới có 4 tháng đóng. Theo Điều 68 Luật A số 1/2024/QH15, cần đủ 6 tháng trong 12 tháng.', short, asked))

    def test_money_and_split_results_are_not_left_out(self):
        money = 'Bạn được 4.920.000 đồng mỗi tháng, trong 12 tháng. Theo Điều 68 Luật A số 1/2024/QH15, mỗi tháng bằng 60% lương.'
        self.assertFalse(self.ok('Bạn được trả tiền phép chưa nghỉ. Theo Điều 68 Luật A số 1/2024/QH15, công ty trả khoản này.', money, 'Tôi được lãnh những gì?'))
        days = 'Chồng bạn được nghỉ 5 ngày nếu sinh thường, sinh mổ thì 7 ngày. Theo Điều 68 Luật A số 1/2024/QH15, sinh đôi được 10 ngày.'
        self.assertFalse(self.ok('Chồng bạn được nghỉ 5 ngày. Theo Điều 68 Luật A số 1/2024/QH15, đó là khi sinh thường.', days, 'Chồng tôi được nghỉ mấy ngày?'))

    def test_half_of_the_result_is_not_the_result(self):
        text = ('Mẹ bạn được rồi, còn bố bạn phải chờ đến khoảng năm 2027. Theo khoản 1 Điều 68 Luật A số 1/2024/QH15, mẹ bạn được 59%, tức 3.540.000 đồng '
                'còn bố bạn được 44%, tức 3.960.000 đồng.')
        self.assertFalse(self.ok('Mẹ bạn được 3.540.000 đồng mỗi tháng. Theo khoản 1 Điều 68 Luật A số 1/2024/QH15, mẹ bạn đạt 59%.', text, 'Mẹ tôi được bao nhiêu?'))

    def test_the_year_of_waiting_is_not_dropped(self):
        text = ('Bố bạn chưa đủ tuổi, phải chờ đến khoảng năm 2027, còn mẹ bạn được rồi. Theo khoản 2 Điều 169 Luật B số 2/2019/QH14, '
                'nam cần đủ 61 tuổi 9 tháng, nữ cần đủ 57 tuổi.')
        less = 'Mẹ bạn được rồi, còn bố bạn cần chờ. Theo khoản 2 Điều 169 Luật B số 2/2019/QH14, nam cần đủ 61 tuổi 9 tháng. Bố bạn sinh năm bao nhiêu?'
        self.assertFalse(fits(less, text, 'Bố tôi 61 tuổi, mẹ tôi 57 tuổi. Ai được rồi?', text))

    def test_a_number_keeps_its_own_article(self):
        text = ('Chưa, bạn chưa đủ tuổi, phải đến khoảng năm 2039. Theo khoản 2 Điều 169 Luật B số 2/2019/QH14, khi đó nữ nghỉ hưu ở tuổi 60. '
                'Lúc đó bạn được 61% lương bình quân, theo khoản 1 Điều 66 Luật A số 1/2024/QH15.')
        wrong = 'Chưa, bạn chưa đủ tuổi, phải đến khoảng năm 2039. Theo khoản 2 Điều 169 Luật B số 2/2019/QH14, lúc đó bạn được 61% lương bình quân.'
        self.assertFalse(fits(wrong, text, 'Tôi được bao nhiêu?', text))
        self.assertTrue(fits(text, text, 'Tôi được bao nhiêu?', text))

    def test_a_refusal_the_result_never_made(self):
        text = 'Gia đình được nhận một lần 3 tháng lương bình quân. Theo khoản 1 Điều 68 Luật A số 1/2024/QH15, mỗi năm đóng được 2 tháng.'
        wrong = 'Gia đình được nhận một lần 3 tháng lương bình quân và không được hưởng trợ cấp tuất. Theo khoản 1 Điều 68 Luật A số 1/2024/QH15, mỗi năm đóng được 2 tháng.'
        self.assertFalse(self.ok(wrong, text, 'Được gì?'))
        self.assertTrue(self.ok(text, text, 'Được gì?'))

    def test_basis_of_the_result_is_given_to_the_retelling(self):
        text = ('Bố bạn chưa đủ tuổi, còn mẹ bạn được rồi. Theo khoản 2 Điều 169 Luật A số 1/2019/QH14, nam cần đủ 61 tuổi. '
                'Theo khoản 1 Điều 66 Luật B số 2/2024/QH15, mẹ bạn được 59%, tức 3.540.000 đồng.')
        self.assertEqual(cited('Mẹ bạn được 3.540.000 đồng. Theo quy định, mẹ bạn được 59%.', text),
                         'Mẹ bạn được 3.540.000 đồng. Theo khoản 1 Điều 66 Luật B số 2/2024/QH15, mẹ bạn được 59%.')
        self.assertEqual(cited('Mẹ bạn đủ điều kiện trước. Theo quy định, nam cần đủ 61 tuổi.', text),
                         'Mẹ bạn đủ điều kiện trước. Theo khoản 2 Điều 169 Luật A số 1/2019/QH14, nam cần đủ 61 tuổi.')
        self.assertEqual(cited('Mẹ bạn được 3.540.000 đồng, bố chưa.', text), 'Mẹ bạn được 3.540.000 đồng, bố chưa, theo khoản 1 Điều 66 Luật B số 2/2024/QH15.')
        done = 'Mẹ bạn được 59%, theo Điều 66 Luật B số 2/2024/QH15.'
        self.assertEqual(cited(done, text), done)

    def test_law_named_without_an_article_is_a_basis(self):
        # Nhiều đoạn của Luật 84/2015 trong kho không còn số Điều.
        self.assertTrue(self.ok('Bạn được thêm 1 tháng lương cho 2 năm đóng dư. Theo Luật A số 1/2024/QH15, mỗi năm dư được 0,5 tháng.'))

    def test_article_that_is_not_in_the_law_text(self):
        self.assertFalse(self.ok('Bạn nhận 75% lương bình quân. Theo khoản 3 Điều 64 Luật A số 1/2024/QH15, đó là mức tối đa.'))

    def test_past_events_and_wrong_figures_are_said_as_they_are(self):
        def fixed(sum, happened='', **facts):
            return case_answer(Understood('hoi', 'thai_san', 'Câu hỏi?', ['Câu hỏi?'], ('dieu_kien',), happened, 'bạn', facts, None, sum), TODAY).fixed
        self.assertTrue(fixed('', '2017', gioi='nữ'))
        self.assertTrue(fixed('luong_huu', gioi='nam', sinh='2005', dong_tu='2012'))
        self.assertFalse(fixed('thai_san', gioi='nữ', dong_truoc_sinh=8))

    def test_opposite_verdict(self):
        short = 'Chưa, bạn mới đóng 9 tháng, còn thiếu 3 tháng. Theo Điều 38 Luật A số 1/2024/QH15, cần đủ 12 tháng.'
        self.assertFalse(self.ok('Bạn được 60% lương theo Điều 38 Luật A số 1/2024/QH15.', short, 'Tôi đóng 9 tháng thì sao?'))
        self.assertFalse(self.ok('Có, bạn được hưởng theo Điều 38 Luật A số 1/2024/QH15.', short, 'Tôi đóng 9 tháng có được không?'))
        may = 'Có, nếu bạn đã đóng đủ 6 tháng. Theo Điều 50 Luật A số 1/2024/QH15, phải đủ 6 tháng trước khi sinh.'
        self.assertFalse(self.ok('Có, bạn được hưởng theo Điều 50 Luật A số 1/2024/QH15.', may, 'Tôi nghỉ rồi mới sinh thì sao?'))
        self.assertTrue(self.ok('Không, bạn chưa đủ theo Điều 50 Luật A số 1/2024/QH15.', may, 'Tôi nghỉ rồi mới sinh thì sao?'))
        self.assertTrue(self.ok('Không, bạn còn thiếu 3 tháng theo Điều 38 Luật A số 1/2024/QH15.', short, 'Tôi đóng 9 tháng có được không?'))

    def test_wrong_month_of_the_year(self):
        when = 'Bạn được nghỉ hưu vào tháng 7 năm 2027. Theo khoản 2 Điều 169 Luật A số 1/2019/QH14, nam cần 61 tuổi 9 tháng.'
        self.assertFalse(self.ok('Bạn nghỉ hưu vào tháng 4 năm 2027. Theo khoản 2 Điều 169 Luật A số 1/2019/QH14, nam cần 61 tuổi 9 tháng.', when, 'Tôi sinh tháng 10 năm 1965?'))
        self.assertTrue(self.ok('Đến tháng 7 năm 2027 bạn nghỉ hưu được. Theo khoản 2 Điều 169 Luật A số 1/2019/QH14, nam cần 61 tuổi 9 tháng.', when, 'Tôi sinh tháng 10 năm 1965?'))

    def test_without_own_facts_it_is_only_a_general_rule(self):
        def own(**facts):
            return case_answer(Understood('hoi', 'that_nghiep', 'Câu hỏi?', ['Câu hỏi?'], ('dieu_kien',), '', 'bạn', facts, None, 'that_nghiep'), TODAY).own
        self.assertFalse(own())
        self.assertFalse(own(gioi='nữ'))
        self.assertTrue(own(dong_thang=30))


class LumpSumTests(CaseTests):
    def test_amount(self):
        self.check(said('mot_lan', dong_thang=72, dong_tu='2018', luong=7_000_000, nghi_viec_thang=24), '84.000.000 đồng', 'Điều 70')

    def test_years_before_2014(self):
        self.check(said('mot_lan', dong_thang=120, dong_tu='2010', luong=6_000_000, nghi_viec_thang=24), '108.000.000 đồng')

    def test_twenty_years(self):
        self.assertTrue(said('mot_lan', dong_thang=252, luong=7_000_000).startswith('Không'))

    def test_less_than_a_year_since_leaving(self):
        text = said('mot_lan', dong_thang=60, luong=7_000_000, nghi_viec_thang=4)
        self.assertTrue(text.startswith('Chưa'), text)
        self.check(text, '12 tháng', '70.000.000 đồng')

    def test_started_after_the_new_law(self):
        self.check(said('mot_lan', dong_tu='2025-08', dong_den='2026-06', luong=7_000_000), '01/7/2025', without=('đồng.',))


class OldEventTests(CaseTests):
    def test_before_the_current_law(self):
        text = said('thai_san', 'dieu_kien', happened='2017-09', gioi='nữ', sinh_con='2017-09', cac_dot=[{'den': '2016-05'}, {'tu': '2016-07', 'den': '2017-02'}])
        self.check(text, 'Mình chưa kết luận được', '2017', '6 tháng', 'cơ quan bảo hiểm xã hội', without=('41/2024',))
        self.check(said('that_nghiep', happened='2023'), 'chưa kết luận được', '2023')
        self.check(said('om_dau', happened='2024', ngay_nghi=5, luong=9_000_000), 'chưa kết luận được', without=('1.406.250',))

    def test_pension_and_lump_sum_are_claimed_today(self):
        self.assertNotIn('chưa kết luận', said('mot_lan', happened='2023', dong_thang=72, dong_tu='2015', luong=7_000_000, nghi_viec_thang=36))

    def test_accident_law_is_older(self):
        self.assertIn('Điều 48', said('tai_nan_lao_dong', happened='2026-08', suy_giam=20, dong_thang=60, luong=8_000_000))


class FollowOnTests(unittest.TestCase):
    TEXT = 'Bạn được 65%. Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, 20 năm đầu được 45%. Bạn sinh năm nào?'

    def test_same_article_is_said_as_also(self):
        said = follow_on(self.TEXT, [self.TEXT.replace('65%', '55%')])
        self.assertIn('Cũng theo khoản 1 Điều 66', said)
        self.assertNotIn('sinh năm nào', said)
        self.assertEqual(follow_on(self.TEXT, ['Mình đang nghe.']), self.TEXT)


class TalkedThroughTests(CaseTests):
    """Bảy cuộc trò chuyện dài hỏi thật tối 23/12."""
    def test_months_and_money_asked_together(self):
        text = said('thai_san', 'thoi_gian', 'tien', gioi='nữ', dong_thang=36, luong=7_500_000, sinh_con='2027-04')
        self.check(text, 'nghỉ 6 tháng', '50.060.000 đồng', '5.060.000 đồng')

    def test_husband_asking_days_and_money_hears_both(self):
        text = said('thai_san', 'thoi_gian', 'tien', gioi='nam', luong=9_000_000, so_con=2)
        self.check(text, '10 ngày', '3.750.000 đồng', 'Điều 59')

    def test_salary_already_told_gives_the_money(self):
        text = said('thai_san', 'dieu_kien', 'tien', gioi='nữ', dong_thang=36, luong=7_500_000, sinh_con='2027-04')
        self.check(text, 'Có, ', '50.060.000 đồng', without=('dự sinh tháng nào',))
        text = said('thai_san', 'dieu_kien', gioi='nữ', sinh_con='2027-04')
        self.check(text, 'đóng từ tháng nào?', without=('dự sinh tháng nào',))

    def test_only_the_months_are_told_when_only_the_months_are_asked(self):
        text = said('that_nghiep', 'thoi_gian', dong_thang=108, luong=8_200_000)
        self.check(text, '9 tháng', 'khoản 2 Điều 39', without=('đồng', 'nộp hồ sơ'))

    def test_two_pensions_are_added_up(self):
        text = said('huu_tri', 'tien', person='bố bạn', gioi='nam', tuoi=61, dong_thang=228, luong=9_000_000,
                    other=Understood('hoi', 'huu_tri', '', [], person='mẹ bạn', facts=dict(gioi='nữ', tuoi=57, dong_thang=264, luong=6_000_000)))
        self.check(text, '3.960.000 đồng', '3.540.000 đồng', 'cộng lại là 7.500.000 đồng')

    def test_odd_months_before_2014_stay_there_when_nothing_was_paid_later(self):
        # Điểm a khoản 3 Điều 70: tháng lẻ trước 2014 chỉ chuyển sang giai đoạn sau khi có đóng cả trước và sau 2014.
        text = said('mot_lan', 'tien', dong_tu='2011-11', dong_den='2013-12', luong=7_000_000, nghi_viec_thang=20)
        self.check(text, '26.250.000 đồng')


class DeathTests(CaseTests):
    def test_a_general_question_about_who_is_entitled_goes_to_the_law(self):
        # Hỏi chung "ai được hưởng" mà bị hỏi ngược "người mất đóng bao lâu" thì không trả lời điều được hỏi (24/12).
        self.assertIsNone(said('tu_tuat', 'dieu_kien', question='Những ai được nhận trợ cấp tuất mỗi tháng?'))
        # Kể chuyện nhà mình mà chưa nói gì về người mất thì vẫn phải hỏi lại.
        self.assertIsNotNone(said('tu_tuat', 'dieu_kien', question='Ba tôi mất rồi thì ai được nhận tiền tuất?'))
        self.assertIsNotNone(said('tu_tuat', 'dieu_kien', question='Ai được nhận tiền tuất?', person='mẹ bạn', da_huu=True))

    """Điều 85 đến 89, 109, 110: mai táng, tuất hằng tháng, tuất một lần."""
    def test_family_of_a_pensioner(self):
        text = said('tu_tuat', 'tien', happened='2026-11', person='mẹ bạn', gioi='nữ', da_huu=True, luong=4_000_000)
        self.check(text, '25.300.000 đồng', '1.265.000 đồng', 'Điều 85', 'Điều 87', without=('4.000.000',))

    def test_only_the_funeral_money_is_asked(self):
        text = said('tu_tuat', 'mai_tang', happened='2026-11', person='mẹ bạn', da_huu=True)
        self.check(text, '25.300.000 đồng', 'khoản 2 Điều 85', '90 ngày', without=('1.265.000',))
        # Mức tham chiếu tại tháng mất.
        self.check(said('tu_tuat', 'mai_tang', happened='2026-03', person='mẹ bạn', da_huu=True), '23.400.000 đồng')
        self.check(said('tu_tuat', 'mai_tang', person='anh bạn', dong_thang=8), 'Chưa', '12 tháng')
        self.check(said('tu_tuat', 'mai_tang', person='anh bạn', dong_thang=40, loai_dong='tu_nguyen'), 'Chưa', '60 tháng', 'Điều 109')

    def test_relatives_who_get_monthly_money(self):
        father = dict(nguoi='bố bạn', quan_he='vo_chong', gioi='nam', tuoi=70)
        self.check(said('tu_tuat', 'dieu_kien', person='mẹ bạn', da_huu=True, than_nhan=[father]), 'Có, nếu bố bạn không có lương hưu', 'bố bạn được 1.265.000 đồng mỗi tháng', 'Điều 86', '1.771.000')
        self.check(said('tu_tuat', 'tuat_thang', person='mẹ bạn', da_huu=True, than_nhan=[{**father, 'thu_nhap': 5_000_000}]), 'Không', 'khoản 3 Điều 86')
        self.check(said('tu_tuat', 'tuat_thang', person='chồng bạn', dong_thang=240, than_nhan=[
            dict(nguoi='bạn', quan_he='vo_chong', gioi='nữ', tuoi=40), dict(nguoi='con bạn', quan_he='con', tuoi=10)]),
            'Con bạn được 1.265.000 đồng', 'Bạn chưa đủ tuổi')

    def test_parents_are_husband_and_wife_to_each_other(self):
        text = said('tu_tuat', 'tuat_thang', person='mẹ bạn', da_huu=True, than_nhan=[dict(nguoi='bố bạn', quan_he='cha_me', gioi='nam', tuoi=70)])
        self.check(text, 'vợ, chồng đủ tuổi nghỉ hưu', without=('nuôi dưỡng được',))

    def test_children_of_someone_with_too_few_years(self):
        text = said('tu_tuat', 'tuat_thang', person='chồng bạn', dong_thang=108, luong=8_000_000, than_nhan=[dict(nguoi='con bạn', quan_he='con', tuoi=5)])
        self.check(text, 'Không', '9 năm', 'Điều 86', '144.000.000 đồng')

    def test_the_named_benefit_is_the_one_answered(self):
        con = dict(nguoi='con bạn', quan_he='con', tuoi=5)
        self.check(said('tu_tuat', 'dieu_kien', 'tuat_thang', person='chồng bạn', dong_thang=108, than_nhan=[con]), 'Không', 'điểm a khoản 1 Điều 86')
        self.check(said('tu_tuat', 'tuat_thang', 'tien', person='mẹ bạn', da_huu=True), '1.265.000 đồng mỗi tháng', without=('25.300.000',))

    def test_one_payment_when_fifteen_years_are_not_reached(self):
        text = said('tu_tuat', 'tien', person='chồng bạn', dong_tu='2016-01', dong_den='2025-12', dong_thang=120, luong=8_000_000)
        self.check(text, '25.300.000 đồng', '160.000.000 đồng', '15 năm', 'Điều 89')

    def test_one_payment_after_a_pension(self):
        text = said('tu_tuat', 'tuat_mot_lan', person='bố bạn', da_huu=True, huong_thang=36, luong=6_000_000)
        self.check(text, '186.000.000 đồng', '31 tháng', 'khoản 2 Điều 89')
        self.check(said('tu_tuat', 'tuat_mot_lan', person='bố bạn', da_huu=True, luong=6_000_000), 'bao lâu?')


class SameDayTests(CaseTests):
    def test_birth_money_follows_the_month_of_birth(self):
        # Khoản 4 Điều 58: mức tham chiếu tại tháng sinh con; trước 01/7/2026 là 2.340.000 đồng.
        self.check(said('thai_san', 'tien', gioi='nữ', luong=10_000_000, sinh_con='2026-02', dong_truoc_sinh=12), '64.680.000 đồng', '4.680.000 đồng')

    def test_wife_without_insurance_leaves_it_to_the_husband(self):
        text = said('thai_san', 'dieu_kien', person='vợ bạn', gioi='nữ', khong_dong=True, so_con=2, sinh_con='2026-11')
        self.check(text, 'bạn được nhận 10.120.000 đồng', 'Điều 58', '10 ngày')

    def test_pension_at_retirement_when_still_paying(self):
        text = said('huu_tri', 'tien', gioi='nữ', sinh='1990', dong_tu='2015-03', luong=8_500_000)
        self.check(text, '6.375.000 đồng', '75%', '2050', 'còn thiếu 3 năm 2 tháng')

    def test_long_payment_reaches_before_2014(self):
        # 15 năm liền tới nay thì phải có hơn một năm trước 2014, mỗi năm chỉ 1,5 tháng.
        text = said('mot_lan', 'tien', dong_thang=180, nghi_viec_thang=12, luong=8_000_000)
        self.check(text, '1,5 tháng', without=('240.000.000',))


class OutsideTests(CaseTests):
    def test_other_questions_are_left_to_the_law_text(self):
        self.assertIsNone(said('huu_tri', sum='', gioi='nam', dong_thang=240))
        # Hỏi về hai người mà chỉ đọc được số liệu của một người.
        self.assertIsNone(said('huu_tri', person='bố bạn và mẹ bạn', gioi='nam', tuoi=62, dong_thang=252))
        self.assertIsNone(said('that_nghiep', 'tien', dong_thang=30, luong=9_000_000, dac_biet='tự ý bỏ việc'))
        self.assertIsNone(said('y_te', 'tien'))



class ToldNumbersTests(CaseTests):
    """Số người hỏi đã nói thì phải có chỗ ghi và được dùng đúng việc (đề 60 cuộc tối 23/12)."""
    def test_early_pension_is_reduced(self):
        # Khoản 3 Điều 66: mỗi năm 2%, lẻ từ 6 tháng 1%, dưới 6 tháng không giảm.
        base = dict(gioi='nữ', dong_thang=360, luong=10_000_000, dac_biet='suy giảm khả năng lao động')
        self.check(said('huu_tri', 'tien', som_thang=19, **base), '7.200.000 đồng', '72%', 'giảm 3%', 'khoản 3 Điều 66')
        self.check(said('huu_tri', 'tien', som_thang=28, **base), '7.100.000 đồng', '71%')
        self.check(said('huu_tri', 'ty_le', som_thang=24, gioi='nữ', tuoi=47), 'giảm 4%', '61%')

    def test_average_of_the_right_last_years(self):
        both = [dict(nam_cuoi=10, luong=9_000_000), dict(nam_cuoi=0, luong=7_000_000)]
        state = said('huu_tri', 'tien', gioi='nữ', dong_thang=228, dong_tu='2008', khu_vuc='nha_nuoc', binh_quan=both)
        self.check(state, '4.770.000 đồng', '10 năm cuối', 'khoản 1 Điều 72')
        company = said('huu_tri', 'tien', gioi='nữ', dong_thang=228, dong_tu='2008', khu_vuc='tu_nhan', binh_quan=both)
        self.check(company, '3.710.000 đồng', 'toàn bộ thời gian', 'khoản 2 Điều 72')
        self.check(said('huu_tri', 'tien', sum='binh_quan', khu_vuc='tu_nhan'), 'toàn bộ thời gian', 'khoản 2 Điều 72')
        self.check(said('huu_tri', 'tien', sum='binh_quan', khu_vuc='nha_nuoc', dong_tu='1998'), '6 năm cuối', 'khoản 1 Điều 72')

    def test_what_was_settled_long_ago_follows_the_old_law(self):
        for topic in ('huu_tri', 'mot_lan'):
            text = said(topic, 'tien', happened='2019-05', theo_luc_do=True, gioi='nam', dong_thang=60, luong=6_000_000)
            self.check(text, 'chưa kết luận được', '2019', without=('đồng',))
        self.check(said('mot_lan', 'tien', happened='2019-05', dong_thang=60, nghi_viec_thang=80, luong=6_000_000), 'đồng')
        self.check(said('tu_tuat', 'mai_tang', happened='2021', person='mẹ bạn', dong_thang=60), 'Gia đình mang', without=('Mẹ bạn mang',))

    def test_impossible_numbers_are_asked_again(self):
        for topic, fact in (('huu_tri', 'đóng âm 4 năm'), ('om_dau', 'nghỉ âm 2 ngày')):
            text = said(topic, 'tien', sai_so=fact, luong=8_000_000, question=f'Tôi {fact}, được bao nhiêu?')
            self.check(text, 'chưa khớp', fact, without=('đồng',))
        self.check(said('tai_nan_lao_dong', 'tien', suy_giam=110), 'quá 100%', without=('đồng',))
        self.check(said('om_dau', 'tien', sai_so='nghỉ quá lâu', ngay_nghi=2, luong=8_000_000), '500.000 đồng')

    def test_treatment_for_infertility_counts_24_months(self):
        text = said('thai_san', 'dieu_kien', gioi='nữ', vo_sinh=True, dong_truoc_sinh=4, dong_24_thang=7)
        self.check(text, 'Có', 'khoản 5 Điều 50', '24 tháng', '7 tháng')

    def test_days_already_taken_by_the_husband(self):
        self.check(said('thai_san', 'thoi_gian', gioi='nam', con_thu=2, sinh_con='2026-11', ngay_da_nghi=4), 'còn 6 ngày', '60 ngày')
        self.check(said('thai_san', 'thoi_gian', gioi='nam', non=True), '7 ngày', 'dưới 32 tuần')

    def test_part_of_a_sick_day_is_rounded(self):
        # Khoản 5 Điều 45: dưới nửa ngày tính nửa ngày, từ nửa ngày tính một ngày.
        self.check(said('om_dau', 'tien', luong=9_600_000, ngay_nghi=3, le_ngay=0.25), '1.050.000 đồng', '3,5 ngày', 'nửa ngày')
        self.check(said('om_dau', 'tien', luong=9_600_000, ngay_nghi=3, le_ngay=0.5), '1.200.000 đồng', '4 ngày')
        self.check(said('om_dau', 'tien', luong=9_600_000, ngay_nghi=2, muc_100=True), '800.000 đồng', '100%', 'khoản 4')

    def test_salaries_told_month_by_month(self):
        six = [6_000_000, 6_000_000, 8_000_000, 8_000_000, 10_000_000, 10_000_000]
        self.check(said('that_nghiep', 'tien', 'thoi_gian', dong_thang=37, luong_cac_thang=six), '4.800.000 đồng', '3 tháng')
        self.check(said('that_nghiep', 'tong', dong_thang=60, luong_cac_thang=six), '24.000.000 đồng', '5 tháng')

    def test_a_new_job_within_ten_days(self):
        text = said('that_nghiep', 'tien', dong_thang=25, luong=14_000_000, viec_moi_sau=7, dac_biet='có việc mới')
        self.check(text, 'Không', '10 ngày làm việc', 'khoản 1 Điều 38', without=('đồng',))

    def test_company_and_fund_use_their_own_salary(self):
        text = said('tai_nan_lao_dong', 'tien', suy_giam=12, luong=8_000_000, luong_boi_thuong=10_000_000, dong_thang=36, loi_mot_phan=True)
        self.check(text, '30.305.000 đồng', '23.000.000 đồng', without=('9.200.000',))
        self.check(said('tai_nan_lao_dong', 'tien', suy_giam=10, luong=9_000_000, loi_minh=True, ben_tra='cong_ty'), '5.400.000 đồng', 'khoản 5 Điều 38', without=('Quỹ',))
        self.check(said('tai_nan_lao_dong', 'tien', suy_giam=80, ben_tra='cong_ty', loi_mot_phan=True), '29,5 tháng', 'khoản 4 Điều 38')
        self.check(said('tai_nan_lao_dong', 'tien', happened='2018', suy_giam=11, luong=7_500_000, ben_tra='cong_ty', loi_mot_phan=True), '14.250.000 đồng')

    def test_accident_in_private_time_is_not_a_work_accident(self):
        self.check(said('tai_nan_lao_dong', 'tien', suy_giam=8, viec_rieng=True), 'Không', 'khoản 1 Điều 45', without=('đồng',))

    def test_years_before_and_after_2014_told_apart(self):
        text = said('mot_lan', 'tien', truoc_2014=24, tu_2014=84, nghi_viec_thang=13, luong=7_000_000)
        self.check(text, '119.000.000 đồng', '1,5 tháng')
        self.check(said('mot_lan', 'tien', dong_thang=240, nghi_viec_thang=14), 'Không', '20 năm')

    def test_hospital_bill(self):
        def bill(**facts):
            return said('y_te', 'tien', sum='vien_phi', **facts)
        self.check(bill(muc_huong=80, trong_pham_vi=5_000_000, vien='dung_noi'), 'tự trả 1.000.000 đồng', '4.000.000 đồng', 'khoản 1 Điều 22')
        self.check(bill(muc_huong=80, tong_hoa_don=9_000_000, ngoai_pham_vi=3_000_000, vien='dung_noi'), 'tự trả 4.200.000 đồng', '4.800.000 đồng')
        self.check(bill(muc_huong=80, tong_hoa_don=9_000_000, ngoai_pham_vi=3_000_000, vien='tu_di', cap_vien='chuyen_sau', dieu_tri='noi_tru'), 'tự trả 7.080.000 đồng', '1.920.000 đồng', '32%', 'khoản 4 Điều 22')
        self.check(bill(muc_huong=95), '5%', 'bao nhiêu?')
        self.assertIsNone(bill(trong_pham_vi=5_000_000))

    def test_voluntary_contribution(self):
        self.check(said('muc_dong', 'tien', loai_dong='tu_nguyen', luong=6_050_000), '1.331.000 đồng', '22%', 'Điều 36')

    def test_funeral_and_survivor_money_asked_together(self):
        text = said('tu_tuat', 'mai_tang', 'tuat_mot_lan', person='bố bạn', dong_thang=24)
        self.check(text, '25.300.000 đồng', '4 tháng lương bình quân')


    def test_maternity_leave_as_paid_time(self):
        self.assertTrue(said('thai_san', 'tinh_dong', gioi='nữ', da_nghi_viec=True).startswith('Không'))
        self.check(said('thai_san', 'tinh_dong', gioi='nữ', da_nghi_viec=True), 'khoản 4 Điều 50')
        self.check(said('thai_san', 'tinh_dong', gioi='nữ', so_con=1), 'Có, nếu', 'khoản 8 Điều 53', 'khoản 4 Điều 50')


class KeptThroughTheTalkTests(CaseTests):
    """Lỗi còn lại sau khi hỏi thật 47 cuộc tối 23/12."""
    def test_old_enough_as_told(self):
        text = said('huu_tri', 'tien', gioi='nữ', du_tuoi=True, dong_thang=228, luong=8_000_000)
        self.check(text, 'đủ điều kiện hưởng lương hưu rồi', '4.240.000 đồng', without=('sinh năm nào',))

    def test_share_at_retirement_for_someone_still_working(self):
        text = said('huu_tri', 'ty_le', gioi='nam', sinh='1972', dong_tu='1999')
        self.check(text, 'Nếu đóng tới lúc nghỉ hưu', '75%', '59%')

    def test_money_for_the_days_left(self):
        self.check(said('thai_san', 'tien', gioi='nam', so_con=2, ngay_da_nghi=3, luong=9_600_000), '7 ngày', '2.800.000 đồng')

    def test_fund_only_and_unknown_years(self):
        fund = said('tai_nan_lao_dong', 'tien', suy_giam=15, luong=8_000_000, dong_thang=36, ben_tra='quy')
        self.check(fund, 'Quỹ bảo hiểm trả', without=('Công ty trả', 'hai khoản'))
        both = said('tai_nan_lao_dong', 'tien', suy_giam=10, luong=9_000_000, loi_mot_phan=True)
        self.check(both, '13.500.000 đồng', '18.975.000 đồng', 'bao nhiêu năm?')
        self.check(said('tai_nan_lao_dong', 'tien', suy_giam=80), '29,5 tháng lương', '3.238.400 đồng')

    def test_already_withdrawn_in_the_past(self):
        self.check(said('mot_lan', 'tien', happened='2020', dong_thang=84, luong=5_000_000, dac_biet='đã rút rồi'), 'chưa kết luận được', '2020')

    def test_keep_or_withdraw(self):
        text = said('mot_lan', 'nen', gioi='nữ', tuoi=44, dong_thang=168, nghi_viec_thang=36)
        self.check(text, 'Nên giữ lại', '1 năm', '15 năm', 'lương hưu', '26 tháng lương')

    def test_age_of_a_relative_is_asked(self):
        family = [dict(nguoi='bạn', quan_he='vo_chong', gioi='nữ'), dict(nguoi='con', quan_he='con', tuoi=9), dict(nguoi='con', quan_he='con', tuoi=20)]
        text = said('tu_tuat', 'dieu_kien', person='chồng bạn', dong_thang=204, than_nhan=family)
        self.check(text, 'con 9 tuổi được 1.265.000 đồng mỗi tháng', 'Con 20 tuổi đã đủ 18 tuổi', 'Bạn bao nhiêu tuổi')

    def test_question_added_by_the_retelling_is_cut(self):
        text = 'Bạn được 5.000.000 đồng. Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, mức này bằng 50%.'
        self.assertEqual(cited(text + ' Bạn đã nắm rõ chưa ạ?', text), text)
        asked = text + ' Bạn sinh năm nào?'
        self.assertEqual(cited(asked, asked), asked)

    def test_retelling_keeps_the_way_it_was_counted(self):
        text = 'Bạn được 750.000 đồng cho 4 ngày. Theo khoản 2 Điều 45 Luật A số 1/2024/QH15, mỗi ngày bằng 75% lương tháng chia cho 24.'
        vague = 'Bạn được 750.000 đồng cho 4 ngày. Theo khoản 2 Điều 45 Luật A số 1/2024/QH15, mức hưởng tính trên tiền lương.'
        self.assertFalse(fits(vague, text, 'Nghỉ 4 ngày được bao nhiêu?', text))
        self.assertTrue(fits(text, text, 'Nghỉ 4 ngày được bao nhiêu?', text))

    def test_amount_repeated_by_the_asker_must_still_be_confirmed(self):
        text = 'Bạn được 1.875.000 đồng cho 5 ngày. Theo khoản 5 Điều 45 Luật A số 1/2024/QH15, từ nửa ngày tính là một ngày.'
        self.assertFalse(fits('Có, số tiền sẽ giảm xuống. Theo khoản 5 Điều 45 Luật A số 1/2024/QH15, 4 ngày rưỡi tính là 4 ngày rưỡi.', text,
                              'Nghỉ 4 ngày rưỡi có còn được 1.875.000 đồng không?', text))

    def test_early_pension_says_only_what_applies(self):
        known = said('huu_tri', 'tien', gioi='nam', tuoi=57, dong_thang=324, suy_giam=65, som_thang=44, luong=9_000_000)
        self.check(known, '4.680.000 đồng', 'lẻ từ 6 tháng giảm 1%', without=('không giảm', 'Muốn nghỉ sớm'))
        self.check(said('huu_tri', 'tien', gioi='nam', dong_thang=324, suy_giam=65, som_thang=80, luong=9_000_000), 'Chưa', '5 tuổi', '81%', without=('đồng mỗi tháng',))
        short = 'Bạn được 4.680.000 đồng mỗi tháng. Theo khoản 1 và khoản 3 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, mức này bằng 52% lương bình quân vì nghỉ sớm nên giảm 7%.'
        self.assertTrue(fits(short, known, 'Nghỉ sớm 3 năm 8 tháng, đóng 27 năm, lương 9.000.000 đồng được bao nhiêu?', known))

    def test_average_of_the_whole_time_given_as_the_salary(self):
        facts = dict(gioi='nữ', du_tuoi=True, dong_tu='2000', luong=5_000_000, binh_quan=[dict(nam_cuoi=6, luong=9_000_000)])
        self.check(said('huu_tri', 'tien', khu_vuc='nha_nuoc', **facts), '6.030.000 đồng', '6 năm cuối')
        self.check(said('huu_tri', 'tien', khu_vuc='tu_nhan', **facts), '3.350.000 đồng', 'toàn bộ thời gian')

    def test_dismissed_without_notice(self):
        text = said('khac', 'tien', sum='bi_duoi', luong=9_000_000, dac_biet='bị đuổi việc không báo trước')
        self.check(text, '18.000.000 đồng', '2 tháng lương', 'khoản 1 Điều 41 Bộ luật Lao động', 'không báo trước')
        self.assertIsNone(said('khac', 'tien', sum='bi_duoi', luong=9_000_000, dac_biet='đang mang thai bị đuổi việc'))

    def test_how_much_more_than_the_other_length(self):
        facts = dict(gioi='nam', dong_thang=240, luong=9_000_000, so_voi_thang=228)
        self.check(said('huu_tri', 'tien', **facts), '4.050.000 đồng', 'hơn 90.000 đồng', '19 năm', '44%')
        self.check(said('huu_tri', 'tien', **{**facts, 'dong_thang': 228, 'so_voi_thang': 240}), 'kém 90.000 đồng')

    def test_left_before_birth_files_at_the_agency(self):
        facts = dict(gioi='nữ', dong_thang=36, luong=6_500_000, nghi_truoc_sinh=2)
        text = said('thai_san', 'tien', da_nghi_viec=True, **facts)
        self.assertIn('cho cơ quan bảo hiểm xã hội, theo khoản 2 Điều 62', text)
        self.assertNotIn('cho công ty', text)
        self.assertIn('cho công ty', said('thai_san', 'tien', gioi='nữ', dong_truoc_sinh=12, luong=6_500_000))

    def test_dismissed_and_not_going_back(self):
        text = said('khac', 'tien', sum='bi_duoi', luong=9_000_000, khong_lam_lai=True)
        self.check(text, '18.000.000 đồng', 'khoản 2 Điều 41 Bộ luật Lao động', 'Điều 46', 'nửa tháng lương')
        self.assertNotIn('nhận bạn trở lại', text)

    def test_monthly_or_once_for_the_family(self):
        facts = dict(gioi='nam', loai_dong='bat_buoc', dong_thang=204, luong=7_000_000, than_nhan=[dict(nguoi='mẹ bạn', gioi='nữ', tuoi=59)])
        # 224 triệu chia 1.265.000 đồng là 177 tháng.
        self.check(said('tu_tuat', 'nen', **facts), '1.265.000 đồng', '224.000.000 đồng', '14 năm 9 tháng', 'điểm c khoản 2 Điều 88')

    def test_father_of_a_second_child_is_paid_under_the_right_law(self):
        text = said('thai_san', 'tien', gioi='nam', luong=12_000_000, con_thu=2, mo=True, sinh_con='2026-09')
        self.check(text, '5.000.000 đồng', '10 ngày', 'khoản 2 Điều 29 Luật Dân số', 'Điều 59')
        twins = text.replace('vợ sinh con thứ hai', 'vợ sinh đôi')
        self.assertTrue(fits(text, text, 'Vợ tôi sinh con thứ hai, tôi được bao nhiêu tiền?', text))
        self.assertFalse(fits(twins, text, 'Vợ tôi sinh con thứ hai, tôi được bao nhiêu tiền?', text))

    def test_seven_months_for_a_second_child_names_its_law(self):
        text = said('thai_san', 'tien', gioi='nữ', luong=7_200_000, con_thu=2, sinh_con='2026-09', dong_truoc_sinh=12)
        self.check(text, '55.460.000 đồng', '7 tháng nghỉ vì sinh con thứ hai, theo khoản 1 Điều 29 Luật Dân số')


class HospitalTests(CaseTests):
    """Điều 22 Luật Bảo hiểm y tế, Điều 17 và Điều 19 Nghị định 188/2025/NĐ-CP."""
    HERE = dict(vien='tu_di', cap_vien='chuyen_sau', tuyen_cu='tinh', dieu_tri='ngoai_tru', tong_hoa_don=7_000_000, trong_pham_vi=5_000_000)

    def bill(self, *asks, happened='2026-07', **facts):
        return said('y_te', *asks, sum='vien_phi', happened=happened, **facts)

    def test_outpatient_at_a_former_provincial_hospital(self):
        self.check(self.bill(muc_huong=80, **self.HERE), 'trả 2.000.000 đồng', 'tự trả 5.000.000 đồng', '50%', 'khoản 4 Điều 19 Nghị định số 188/2025/NĐ-CP')
        self.check(self.bill(muc_huong=95, ben_tra='nguoi_benh', **self.HERE), 'Bạn tự trả 4.625.000 đồng', '2.375.000 đồng')

    def test_before_july_2026_the_fund_pays_nothing(self):
        text = self.bill(muc_huong=80, happened='2026-06', **self.HERE)
        self.check(text, 'Không', '01/7/2026', 'tự trả cả 7.000.000 đồng', without=('2.000.000',))

    def test_inpatient_keeps_its_own_share(self):
        stay = {**self.HERE, 'dieu_tri': 'noi_tru'}
        self.check(self.bill(muc_huong=80, **stay), '4.000.000 đồng', 'điểm h khoản 4 Điều 22')
        del stay['tuyen_cu']
        self.check(self.bill(muc_huong=80, **stay), '1.600.000 đồng', '32%', 'điểm g khoản 4 Điều 22')

    def test_emergency_and_the_part_outside_the_scope(self):
        text = self.bill(muc_huong=80, vien='cap_cuu', tong_hoa_don=10_000_000, trong_pham_vi=8_000_000, ben_tra='nguoi_benh')
        self.check(text, 'tự trả 3.600.000 đồng', '6.400.000 đồng', '2.000.000 đồng ngoài phạm vi', 'khoản 5 Điều 22')

    def test_kind_of_visit_is_asked_when_it_decides(self):
        for name in ('dieu_tri', 'tuyen_cu'):
            facts = {key: value for key, value in self.HERE.items() if key != name}
            text = self.bill(muc_huong=80, **facts)
            self.assertTrue(text.endswith('?'), text)
            self.assertNotIn('2.000.000', text)

    def test_other_hospitals(self):
        base = dict(muc_huong=80, trong_pham_vi=5_000_000, vien='tu_di')
        self.check(self.bill(cap_vien='ban_dau', **base), '4.000.000 đồng', 'điểm c khoản 4')
        self.check(self.bill(cap_vien='co_ban', dieu_tri='noi_tru', **base), '4.000.000 đồng', 'điểm d khoản 4')
        self.check(self.bill(cap_vien='co_ban', dieu_tri='ngoai_tru', tuyen_cu='tinh', **base), '2.000.000 đồng', 'khoản 3 Điều 19')
        self.check(self.bill(cap_vien='chuyen_sau', dieu_tri='ngoai_tru', tuyen_cu='tinh', len_thang='co', **base), '4.000.000 đồng', 'điểm a khoản 4')

    def test_small_bill_is_paid_in_full(self):
        # 15% của 2.530.000 là 379.500 đồng.
        self.check(self.bill(muc_huong=80, tong_hoa_don=300_000, vien='dung_noi'), 'trả 300.000 đồng', '15%', 'khoản 1 Điều 17')

    def test_parts_larger_than_the_bill_are_asked_again(self):
        self.check(self.bill(muc_huong=80, tong_hoa_don=5_000_000, trong_pham_vi=8_000_000, vien='dung_noi'), 'chưa khớp')

    def test_total_alone_is_said_with_its_condition(self):
        self.check(self.bill(muc_huong=80, tong_hoa_don=100_000_000, vien='dung_noi'), '80.000.000 đồng', 'nếu cả hóa đơn nằm trong phạm vi bảo hiểm')

    def test_small_bill_beside_a_large_one(self):
        large = Understood('hoi', 'y_te', '', [], person='vợ bạn', facts=dict(muc_huong=80, vien='dung_noi', trong_pham_vi=3_000_000))
        text = self.bill('vi_sao', muc_huong=80, vien='dung_noi', tong_hoa_don=300_000, other=large)
        self.check(text, 'bạn được trả đủ 100%', 'vợ bạn được trả đủ mức thẻ 80%', '379.500 đồng')

    def test_two_bills_are_compared(self):
        mother = Understood('hoi', 'y_te', '', [], person='mẹ bạn', facts=dict(muc_huong=80, vien='cap_cuu', tong_hoa_don=10_000_000, trong_pham_vi=8_000_000))
        text = self.bill('vi_sao', muc_huong=95, other=mother, **self.HERE)
        self.check(text, 'cấp cứu', 'ngoại trú', '47,5%', '80%', 'khoản 5 Điều 22', 'khoản 4 Điều 19')


class BirthWindowTests(CaseTests):
    """12 tháng trước khi sinh theo khoản 2 Điều 8 Thông tư 12/2025/TT-BNV."""
    LEFT = dict(gioi='nữ', da_nghi_viec=True, dong_tu='2026-02', dong_den='2026-07')

    def test_months_are_counted_from_the_dates(self):
        ok = said('thai_san', 'dieu_kien', sinh_con='2027-02-15', **self.LEFT)
        self.check(ok, 'Có, ', '6 tháng', '02/2026', '01/2027')
        late = said('thai_san', 'dieu_kien', sinh_con='2027-03-15', **self.LEFT)
        self.check(late, 'Chưa', '5 tháng', '03/2026', '02/2027')
        early = said('thai_san', 'dieu_kien', sinh_con='2027-02-15', gioi='nữ', dong_tu='2026-01', dong_den='2026-06')
        self.check(early, 'Chưa', '5 tháng')

    def test_a_total_told_earlier_never_beats_the_dates(self):
        for old in (dict(dong_truoc_sinh=6), dict(nghi_truoc_sinh=6), dict(dong_thang=6)):
            self.check(said('thai_san', 'dieu_kien', sinh_con='2027-03-15', **old, **self.LEFT), 'Chưa', '5 tháng')

    def test_month_of_birth_counts_from_the_fifteenth_when_paid(self):
        paid = dict(gioi='nữ', dong_tu='2026-07', dong_den='2026-12')
        self.check(said('thai_san', 'dieu_kien', sinh_con='2026-12-20', **paid), 'Có, ', '6 tháng')
        self.check(said('thai_san', 'dieu_kien', sinh_con='2026-12-14', **paid), 'Chưa', '5 tháng')
        self.check(said('thai_san', 'dieu_kien', sinh_con='2026-12', **paid), 'ngày 15', without=('Chưa,',))

    def test_which_months_to_look_at(self):
        text = said('thai_san', 'thang_nao', 'dieu_kien', gioi='nữ', da_nghi_viec=True, sinh_con='2027-02-15')
        self.check(text, 'từ tháng 02/2026 đến tháng 01/2027', '6 tháng', 'khoản 2 Điều 8 Thông tư số 12/2025/TT-BNV')

    def test_enough_or_not_comes_before_the_leave(self):
        text = said('thai_san', 'thoi_gian', 'dieu_kien', sinh_con='2027-02-15', **self.LEFT)
        self.check(text, 'Có, ', 'đã đóng 6 tháng', 'được nghỉ 6 tháng', 'Đã nghỉ việc trước khi sinh thì vẫn được hưởng')
        self.check(said('thai_san', 'dieu_kien', 'thang_nao', gioi='nữ', da_nghi_viec=True, sinh_con='2027-02-15'), 'từ tháng 02/2026 đến tháng 01/2027')

    def test_already_entitled_is_not_conditional(self):
        text = said('thai_san', 'thoi_gian', 'tien', gioi='nữ', luong=8_400_000, con_thu=2, sinh_con='2026-11', du_dieu_kien=True)
        self.check(text, '63.860.000 đồng', '7 tháng', without=('nếu đã đóng',))

    def test_husband_asks_about_the_one_time_money(self):
        facts = dict(person='chồng chị bạn', gioi='nam', luong=12_000_000, con_thu=2, sinh_con='2026-11')
        text = said('thai_san', 'tien', 'tro_cap_sinh', vo_huong='co', **facts)
        self.check(text, '10 ngày', '5.000.000 đồng', 'Không có thêm trợ cấp một lần', 'khoản 1 Điều 58')
        self.check(said('thai_san', 'tien', 'tro_cap_sinh', vo_huong='khong', **facts), '5.000.000 đồng', '5.060.000 đồng')
        # Chưa nói lương thì khoản một lần vẫn tính được.
        self.check(said('thai_san', 'tien', 'tro_cap_sinh', gioi='nam', dong_thang=36, so_con=2, vo_huong='khong'), '10 ngày', '10.120.000 đồng')


class SickChildTests(CaseTests):
    """Điều 44 và Điều 45 Luật Bảo hiểm xã hội."""
    def child(self, *asks, **facts):
        return said('om_dau', *asks, sum='cham_con', **facts)

    def test_longest_leave_by_age(self):
        self.check(self.child('thoi_gian', tuoi_con=2), '20 ngày', 'khoản 1', 'Điều 44')
        self.check(self.child('thoi_gian', tuoi_con=5), '15 ngày')
        self.check(self.child('dieu_kien', tuoi_con=7), 'Không', '7 tuổi')
        self.check(self.child('thoi_gian'), '20 ngày', '15 ngày', 'bao nhiêu tuổi?')

    def test_days_asked_for_one_or_two_ages(self):
        self.check(self.child('tien', 'thoi_gian', tuoi_con=5, question='Con 5 tuổi ốm, tôi nghỉ mấy ngày thì được trả tiền?'), '15 ngày')
        text = self.child('thoi_gian', tuoi_con=2, question='Con 2 tuổi và con 5 tuổi cùng ốm thì mẹ được nghỉ mỗi bé mấy ngày?')
        self.check(text, '20 ngày', '15 ngày', without=('Con bao nhiêu tuổi?',))
        self.assertFalse(self.child('dieu_kien', tuoi_con=1, ngay_nghi=3, question='Con sinh đôi ốm, nghỉ 3 ngày thì được tính 6 ngày phải không?').startswith('Có'))

    def test_hours_are_rounded_day_by_day(self):
        text = self.child('tien', tuoi_con=5, luong=9_600_000, gio_nghi=[3, 4.5], gio_ngay=8)
        self.check(text, '1,5 ngày', '450.000 đồng', 'khoản 5 Điều 45')
        # Cùng cách tính cho người lao động tự ốm.
        self.check(said('om_dau', 'tien', luong=9_600_000, gio_nghi=[2, 2]), '1 ngày', '300.000 đồng')

    def test_yearly_limit_is_answered_after_a_paid_leave(self):
        text = self.child('thoi_gian', tuoi_con=6, luong=7_200_000, gio_nghi=[5, 2, 8], question='Mỗi năm tôi được nghỉ chăm con tối đa mấy ngày?')
        self.check(text, '15 ngày', without=('562.500',))
        text = self.child('tien', tuoi_con=6, luong=7_200_000, gio_nghi=[5, 2, 8], question='Mỗi năm tôi được nghỉ chăm con tối đa mấy ngày?')
        self.check(text, '15 ngày', without=('562.500',))

    def test_two_parents_are_added_up(self):
        wife = Understood('hoi', 'om_dau', '', [], person='vợ bạn', facts=dict(tuoi_con=5, luong=12_000_000, ngay_nghi=2))
        text = self.child('tong', tuoi_con=5, luong=9_600_000, gio_nghi=[3, 4.5], other=wife)
        self.check(text, '1.200.000 đồng', '450.000 đồng', '750.000 đồng')

    def test_only_the_compulsory_parent_is_paid(self):
        father = Understood('hoi', 'om_dau', '', [], person='chồng bạn', facts=dict(tuoi_con=4, luong=12_000_000, ngay_nghi=4, loai_dong='tu_nguyen'))
        text = self.child('tong', tuoi_con=4, luong=8_000_000, ngay_nghi=4, loai_dong='bat_buoc', other=father)
        self.check(text, '1.000.000 đồng', 'chồng bạn đóng tự nguyện', without=('2.500.000',))

    def test_no_more_than_the_yearly_days(self):
        self.check(self.child('tien', tuoi_con=4, luong=9_600_000, ngay_nghi=18), '15 ngày', '4.500.000 đồng')

    def test_voluntary_insurance_has_no_such_leave(self):
        self.check(self.child('tien', tuoi_con=4, loai_dong='tu_nguyen'), 'Không', 'Điều 4')


class FamilyTests(CaseTests):
    """Tử tuất: đúng người, đúng mức, đúng tháng bắt đầu."""
    MOTHER = dict(nguoi='mẹ bạn', gioi='nữ', tuoi=62)
    CHILD = dict(nguoi='em nhỏ', quan_he='con', tuoi=12)
    DEAD = dict(happened='2026-11', person='bố bạn', gioi='nam', dong_thang=192, loai_dong='bat_buoc')

    def test_first_month_is_the_one_after_the_death(self):
        self.check(said('tu_tuat', 'tuat_thang', 'khi_nao', than_nhan=[self.MOTHER, self.CHILD], **self.DEAD),
                   'mỗi người được 1.265.000 đồng mỗi tháng', 'từ tháng 12/2026', without=('1.771.000',))
        late = {**self.DEAD, 'happened': '2026-12'}
        self.check(said('tu_tuat', 'tuat_thang', 'khi_nao', than_nhan=[self.CHILD], **late), 'từ tháng 01/2027')

    def test_who_gets_what_in_one_answer(self):
        text = said('tu_tuat', 'tien', 'khi_nao', than_nhan=[{**self.MOTHER, 'thu_nhap': 2_530_000, 'lo_mai_tang': True}, self.CHILD], **self.DEAD)
        self.check(text, 'Mẹ bạn nhận 25.300.000 đồng', 'em nhỏ được 1.265.000 đồng mỗi tháng', 'từ tháng 12/2026', 'khoản 3 Điều 86')

    def test_the_one_who_buries_is_named(self):
        family = [{**self.MOTHER, 'thu_nhap': 2_530_000, 'lo_mai_tang': True}, self.CHILD]
        self.check(said('tu_tuat', 'mai_tang', than_nhan=family, **self.DEAD), 'Mẹ bạn được nhận một lần 25.300.000 đồng')
        text = said('tu_tuat', 'tien', question='Mẹ tôi còn nhận được tiền mai táng không?', than_nhan=family, **self.DEAD)
        self.check(text, 'Có, mẹ bạn được nhận một lần 25.300.000 đồng', without=('1.265.000',))

    def test_reason_stays_with_its_own_person(self):
        grown = dict(nguoi='em lớn', quan_he='con', tuoi=18)
        text = said('tu_tuat', 'tuat_thang', than_nhan=[{**self.MOTHER, 'thu_nhap': 2_530_000}, grown, self.CHILD], **self.DEAD)
        self.check(text, 'nên không được, theo khoản 3 Điều 86 Luật này; em lớn đã đủ 18 tuổi')

    def test_one_time_money_of_a_pensioner(self):
        text = said('tu_tuat', 'tien', question='Bố mất khi hưởng lương hưu 3 tháng, lương hưu 5 triệu thì tuất một lần được bao nhiêu?', person='bố bạn', da_huu=True, huong_thang=3, luong=5_000_000)
        self.check(text, '237.500.000 đồng', 'khoản 2 Điều 89')

    def test_grown_child_is_answered_without_the_years(self):
        text = said('tu_tuat', 'dieu_kien', question='Con 20 tuổi có được tuất hằng tháng khi bố mất không?', than_nhan=[dict(nguoi='bạn', quan_he='con', tuoi=20)])
        self.check(text, 'Không', 'đã đủ 18 tuổi', 'Điều 86', without=('bạn đã đóng',))
        self.assertNotIn('Bạn đã đóng', said('tu_tuat', 'tien'))

    def test_voluntary_has_no_monthly_money(self):
        text = said('tu_tuat', 'dieu_kien', question='Người đóng tự nguyện 12 năm mất thì gia đình có được tuất hằng tháng không?', dong_thang=144, loai_dong='tu_nguyen')
        self.assertTrue(text.startswith('Không'), text)
        self.check(text, 'Điều 110', '25.300.000 đồng')

    def test_only_the_last_question_counts(self):
        family = [{**self.MOTHER, 'thu_nhap': 2_530_000, 'lo_mai_tang': True}, self.CHILD]
        text = said('tu_tuat', 'tien', 'khi_nao', question='Mẹ tôi là người lo mai táng. Ai còn được hưởng trợ cấp tuất hằng tháng và tổng là bao nhiêu?', than_nhan=family, **self.DEAD)
        self.check(text, 'Em nhỏ được 1.265.000 đồng', without=('25.300.000',))

    def test_who_is_not_a_yes_or_no_question(self):
        text = said('tu_tuat', 'dieu_kien', question='Ai được nhận, mỗi người bao nhiêu?', than_nhan=[self.CHILD], **self.DEAD)
        self.assertTrue(text.startswith('Em nhỏ được'), text)

    def test_small_pension_does_not_exclude(self):
        self.check(said('tu_tuat', 'tuat_thang', than_nhan=[{**self.MOTHER, 'thu_nhap': 1_000_000}], **self.DEAD), 'Mẹ bạn được 1.265.000 đồng')
        text = said('tu_tuat', 'tuat_thang', than_nhan=[{**self.MOTHER, 'co_thu_nhap': True}], **self.DEAD)
        self.check(text, 'Mẹ bạn nhận mỗi tháng bao nhiêu?', '2.530.000 đồng', without=('Không,',))
        self.check(said('tu_tuat', 'tuat_thang', than_nhan=[{**self.MOTHER, 'di_lam': True}], **self.DEAD), 'Không', 'khoản 3 Điều 86')

    def test_no_more_than_four_people(self):
        many = [dict(nguoi=f'con thứ {word}', quan_he='con', tuoi=5) for word in ('nhất', 'hai', 'ba', 'tư', 'năm')]
        self.check(said('tu_tuat', 'tuat_thang', than_nhan=many, **self.DEAD), 'Tối đa 4 người', '5.060.000 đồng', 'khoản 2 Điều 87')

    def test_nobody_left_to_raise_the_child(self):
        self.check(said('tu_tuat', 'tuat_thang', than_nhan=[{**self.CHILD, 'khong_ai_nuoi': True}], **self.DEAD), 'Em nhỏ được 1.771.000 đồng', '70%')

    def test_nothing_known_about_the_dead_is_asked(self):
        text = said('tu_tuat', 'tien', person='bố bạn', gioi='nam')
        self.check(text, 'bao nhiêu năm')
        self.assertTrue(text.endswith('?'), text)


class OwnLawTests(CaseTests):
    def test_voluntary_pension_has_its_own_articles(self):
        text = said('huu_tri', 'tien', gioi='nữ', du_tuoi=True, dong_thang=240, luong=5_000_000, loai_dong='tu_nguyen')
        self.check(text, '2.750.000 đồng', 'khoản 1 Điều 99', without=('Điều 66', 'công ty'))
        self.check(said('huu_tri', 'dieu_kien', gioi='nữ', tuoi=50, dong_thang=120, loai_dong='tu_nguyen'), 'Điều 98', without=('Điều 64',))

    def test_company_compensation_uses_its_own_salary(self):
        text = said('tai_nan_lao_dong', 'tien', suy_giam=30, luong=8_000_000, ben_tra='cong_ty', loi_mot_phan=True)
        self.check(text, '9,5 tháng lương', '6 tháng trước tai nạn', 'nếu')
        text = said('tai_nan_lao_dong', 'tien', suy_giam=30, luong=8_000_000, luong_boi_thuong=10_000_000, ben_tra='cong_ty', loi_mot_phan=True)
        self.check(text, '95.000.000 đồng', without=('nếu',))

    def test_company_part_of_an_accident_on_the_road(self):
        text = said('tai_nan_lao_dong', 'tien', suy_giam=30, tren_duong=True, luong_boi_thuong=10_000_000, ben_tra='cong_ty')
        self.check(text, '38.000.000 đồng', 'người khác gây ra', 'không xác định được người gây ra', 'khoản 2 Điều 39', without=('Quỹ',))

    def test_voluntary_death_under_five_years(self):
        text = said('tu_tuat', 'tien', person='bố bạn', dong_thang=48, luong=5_000_000, loai_dong='tu_nguyen')
        self.check(text, 'bằng số tiền đã đóng', 'điểm c khoản 2 Điều 110', without=('40.000.000',))

    def test_voluntary_father_is_paid_beside_the_mother(self):
        text = said('thai_san', 'tien', gioi='nam', loai_dong='tu_nguyen', vo_huong='co')
        self.check(text, '2.000.000 đồng', 'Điều 94', without=('nếu vợ không hưởng',))

    def test_voluntary_pension_is_not_taken_from_the_last_years(self):
        text = said('huu_tri', 'tien', gioi='nữ', du_tuoi=True, dong_thang=180, loai_dong='tu_nguyen', binh_quan=[dict(nam_cuoi=5, luong=9_000_000)])
        self.check(text, '45%', without=('4.050.000',))

    def test_one_time_money_for_the_years_beyond(self):
        ask = 'Tôi được trợ cấp một lần bao nhiêu khi nghỉ hưu?'
        self.check(said('huu_tri', 'tien', question=ask, gioi='nam', dong_thang=456, luong=10_000_000), '15.000.000 đồng', 'khoản 2 Điều 68', '3 năm', without=('7.500.000',))
        self.check(said('huu_tri', 'tien', question=ask, gioi='nữ', dong_thang=384), '1 tháng lương bình quân', '30 năm')
        self.check(said('huu_tri', 'tien', question=ask, gioi='nam', dong_thang=360), 'Không', '35 năm', 'khoản 1 Điều 68')

    def test_how_much_earlier_for_hard_work(self):
        self.check(said('huu_tri', 'khi_nao', question='Tôi làm hầm lò 16 năm thì được nghỉ hưu sớm bao nhiêu tuổi?', nghe='ham_lo', nghe_thang=192, dong_thang=192), '10 tuổi', 'Điều 64')
        self.check(said('huu_tri', 'khi_nao', question='Làm nghề nặng nhọc 16 năm thì về hưu sớm mấy tuổi?', nghe='nang_nhoc', nghe_thang=192, dong_thang=192), '5 tuổi', 'Điều 64')

    def test_once_or_monthly_is_answered_first(self):
        text = said('tai_nan_lao_dong', 'dieu_kien', 'tien', suy_giam=30, luong=8_000_000, ben_tra='quy')
        self.check(text, 'một lần', '44.275.000 đồng', 'bao nhiêu năm', without=('Công ty',))
        self.assertFalse(text.startswith('Có'), text)

    def test_spells_of_payment_are_added_up(self):
        spells = [dict(tu='2005-01', den='2014-12'), dict(tu='2018-01', den='2025-12')]
        self.check(said('huu_tri', 'tien', gioi='nữ', du_tuoi=True, cac_dot=spells, luong=6_000_000), '51%')


class PayerTests(unittest.TestCase):
    BILL = ('Quỹ bảo hiểm y tế trả 6.400.000 đồng, mẹ bạn tự trả 3.600.000 đồng. Theo khoản 5 Điều 22 Luật A số 1/2024/QH15, cấp cứu thì quỹ trả đủ 80%.')

    def test_amounts_may_not_change_hands(self):
        swapped = self.BILL.replace('6.400.000', 'X').replace('3.600.000', '6.400.000').replace('X', '3.600.000')
        self.assertTrue(fits(self.BILL, self.BILL, 'Quỹ trả bao nhiêu?', self.BILL))
        self.assertFalse(fits(swapped, self.BILL, 'Quỹ trả bao nhiêu?', self.BILL))

    def test_payer_carries_over_the_word_and(self):
        text = 'Quỹ bảo hiểm y tế trả 2.400.000 đồng, bạn tự trả 600.000 đồng. Theo khoản 1 Điều 22 Luật A số 1/2024/QH15, quỹ trả 80%.'
        wrong = 'Quỹ bảo hiểm y tế trả 2.400.000 đồng và thanh toán luôn 600.000 đồng. Theo khoản 1 Điều 22 Luật A số 1/2024/QH15, quỹ trả 80%.'
        self.assertFalse(fits(wrong, text, 'Quỹ trả bao nhiêu?', text))

    def test_month_in_the_result_is_kept(self):
        text = 'Em nhỏ được 1.265.000 đồng mỗi tháng, từ tháng 12/2026. Theo khoản 1 Điều 87 Luật A số 1/2024/QH15, mức này bằng 50%.'
        self.assertFalse(fits(text.replace(', từ tháng 12/2026', ''), text, 'Từ tháng nào?', text))
        self.assertTrue(fits(text, text, 'Từ tháng nào?', text))


if __name__ == '__main__':
    unittest.main()
