"""Các số dễ lấy nhầm kỳ, nhầm lượt."""
import unittest

import solver
from law_sums import evaluate


def answer(text, **sums):
    return {'tra_loi': text, 'phep': [{'ten': name, 'tinh': expr} for name, expr in sums.items()]}


class MonthTests(unittest.TestCase):
    def test_each_pay_month_has_its_own_deadline(self):
        for month, days in [('2026-06', 137), ('2026-07', 106)]:
            with self.subTest(month=month):
                call = f'so_ngay_cham("{month}", "2026-12-15")'
                self.assertEqual(evaluate(call, {}), days)
                self.assertEqual(evaluate(f'cham_dong(10000000, {call})', {}), 3000 * days)

    def test_no_delay_on_deadline(self):
        self.assertEqual(evaluate('so_ngay_cham("2026-06", "2026-07-31")', {}), 0)
        self.assertEqual(evaluate('so_ngay_cham("2024-01", "2024-03-01")', {}), 1)
        self.assertEqual(evaluate('so_ngay_cham("2026-12", "2027-01-30")', {}), 0)

    def test_hand_count_gets_a_calendar_call(self):
        data = answer('Tiền thêm {tien}.', tien='cham_dong(10000000, 136)')
        reasons = solver.problems(data, ['Nợ 10 triệu tháng 6/2026 đến 15/12/2026.'])
        self.assertIn('so_ngay_cham(', ' '.join(reasons))

    def test_december_retirement_before_january_pension(self):
        question = 'Tôi nghỉ việc tháng 12/2026, bắt đầu hưởng lương hưu tháng 1/2027.'
        data = answer('Nghỉ sớm {som}.', som='thang_nghi_som("nu", "2027-01", 55*12)')
        fixed = solver._put_right(data, question, question)
        self.assertEqual(solver._computed(fixed)['som'], 24)

    def test_january_retirement_is_not_shifted_back(self):
        question = 'Tôi nghỉ việc tháng 1/2027, hưởng từ tháng 2/2027.'
        data = answer('Nghỉ sớm {som}.', som="thang_nghi_som('nam', '2027-01', 60*12)")
        self.assertEqual(solver._computed(solver._put_right(data, question, question))['som'], 21)

    def test_chosen_record_is_not_another_correction(self):
        for text in ('Lấy đúng giấy đã đính chính.', 'Theo sổ đã sửa.', 'Như đã sửa, cộng lại giúp em.'):
            with self.subTest(text=text):
                self.assertFalse(solver._FIXED.search(text))
                self.assertEqual(solver._note(text), {})
                self.assertEqual(solver._still_holds([('Lương 8 triệu.', 'Được 16.000.000 đồng.')], text), [True])

    def test_amount_repeated_in_correction_stays(self):
        said = ['Lương 10 triệu, phụ cấp 8 triệu.', 'Em nhầm, lương 12 triệu, phụ cấp vẫn 8 triệu.']
        self.assertEqual(solver._replaced(said), [(10_000_000, 12_000_000)])
        self.assertEqual(solver._replaced(['Lương 8 triệu.', 'Em nhầm tuổi, lương 8 triệu, thêm 9 triệu.']), [])

    def test_two_pay_months_are_distinct(self):
        first = 'Lương tháng 6/2026 là 10 triệu.'
        second = 'Em đính chính lương tháng 7/2026 là 11 triệu.'
        self.assertEqual(solver._replaced([first, second]), [])
        # Sửa ở tháng nào cũng có thể đụng kết quả cũ, nên không giữ lời đáp trước làm chuẩn.
        self.assertEqual(solver._still_holds([(first, 'Được 20.000.000 đồng.')], second), [False])

    def test_actual_correction_expires_the_old_amount(self):
        first = 'Lương tháng 6 là 10 triệu.'
        second = 'Em đính chính, lương tháng 6 là 11 triệu.'
        self.assertTrue(solver._note(second))
        self.assertEqual(solver._replaced([first, second]), [(10_000_000, 11_000_000)])
        self.assertEqual(solver._still_holds([(first, 'Được 20.000.000 đồng.')], second), [False])

    def test_twins_grant_is_the_remainder(self):
        data = answer('Trợ cấp {tro_cap}.', tro_cap='2 * 2340000 * 2')
        settled = ['Tổng thai sản 75.220.000 đồng, tiền nghỉ sinh 65.100.000 đồng.']
        fixed = solver._with_settled_level(data, settled)
        self.assertEqual(solver._computed(fixed)['tro_cap'], 10_120_000)
        self.assertEqual(solver._with_settled_level(data, ['75.220.000 đồng.', '65.100.000 đồng.']), data)

    def test_common_opening_does_not_hide_different_totals(self):
        text = 'Được hưởng cả hai. Tổng là {tong}.'
        self.assertFalse(solver._same(answer(text, tong='75220000'), answer(text, tong='74460000')))

    def test_same_total_with_extra_steps(self):
        short = answer('Được hưởng cả hai. Tổng là {tong}.', tong='75220000')
        long = answer('Tổng là {tong}, gồm {nghi} và {tro_cap}.',
                      nghi='65100000', tro_cap='10120000', tong='nghi + tro_cap')
        self.assertTrue(solver._same(short, long))

    def test_a_record_corrected_with_new_figures_is_a_correction(self):
        for text in ('Sổ đã đính chính thành 15 năm 2 tháng.', 'Họ đã đính chính lại sổ, nghề nặng nhọc 15 năm 2 tháng.', 'Giấy đã được đính chính, sinh ngày 02/7/2026.'):
            with self.subTest(text=text):
                self.assertTrue(solver._FIXED.search(text))

    def test_a_cut_that_was_not_worked_out_is_sent_back(self):
        # Đo 25/12: bản nhẹ nói "sau khi trừ còn 50%" mà vẫn lấy đủ 60% ra 2.880.000 đồng.
        asked = 'Nam đóng bắt buộc 328 tháng ở công ty, suy giảm 63%, bình quân 4,8 triệu. Lương hưu bao nhiêu?'
        said = 'Tỷ lệ của bạn sau khi trừ còn 50%, mỗi tháng lĩnh {luong}. Theo [BHXH 66.3].'
        wrong = solver.problems(answer(said, luong="luong_huu('nam', 328, 4800000, 0)"), [asked])
        self.assertIn('thang_nghi_som', ' '.join(wrong))
        self.assertTrue(solver._CERTAIN.search(wrong[0]))
        for fine in ('Bạn không bị trừ, mỗi tháng lĩnh {luong}. Theo [BHXH 66.1.b].', 'Lương hưu {luong}, sau khi trừ bảo hiểm y tế không đổi. Theo [BHXH 66.1.b].'):
            self.assertNotIn('thang_nghi_som', ' '.join(solver.problems(answer(fine, luong="luong_huu('nam', 328, 4800000, 0)"), [asked])))

    def test_days_counted_right_by_hand_are_kept(self):
        asked = 'Công ty đóng theo tháng. Tháng 6/2026 cố tình khai thiếu, tháng 7 khai đủ mà chưa nộp. Đến hết ngày 15/12/2026 thì sao?'
        data = answer('Thêm {t6} và {t7}.', t6='cham_dong(1000000, 137)', ngay_7='106', t7='cham_dong(2500000, ngay_7)')
        fixed = solver._put_right(data, asked, asked)
        self.assertEqual([step['tinh'] for step in fixed['phep']], ['cham_dong(1000000, so_ngay_cham("2026-06", "2026-12-15"))', 'so_ngay_cham("2026-07", "2026-12-15")', 'cham_dong(2500000, ngay_7)'])
        self.assertEqual(solver._computed(fixed)['t7'], 79_500)
        # Nhẩm lệch một ngày thì vẫn phải bị trả lại.
        off = solver._put_right(answer('Thêm {t6}.', t6='cham_dong(1000000, 136)'), asked, asked)
        self.assertIn('so_ngay_cham(', ' '.join(solver.problems(off, [asked])))

    def test_a_debt_from_the_year_before(self):
        self.assertEqual(solver._late_days_told('Nợ tháng 11, tính tới 10/01/2027.'), {10: 'so_ngay_cham("2026-11", "2027-01-10")'})

    def test_a_changed_day_does_not_ban_its_digits(self):
        # Đo 25/12: đổi ngày sinh 02/7 thành 30/6 thì phép "2 * 2340000 * 2" bị trả lại vì "dùng lại số 2".
        asked = ['Sinh đôi ngày 02/7/2026, bình quân 9,3 triệu.', 'Sửa lại, sinh ngày 30/6/2026, bình quân 9 triệu.']
        for old, new in (('ngày 02/7/2026', 'ngày 30/6/2026'), ('sinh và nghỉ từ 02/7/2026', '30/6/2026'), ('ngày 2 tháng 7', 'ngày 30 tháng 6')):
            data = {**answer('Được {mot_lan}. Theo [BHXH 58.4].', mot_lan='2 * 2340000 * 2'), 'da_sua': [{'cu': old, 'moi': new}]}
            self.assertNotIn('đã sửa', ' '.join(solver.problems(data, asked)))
        data = {**answer('Được {a}. Theo [BHXH 59.1].', a='thai_san(9300000, 7, 0)'), 'da_sua': [{'cu': 'bình quân 9,3 triệu', 'moi': 'bình quân 9 triệu'}]}
        self.assertIn('đã sửa', ' '.join(solver.problems(data, asked)))

    def test_days_are_not_given_to_the_wrong_month(self):
        asked = 'Tháng 6/2026 thiếu 1 triệu, tháng 7 nợ 2,5 triệu, tính đến hết 15/12/2026.'
        swapped = solver._put_right(answer('Thêm {lai_t6} và {lai_t7}.', lai_t6='cham_dong(1000000, 106)', lai_t7='cham_dong(2500000, 137)'), asked, asked)
        self.assertIn('so_ngay_cham(', ' '.join(solver.problems(swapped, [asked])))
        unnamed = solver._put_right(answer('Thêm {a}.', a='cham_dong(1000000, 106)'), asked, asked)
        self.assertEqual(unnamed['phep'][0]['tinh'], 'cham_dong(1000000, 106)')
        alone = solver._put_right(answer('Thêm {a}.', a='cham_dong(2500000, 106)'), 'Nợ tháng 7/2026, tính đến 15/12/2026.', '')
        self.assertEqual(alone['phep'][0]['tinh'], 'cham_dong(2500000, so_ngay_cham("2026-07", "2026-12-15"))')

    def test_the_same_seven_months_do_not_hide_different_money(self):
        text = 'Sinh đôi được nghỉ 7 tháng. Tổng là {tong}.'
        self.assertFalse(solver._same(answer(text, tong='75710000'), answer(text, tong='76457500')))
        self.assertTrue(solver._same(answer(text, tong='76457500'), answer('Tổng là {tong}, gồm 7 tháng nghỉ sinh.', tong='76457500')))

    def test_the_year_of_retirement_follows_from_the_year_of_birth(self):
        # Bạn cùng nhóm hỏi 25/12: bản mạnh đáp đúng 2066 và 2064 mà bị loại vì "số chưa được tính".
        self.assertEqual(solver._retirement_years('Tôi sinh năm 2004, năm nay bắt đầu đóng.'), {2064.0, 2065.0, 2066.0, 2067.0})
        self.assertEqual(solver._retirement_years('Em là nữ, sinh ngày 10 tháng 5 năm 2004.'), {2064.0, 2065.0})
        self.assertEqual(solver._retirement_years('Bố em sinh 10/3/1970.'), solver._retirement_years('Tôi là nam sinh tháng 3/1970.'))
        self.assertEqual(solver._retirement_years('Em sinh con năm 2026.'), set())

    def test_nobody_is_taken_for_a_man_without_saying_so(self):
        # 25/12: hỏi "sinh năm 2004, bao giờ có lương hưu" mà có lượt chỉ đáp "đủ 62 tuổi, tháng 1/2067".
        asked = 'Tôi sinh năm 2004 và năm nay bắt đầu đóng bảo hiểm, đến bao giờ thì hưởng lương hưu'
        guessed = answer('Bạn sẽ được hưởng lương hưu vào tháng 1 năm 2067 khi đủ 62 tuổi. Theo [LD 169.2], tuổi nghỉ hưu của nam là 62 tuổi.')
        both = answer('Nam đủ 62 tuổi vào năm 2066, nữ đủ 60 tuổi vào năm 2064. Theo [LD 169.2], cần đóng đủ 15 năm.')
        self.assertTrue(solver._one_sex_only(guessed, asked))
        self.assertTrue(solver._one_sex_only(answer('Bạn hưởng từ {ngay}.', ngay='thang_huong_huu("2004-01", "nam", 0)'), asked))
        self.assertFalse(solver._one_sex_only(both, asked))
        self.assertFalse(solver._one_sex_only(guessed, asked + '. Tôi là nam.'))
        self.assertFalse(solver._one_sex_only(answer('Bạn đủ 60 tuổi thì có lương hưu.'), 'Em sinh con năm ngoái, em sinh năm 2004 thì bao giờ có lương hưu?'))
        # Không bàn tuổi hưu thì không bắt: tuổi của con, của bố mẹ, tuổi chính người hỏi kể.
        self.assertFalse(solver._one_sex_only(answer('Con dưới 18 tuổi được tuất hằng tháng.'), 'Người mất để lại con 10 tuổi thì sao?'))
        self.assertFalse(solver._one_sex_only(answer('Bạn 55 tuổi, đang hưởng lương hưu thì thẻ trả 95%.'), 'Tôi 55 tuổi, có lương hưu, thẻ trả mấy phần trăm?'))

    def test_a_sick_day_is_paid_on_last_months_salary_not_the_average(self):
        # Đo 25/12: bản nhẹ lấy bình quân thai sản 9,3 triệu tính tiền con ốm, đáp 76.382.500 thay vì 76.457.500.
        talk = 'Lương 8.100.000 đồng rồi 9.900.000 đồng. Bình quân 6 tháng trước khi nghỉ là 9.300.000 đồng. Con ốm 4 ngày.'
        asker = {8_100_000.0, 9_900_000.0, 4.0}
        wrong = lambda sum_: [item for item in solver._misused(answer('Được {a}.', a=sum_), talk, asker) if 'liền trước' in item]
        self.assertTrue(wrong('con_om(9300000, 4)'))
        self.assertTrue(wrong('om_dau(9300000, 4, 100, 0, 0, 0)'))
        self.assertFalse(wrong('con_om(9900000, 4)'))
        self.assertFalse(wrong('con_om(9300000 + 600000, 4)'))

    def test_a_dropped_zero_in_the_salary_is_caught(self):
        # Đo 25/12: lương 15 triệu mà gõ tru_bhyt(1500000, ...), đáp bị trừ 1.372.500 thay vì 1.575.000.
        talk, asker = 'lương 15 triệu thì mỗi tháng bị trừ bao nhiêu', {15.0, 15_000_000.0}
        wrong = lambda **sums: [item for item in solver._misused(answer('Bị trừ {a}.', **sums), talk, asker) if 'số 0' in item]
        self.assertTrue(wrong(a='tru_bhyt(1500000, 2530000)'))
        self.assertTrue(wrong(a='tru_bhxh(150000000, 2530000)'))
        self.assertFalse(wrong(a='tru_bhyt(15000000, 2530000)'))
        self.assertFalse(wrong(a='1500000 * 3'))

    def test_five_years_from_2020_to_2025_is_sixty_months(self):
        asked = 'em đóng 5 năm từ 2020 đến 2025, lương 6 triệu, rút một lần được bao nhiêu'
        wrong = lambda sum_, asked: [item for item in solver._lost_facts(answer('Được {a}.', a=sum_), asked, asked) if '60 tháng' in item]
        self.assertTrue(wrong('rut_mot_lan(0, 72, 6000000)', asked))
        self.assertFalse(wrong('rut_mot_lan(0, 60, 6000000)', asked))
        self.assertFalse(wrong('rut_mot_lan(0, 72, 6000000)', 'em đóng từ 2020 đến 2025, rút một lần được bao nhiêu'))
        self.assertFalse(wrong('rut_mot_lan(0, 72, 6000000)', 'em đóng 5 năm từ 2020 đến 2025 rồi đóng thêm 12 tháng nữa, rút được bao nhiêu'))

    def test_a_pension_rate_cut_by_hand_goes_back_to_the_function(self):
        # Đo 25/12: bản nhẹ gọi ty_le_huu ra 60 rồi tự nhân 0,51, né được khâu soát mức sàn 2.530.000.
        talk, asker = 'Tôi là nam, bình quân 4,8 triệu, đóng 27 năm 4 tháng, lương hưu bao nhiêu', {4_800_000.0, 328.0}
        wrong = lambda **sums: [item for item in solver._misused(answer('Lương hưu hằng tháng là {huu}.', **sums), talk, asker) if 'luong_huu(' in item]
        self.assertTrue(wrong(goc='ty_le_huu("nam", 328, 0)', huu='4800000 * 0.51'))
        self.assertFalse(wrong(goc='ty_le_huu("nam", 328, 57)', huu='4800000 * 0.51'))
        self.assertFalse(wrong(huu='luong_huu("nam", 328, 4800000, 57)'))

    def test_a_calendar_year_is_said_as_a_year(self):
        for text, plain in (('nam là 2066 năm (62 tuổi)', 'nam là năm 2066 (62 tuổi)'), ('Năm 2066 năm bạn đủ tuổi', 'Năm 2066 bạn đủ tuổi'), ('đến 2041 năm bạn đủ 15 năm', 'đến năm 2041 bạn đủ 15 năm'),
                            ('đóng 20 năm', 'đóng 20 năm'), ('tháng 5 năm 2026', 'tháng 5 năm 2026')):
            self.assertEqual(solver._plain_years(text), plain)
