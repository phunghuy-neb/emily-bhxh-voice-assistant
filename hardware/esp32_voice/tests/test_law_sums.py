import unittest

from law_sums import FUNCTIONS as F, evaluate


def evaluate_or_error(text):
    try:
        return evaluate(text, {})
    except ValueError as error:
        return error


class LawSumsTests(unittest.TestCase):
    def check(self, expected, name, *args):
        self.assertAlmostEqual(F[name](*args), expected, places=2, msg=f'{name}{args}')

    def test_years_put_where_months_belong_are_turned_into_months(self):
        # Không có nửa tháng đóng: 1,5 ở chỗ số tháng chỉ có thể là một năm rưỡi.
        self.assertAlmostEqual(evaluate('thoi_viec_con_lai(20000000, 1.5)', {}), 15000000)
        self.assertAlmostEqual(evaluate('mat_viec_con_lai(20000000, 3.5)', {}), 70000000)
        self.assertAlmostEqual(evaluate("ty_le_huu('nam', 16.5, 0)", {}), evaluate("ty_le_huu('nam', 198, 0)", {}))
        self.assertAlmostEqual(evaluate('thoi_viec_con_lai(20000000, 18)', {}), 15000000)

    def test_pension(self):
        self.check(45, 'ty_le_huu', 'nu', 180)
        self.check(40, 'ty_le_huu', 'nam', 180)
        self.check(44.5, 'ty_le_huu', 'nam', 16 * 12 + 11 + 12 * 2 + 1 + 6)
        self.check(75, 'ty_le_huu', 'nam', 38 * 12)
        self.check(46, 'ty_le_huu', 'nu', 186)
        self.check(9_000_000, 'luong_huu', 'nam', 456, 12_000_000)
        # Nghỉ sớm 2 năm 7 tháng: trừ 2 x 2% rồi trừ thêm 1%.
        self.check(4_600_000, 'luong_huu', 'nu', 192 + 24, 10_000_000, 31)
        with self.assertRaises(ValueError):
            F['ty_le_huu']('nam', 179)

    def test_lump_sum_for_years_beyond_the_top(self):
        self.check(54_000_000, 'tro_cap_vuot_huu', 'nam', 36 * 12, 24, 12_000_000)
        self.check(30_000_000, 'tro_cap_vuot_huu', 'nam', 36 * 12, 12, 12_000_000)
        # Lúc đủ tuổi mới 34 năm: năm đóng sau chỉ tính phần nằm trên 35 năm.
        self.check(24_000_000, 'tro_cap_vuot_huu', 'nam', 34 * 12, 24, 12_000_000)
        self.check(0, 'tro_cap_vuot_huu', 'nu', 30 * 12, 0, 12_000_000)

    def test_pensioner_moving_abroad_for_good(self):
        # 10 năm trước 2014 và 10 năm từ 2014 là 35 tháng lương hưu, đã lĩnh 24 tháng thì trừ 12.
        self.check(23 * 5_000_000, 'huu_dinh_cu', 120, 120, 24, 5_000_000)
        self.check(3 * 5_000_000, 'huu_dinh_cu', 120, 120, 90, 5_000_000)

    def test_health_card_with_state_support(self):
        self.check(683_100, 'bhyt_co_ho_tro', 50, 12, 2_530_000)
        self.check(0, 'bhyt_co_ho_tro', 100, 12, 2_530_000)
        with self.assertRaises(ValueError):
            F['bhyt_co_ho_tro'](0.5, 12, 2_530_000)

    def test_one_time_payment_for_regional_allowance(self):
        self.check(11_385_000, 'tro_cap_khu_vuc', 0.5, 60, 2_530_000)

    def test_withdrawing_once(self):
        # 2 năm 4 tháng trước 2014 và 10 năm 2 tháng từ 2014: 4 tháng lẻ chuyển sang sau, thành 2 năm và 10,5 năm.
        self.check(24 * 8_400_000, 'rut_mot_lan', 28, 122, 8_400_000)
        self.check(0.22 * 5 * 6_000_000, 'rut_mot_lan', 0, 5, 6_000_000)
        self.check(2 * 6_000_000, 'rut_mot_lan', 0, 11, 6_000_000)

    def test_leaving_a_job(self):
        self.check(108_000_000, 'mat_viec', 54_000_000, 60, 47)
        self.check(108_000_000, 'mat_viec', 54_000_000, 60, 48)
        self.check(5 * 10_000_000, 'mat_viec', 10_000_000, 90, 30)
        self.check(27_000_000, 'thoi_viec', 54_000_000, 60, 48)
        self.check(40_500_000, 'thoi_viec', 54_000_000, 60, 47)
        self.check(0, 'thoi_viec', 54_000_000, 60, 60)
        self.check(23_650_000, 'that_nghiep_thang', 50_000_000, 2)
        self.check(6_000_000, 'that_nghiep_thang', 10_000_000, 4)
        for months, expected in ((11, 0), (12, 3), (47, 3), (48, 4), (300, 12)):
            self.check(expected, 'thang_that_nghiep', months)

    def test_paying_in(self):
        self.check(3_744_000, 'tru_bhxh', 52_000_000, 2_340_000)
        self.check(3_920_000, 'tru_bhxh', 49_000_000, 2_530_000)
        self.check(1_050_000, 'tru_luong', 10_000_000, 2_530_000, 1)
        self.check(0.095 * 50_600_000 + 600_000, 'tru_luong', 60_000_000, 2_530_000, 1)
        self.check(2_150_000, 'cong_ty_dong', 10_000_000, 2_530_000, 1)
        self.check(4 * 0.045 * 0.7 * 2_530_000, 'bhyt_ho', 2, 4, 2_530_000)

    def test_sick_leave(self):
        self.check(4_250_000, 'om_dau', 12_000_000, 16, 179, 28, 1)
        self.check(5_600_000, 'om_dau', 12_000_000, 16, 180, 28, 1)
        self.check(750_000, 'om_dau', 12_000_000, 16, 179, 28, 0)
        self.check(4_500_000, 'om_dau', 12_000_000, 16, 179, 28, 0, 1)
        self.check(1_800_000, 'con_om', 9_600_000, 6)

    def test_lost_pregnancy(self):
        for weeks, expected in ((4.9, 10), (5, 20), (13, 40), (21.9, 40), (22, 50)):
            self.check(expected, 'ngay_nghi_mat_thai', weeks)

    def test_months_counted_before_birth(self):
        paid = '2025-06..2025-06, 2026-02..2026-02, 2026-06..2026-06'
        self.check(3, 'thang_dong_truoc_sinh', '2026-06-14', 12, 'khong', paid + ', 2026-05')
        self.check(5, 'thang_dong_truoc_sinh', '2026-10-14', 24, 'co', '2024-11..2025-03')
        self.check(6, 'thang_dong_truoc_sinh', '2026-10-15', 24, 'co', '2024-11..2025-03')
        # Tháng xa nhất rơi khỏi cửa sổ khi tháng sinh được tính.
        self.check(6, 'thang_dong_truoc_sinh', '2026-10-15', 12, 'co', '2025-10..2026-03')

    def test_accident(self):
        self.check(3_361_000, 'tai_nan_thang', 81, 1, 14_400_000, 2_530_000)
        self.check((0.30 + 0.02 * 4) * 2_530_000 + (0.005 + 0.003 * 4) * 10_000_000, 'tai_nan_thang', 35, 5, 10_000_000, 2_530_000)
        self.check((5 + 0.5 * 10) * 2_530_000 + (0.5 + 0.3 * 2) * 10_000_000, 'tai_nan_mot_lan', 15, 3, 10_000_000, 2_530_000)
        self.check((1.5 + 0.4 * 5) * 10_000_000, 'cong_ty_tai_nan', 15, 10_000_000, 'khong')
        self.check(30 * 10_000_000 * 0.4, 'cong_ty_tai_nan', 85, 10_000_000, 'co')

    def test_survivors(self):
        self.check(48 * 7_200_000, 'tuat_dang_huong_huu', 2, 7_200_000)
        self.check(47.5 * 7_200_000, 'tuat_dang_huong_huu', 3, 7_200_000)
        self.check(3 * 7_200_000, 'tuat_dang_huong_huu', 200, 7_200_000)
        self.check(3 * 5_000_000, 'tuat_mot_lan', 0, 12, 5_000_000)
        self.check(20 * 5_000_000, 'tuat_mot_lan', 0, 120, 5_000_000)

    def test_hospital_bill(self):
        self.check(2_530_000, 'con_thieu_6_thang', 11_700_000, 2_340_000, 2_530_000)
        self.check(0, 'con_thieu_6_thang', 15_000_000, 2_340_000, 2_530_000)
        self.check(2_530_000, 'cung_tra_du_5_nam', 15_000_000, 80, 2_530_000)
        self.check(3_000_000, 'cung_tra', 15_000_000, 80)

    def test_other_sums_with_a_rate_in_the_law(self):
        self.check(77_000_000, 'thai_san', 11_000_000, 7)
        self.check(16_000_000, 'thai_san', 12_000_000, 0, 40)
        self.check(5_000_000, 'chong_nghi_sinh', 12_000_000, 10)
        self.check(5 * 759_000, 'duong_suc', 5, 2_530_000)
        self.check(1.7 * 2_530_000, 'tuat_thang', 2, 1, 2_530_000)
        self.check(3 * 2_200_000, 'dong_bu', 10_000_000, 3)
        self.check(6 * (1_100_000 - 66_000), 'tu_nguyen', 5_000_000, 6, 20, 1_500_000)
        self.check(0.22 * 50_600_000, 'tu_nguyen', 60_000_000, 1)
        self.check(32, 'the_trai_tuyen', 80, 'noi_tru_chuyen_sau')
        self.check(300_000, 'lam_them', 50_000, 3, 'tuan')
        self.check(200_000, 'lam_them', 50_000, 2, 'thuong', 'co')
        with self.assertRaises(ValueError):
            F['tuat_thang'](4, 1, 2_530_000)
        with self.assertRaises(ValueError):
            F['dong_bu'](10_000_000, 7)

    def test_dates(self):
        self.assertEqual(F['han_3_thang']('2026-07-15'), '15/10/2026')
        self.assertEqual(F['han_3_thang']('2026-11-30'), '28/02/2027')

    def test_arguments_of_the_wrong_kind_are_refused(self):
        for bad in ('tu_nguyen(2500000, 2530000, 5)', 'mat_viec(60, 54000000, 48)', 'that_nghiep_thang(10000000, 5)', 'tru_bhxh(20000000, 2500000)', 'cung_tra(3000000, 0.8)'):
            with self.assertRaises(ValueError, msg=bad):
                evaluate(bad, {})

    def test_going_to_a_hospital_without_a_referral_gives_money(self):
        self.check(1_920_000, 'quy_tra_tu_di', 6_000_000, 80, 'noi_tru_chuyen_sau')
        self.check(2_280_000, 'quy_tra_tu_di', 6_000_000, 95, 'noi_tru_chuyen_sau')
        self.check(150_000, 'quy_tra_tu_di', 300_000, 80, 'ngoai_tru_tinh')

    def test_annual_leave_counts_the_years_at_the_company(self):
        self.check(14, 'phep_nam', 'thuong', 12, 10)
        self.check(8, 'phep_nam', 'thuong', 8, 0)
        self.check(15, 'phep_nam', 'nang', 12, 7)
        self.check(16, 'phep_nam', 'dac_biet', 12, 4)

    def test_a_second_look_at_an_injury_pays_the_difference(self):
        self.check(22 * .5 * 2_530_000, 'giam_dinh_lai', 6, 28, 2_530_000)
        self.check(0, 'giam_dinh_lai', 20, 18, 2_530_000)
        self.assertIsInstance(evaluate_or_error('giam_dinh_lai(20, 40, 2530000)'), ValueError)
        self.check(.5 * 2_530_000, 'phan_suy_giam', 41, 2_530_000)

    def test_moving_a_patient(self):
        self.check(2 * 25 * .2 * 21_000, 'van_chuyen', 'xe_vien', 25, 21_000, 22_500)
        self.check(2 * 25 * .2 * 20_000, 'van_chuyen', 'xe_vien', 25, 21_000, 20_000)
        self.check(105_000, 'van_chuyen', 'tu_tuc', 25, 21_000, 900_000)
        self.check(90_000, 'van_chuyen', 'tu_tuc', 25, 21_000, 90_000)

    def test_part_of_a_sick_day_is_rounded_as_the_law_says(self):
        self.check(12_000_000 * .75 / 24 * 3.5, 'om_dau', 12_000_000, 3.25, 372)
        self.check(12_000_000 * .75 / 24 * 3.5, 'om_dau', 12_000_000, 3.5, 372)
        self.check(12_000_000 * .75 / 24 * 4, 'om_dau', 12_000_000, 3.75, 372)

    def test_accents_in_a_function_name_are_ignored(self):
        self.assertEqual(evaluate('quỹ_tra(5000000, 80)', {}), 4_000_000)

    def test_the_low_cost_visit_must_be_under_the_limit(self):
        self.assertEqual(evaluate('quy_tra(379500, 80)', {}), 303_600)
        self.assertEqual(evaluate('quy_tra(379499, 80)', {}), 379_499)

    def test_a_stray_letter_of_another_script_is_dropped(self):
        self.assertEqual(evaluate('\u17c6min(5, 7)', {}), 5)
        self.assertEqual(evaluate('9 \u2212 4', {}), 5)

    def test_the_region_may_be_given_by_its_minimum_wage(self):
        self.assertEqual(evaluate('tru_bhtn(82000000, 3700000)', {}), 740_000)

    def test_a_cheap_visit_is_paid_in_full_by_the_fund(self):
        # Dưới 15% lương cơ sở một lần khám: quỹ trả đủ (điểm b khoản 1 Điều 22).
        self.check(0, 'cung_tra', 300_000, 80)
        self.check(300_000, 'quy_tra', 300_000, 80)
        self.check(379_500 * .2, 'cung_tra', 379_500, 80)
        self.check(360_000 * .2, 'cung_tra', 360_000, 80, 2_340_000)

    def test_months_on_the_calendar(self):
        self.assertEqual(F['them_thang']('2026-07-03', 6), '03/01/2027')
        self.assertEqual(F['them_thang']('2026-08-31', 6), '28/02/2027')
        self.assertEqual(F['them_thang']('2026-07-03', 6, -1), '02/01/2027')
        self.assertEqual(F['han_3_thang']('2026-11-30'), F['them_thang']('2026-11-30', 3))

    def test_days_on_the_calendar(self):
        self.assertEqual(F['ngay_cuoi']('2026-12-28', 7), '03/01/2027')
        self.check(2, 'thang_huong_thu', '2026-08-20', '2026-10-19')
        self.check(3, 'thang_huong_thu', '2026-08-20', '2026-10-21')
        self.check(1, 'thang_huong_thu', '2026-08-31', '2026-09-30')
        self.check(3, 'ngay_trong_thang', '2026-12-28', 7, '2027-01')
        self.check(3, 'ngay_trong_thang', '2026-12-28', 7, 'tháng 2027-1')

    def test_pension_rise_of_july_2026(self):
        self.check(3_756_000, 'huu_tang_7_2026', 3_200_000, 'co')
        self.check(3_800_000, 'huu_tang_7_2026', 3_300_000, 'co')
        self.check(4_320_000, 'huu_tang_7_2026', 4_000_000, 'co')
        self.check(3_456_000, 'huu_tang_7_2026', 3_200_000, 'khong')

    def test_retirement_month_follows_the_appendix_of_decree_135(self):
        # Mỗi mốc là tháng sinh đầu và cuối của một nhóm trong Phụ lục I, II Nghị định 135/2020/NĐ-CP.
        table = {
            'nam': (('1961-01', '05/2021'), ('1961-09', '01/2022'), ('1961-10', '05/2022'), ('1963-04', '05/2024'), ('1964-09', '01/2026'), ('1964-10', '05/2026'),
                    ('1965-06', '01/2027'), ('1965-07', '05/2027'), ('1966-03', '01/2028'), ('1966-04', '05/2028')),
            'nữ': (('1966-01', '06/2021'), ('1966-09', '06/2022'), ('1969-04', '01/2026'), ('1969-05', '06/2026'), ('1969-12', '01/2027'), ('1970-01', '06/2027'),
                   ('1973-05', '06/2032'), ('1975-04', '01/2035'), ('1975-05', '06/2035')),
        }
        for sex, rows in table.items():
            for born, first in rows:
                with self.subTest(sex=sex, born=born):
                    self.assertEqual(F['thang_huong_huu'](born, sex), f'01/{first}')
        for born, sex, first in (('1969-10-20', 'nam', '05/2026'), ('1974-05', 'nữ', '06/2026'), ('1971-04', 'nam', '05/2028'), ('1976-04', 'nữ', '01/2029')):
            self.assertEqual(F['thang_huong_huu'](born, sex, 5), f'01/{first}')

    def test_wage_region_is_looked_up_in_decree_293(self):
        for place, province, region in (('phường Dĩ An', 'TP Hồ Chí Minh', 1), ('Hòa Bình', 'TPHCM', 1), ('Thủ Dầu Một', 'tỉnh Bình Dương', 1), ('xã Cần Giờ', 'Hồ Chí Minh', 2),
                                        ('Hoà Khánh', 'Đà Nẵng', 2), ('Thành Sen', 'Hà Tĩnh', 3), ('Hoàn Kiếm', 'Hà Nội', 1), ('đặc khu Phú Quốc', 'Kiên Giang', 2), ('B’ Lao', 'Lâm Đồng', 2)):
            with self.subTest(place=place, province=province):
                self.assertEqual(F['vung_luong'](place, province), region)

    def test_unlisted_place_is_asked_about_not_guessed(self):
        with self.assertRaisesRegex(ValueError, 'vùng 4'):
            F['vung_luong']('Kỳ Anh', 'Hà Tĩnh')
        with self.assertRaisesRegex(ValueError, 'tỉnh'):
            F['vung_luong']('Dĩ An', 'Atlantis')
        self.assertEqual(evaluate('vung_luong("Dĩ An", "Bình Dương")', {}), 1)

    def test_old_pay_is_brought_to_the_value_of_2026(self):
        for year, factor in ((1990, 5.81), (1995, 4.91), (2010, 1.96), (2015, 1.36), (2024, 1.03), (2026, 1)):
            self.check(factor, 'he_so_truot_gia', year)
        # 12 tháng 2015 × 5 triệu × 1,36 và 12 tháng 2020 × 8 triệu × 1,16, chia 24 tháng.
        self.check((5e6 * 1.36 + 8e6 * 1.16) / 2, 'binh_quan_truot_gia', '2015-01', '2015-12', 5e6, '2020-01', '2020-12', 8e6)
        # Một đợt vắt qua hai năm thì mỗi tháng lấy hệ số của năm đó: 2 tháng 2010, 1 tháng 2011.
        self.check(3e6 * (2 * 1.96 + 1.65) / 3, 'binh_quan_truot_gia', '2010-11', '2011-01', 3e6)

    def test_months_paid_are_counted_by_the_machine(self):
        self.check(108, 'so_thang', '2015-01', '2019-12', '2020-01', '2023-12')
        self.check(5, 'so_thang', '2013-10', '2014-02')
        for periods in (('2015-01',), (), ('2015-01', '2014-12'), ('2015-01', '2015-06', '2015-06', '2015-09')):
            with self.assertRaises(ValueError):
                F['so_thang'](*periods)

    def test_pay_periods_that_cannot_be_averaged_are_refused(self):
        for periods in (('2015-01', '2015-12', 5e6, '2015-06', '2016-12', 6e6), ('2016-01', '2015-01', 5e6), ('2020-01', '2027-03', 5e6), ('2015-01', '2015-12'), ()):
            with self.assertRaises(ValueError):
                F['binh_quan_truot_gia'](*periods)
        with self.assertRaises(ValueError):
            F['he_so_truot_gia'](2027)
        self.assertEqual(round(evaluate('binh_quan_truot_gia("2015-01", "2015-12", 5000000)', {})), 6_800_000)

    def test_evaluate_refuses_anything_but_sums(self):
        self.assertEqual(evaluate("mat_viec(54000000, 5*12, 48) + a", {'a': 5}), 108_000_005)
        self.assertEqual(evaluate("8% * 100", {}), 8)
        for bad in ("__import__('os')", "a.b", "[1,2]", "open('x')", "2**99999", "(lambda: 1)()"):
            with self.assertRaises((ValueError, KeyError, SyntaxError)):
                evaluate(bad, {'a': 1})


if __name__ == '__main__':
    unittest.main()
