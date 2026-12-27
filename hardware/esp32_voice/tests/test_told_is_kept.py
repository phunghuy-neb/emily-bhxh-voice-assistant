"""24/12: điều người hỏi đã nói thì không được sót; sót hoặc thiếu thì hỏi lại, không kết luận chắc."""
import unittest
from dataclasses import replace

from answer_shape import clear_lead
from case_rules import case_answer, fits, follow_on
from draft_check import drafty, final_part
from number_check import strange_numbers
from tests.test_case_rules import TODAY, said
from tests.test_understanding import read
from understanding import Understood

PREGNANT = dict(gioi='nữ', sinh_con='2026-07-15', duong_thai=True, du_12_thang=True)


def months(*items):
    return [{'tu': item, 'den': item} for item in items]


def answer_of(found):
    return case_answer(found, TODAY).text


class ReadingTests(unittest.TestCase):
    def test_old_enough_said_in_any_way(self):
        for words in ('Tôi là nam, đã nghỉ việc và đủ tuổi nghỉ hưu bình thường.', 'Tôi vừa đến tuổi nghỉ hưu.', 'Tôi quá tuổi nghỉ hưu rồi.'):
            question = f'{words} Tôi đóng 10 năm, rút một lần được bao nhiêu?'
            found = read(question, chu_de='mot_lan', bai_tinh='rut_mot_lan', cau_hoi_doc_lap=question, du_kien={'gioi': 'nam', 'dong_thang': 120})
            self.assertTrue(found.facts.get('du_tuoi'), words)

    def test_not_old_enough_yet_is_not_old_enough(self):
        for words in ('Tôi chưa đủ tuổi nghỉ hưu.', 'Khi nào tôi đủ tuổi nghỉ hưu?', 'Chờ đến khi đủ tuổi nghỉ hưu thì lâu quá.', 'Tôi đủ tuổi nghỉ hưu chưa?'):
            question = f'Tôi đóng 10 năm, rút một lần được bao nhiêu? {words}'
            found = read(question, chu_de='mot_lan', bai_tinh='rut_mot_lan', cau_hoi_doc_lap=question, du_kien={'gioi': 'nam', 'dong_thang': 120})
            self.assertNotIn('du_tuoi', found.facts, words)

    def test_months_named_one_by_one_are_counted_by_the_machine(self):
        question = 'Trong 12 tháng trước khi sinh tôi chỉ đóng các tháng 10/2025, 02/2026 và 06/2026. Tôi sinh ngày 15/07/2026, có đủ không?'
        found = read(question, chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'], cau_hoi_doc_lap=question,
                     du_kien={'gioi': 'nữ', 'sinh_con': '2026-07-15', 'duong_thai': True, 'du_12_thang': True, 'thang_dong': ['2025-10', '2026-02', '2026-06']})
        self.assertEqual(found.facts['cac_dot'], months('2025-10', '2026-02', '2026-06'))
        self.assertIn('Có, bạn đủ điều kiện', answer_of(found))

    def test_months_left_out_by_the_reader_are_taken_from_the_words(self):
        question = 'Tôi sinh ngày 15/07/2026, trước đó tôi chỉ đóng các tháng 10/2025, 02/2026 và 06/2026. Có đủ điều kiện không?'
        found = read(question, chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'], cau_hoi_doc_lap=question,
                     du_kien={'gioi': 'nữ', 'sinh_con': '2026-07-15'})
        self.assertEqual(found.facts['cac_dot'], months('2025-10', '2026-02', '2026-06'))

    def test_a_separate_case_is_not_personal_business(self):
        question = 'Đồng nghiệp tôi gặp một vụ riêng, suy giảm 31%, đóng 8 năm, lương 8,4 triệu. Riêng quỹ trả bao nhiêu?'
        found = read(question, chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', nguoi='đồng nghiệp bạn', cau_hoi_doc_lap=question,
                     du_kien={'suy_giam': 31, 'dong_thang': 96, 'luong': 8400000, 'viec_rieng': True})
        self.assertNotIn('viec_rieng', found.facts)
        self.assertIn('977.400 đồng mỗi tháng', answer_of(found))

    def test_real_personal_business_is_kept(self):
        question = 'Tôi bị nạn lúc đi làm việc riêng, suy giảm 31%. Quỹ có trả không?'
        found = read(question, chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', cau_hoi_doc_lap=question, du_kien={'suy_giam': 31, 'viec_rieng': True})
        self.assertTrue(found.facts['viec_rieng'])

    def test_age_with_odd_months_is_not_lost(self):
        question = 'Chồng tôi mất, đóng 16 năm. Con tôi 17 tuổi 10 tháng có được tuất hằng tháng không?'
        for age in (17.83, '17 tuổi 10 tháng', 17):
            found = read(question, chu_de='tu_tuat', bai_tinh='tu_tuat', nguoi='chồng bạn', cau_hoi_doc_lap=question,
                         du_kien={'dong_thang': 192, 'than_nhan': [{'nguoi': 'con bạn', 'quan_he': 'con', 'tuoi': age}]})
            self.assertEqual(found.facts['than_nhan'][0]['tuoi'], 17)

    def test_exact_days_are_kept_for_deadlines(self):
        question = 'Tôi chấm dứt hợp đồng ngày 16/03/2026, nộp đủ hồ sơ thất nghiệp ngày 17/06/2026 có kịp hạn không?'
        found = read(question, chu_de='that_nghiep', bai_tinh='', cau_hoi_doc_lap=question, y_hoi=['dieu_kien'],
                     du_kien={'nghi_viec': '2026-03-16', 'nop_ho_so': '2026-06-17'})
        self.assertEqual((found.sum, found.facts['ngay_nghi_viec'], found.facts['nop_ho_so']), ('han_nop', '2026-03-16', '2026-06-17'))
        self.assertIn('16/06/2026', answer_of(found))


class RelativesReadingTests(unittest.TestCase):
    """Gemini lúc ghi đủ lúc không; điều có sẵn trong lời kể thì máy tự lấy."""
    STORY = 'Chồng tôi mất tháng 11/2026, đóng bắt buộc 16 năm. '
    ME = {'nguoi': 'bạn', 'quan_he': 'vo_chong', 'gioi': 'nữ', 'tuoi': 59}
    MOTHER = {'nguoi': 'mẹ chồng bạn', 'quan_he': 'cha_me', 'gioi': 'nữ', 'tuoi': 65, 'di_lam': True}
    CHILD = {'nguoi': 'con bạn', 'quan_he': 'con', 'tuoi': 17}

    def hear(self, question, *people, full='', y_hoi=('dieu_kien',), **more):
        full = full or self.STORY + question
        return read(self.STORY + question, chu_de='tu_tuat', bai_tinh=more.pop('bai_tinh', 'tu_tuat'), nguoi='chồng bạn', xay_ra='2026-11', y_hoi=list(y_hoi),
                    cau_hoi_doc_lap=full, du_kien={'dong_thang': 192, 'than_nhan': list(people)}, **more)

    def test_not_working_is_not_having_no_pension(self):
        found = self.hear('Tôi 59 tuổi, không đi làm. Riêng tôi có được tuất hằng tháng không?', {**self.ME, 'khong_thu_nhap': True})
        self.assertNotIn('khong_thu_nhap', found.facts['than_nhan'][0])
        self.assertTrue(answer_of(found).startswith('Có, nếu bạn không có lương hưu'), answer_of(found))
        found = self.hear('Tôi 59 tuổi, không có lương hưu hay thu nhập gì. Riêng tôi có được tuất hằng tháng không?', {**self.ME, 'khong_thu_nhap': True})
        self.assertTrue(found.facts['than_nhan'][0]['khong_thu_nhap'])

    def test_pension_left_out_is_taken_from_the_words(self):
        found = self.hear('Tôi 59 tuổi, lương hưu của tôi là 2,5 triệu/tháng. Tôi có được tuất hằng tháng không?', {**self.ME, 'co_thu_nhap': True})
        self.assertEqual(found.facts['than_nhan'][0].get('thu_nhap'), 2_500_000)
        found = self.hear('Tôi 59 tuổi. Mẹ chồng tôi 65 tuổi có lương hưu 3 triệu/tháng. Tôi có được tuất hằng tháng không?', self.ME, {**self.MOTHER, 'di_lam': False})
        self.assertNotIn('thu_nhap', found.facts['than_nhan'][0])
        self.assertEqual(found.facts['than_nhan'][1]['thu_nhap'], 3_000_000)

    def test_who_is_asked_about(self):
        for question, names in (('Giả sử lương hưu của tôi bằng đúng mức tham chiếu thì tôi còn được tuất tháng không?', ['bạn']),
                                ('Mẹ chồng tôi 65 tuổi đang đi làm. Con tôi 17 tuổi. Hai người ấy ai được hưởng tuất tháng?', ['mẹ chồng bạn', 'con bạn']),
                                ('Cộng tiền tuất tháng của tôi và con được bao nhiêu?', ['bạn', 'con bạn']),
                                ('Nhà tôi những ai được tuất tháng?', None), ('Cả nhà tôi được bao nhiêu mỗi tháng?', None)):
            self.assertEqual(self.hear(question, self.ME, self.MOTHER, self.CHILD).facts.get('hoi_ai'), names, question)

    def test_named_beside_the_facts(self):
        found = self.hear('Có ai được không?', self.ME, self.CHILD, hoi_ai=['con bạn'])
        self.assertEqual(found.facts['hoi_ai'], ['con bạn'])

    def test_relatives_are_enough_to_know_the_sum(self):
        self.assertEqual(self.hear('Con tôi 17 tuổi được bao nhiêu?', self.CHILD, bai_tinh='').sum, 'tu_tuat')

    def test_someone_raising_them_is_remembered(self):
        text = answer_of(self.hear('Con tôi 17 tuổi, có người trực tiếp nuôi dưỡng, được bao nhiêu?', {**self.CHILD, 'co_nguoi_nuoi': True}))
        self.assertNotIn('1.771.000', text)


class FollowingTests(unittest.TestCase):
    def test_months_paid_are_not_months_away(self):
        question = 'Tôi sinh ngày 15/07/2026, đang nghỉ dưỡng thai theo chỉ định và đã có hơn 12 tháng đóng bảo hiểm trước tháng 07/2025. Tôi đủ điều kiện chưa?'
        found = read(question, chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'], cau_hoi_doc_lap=question,
                     du_kien={'gioi': 'nữ', 'sinh_con': '2026-07-15', 'duong_thai': True, 'du_12_thang': True, 'nghi_truoc_sinh': 12})
        self.assertNotIn('nghi_truoc_sinh', found.facts)
        self.assertTrue(answer_of(found).startswith('Có, nếu bạn đã đóng ít nhất 3 tháng'), answer_of(found))
        question = 'Tôi đóng 9 tháng rồi nghỉ, 8 tháng sau mới sinh. Tôi đủ điều kiện chưa?'
        found = read(question, chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'], cau_hoi_doc_lap=question, du_kien={'gioi': 'nữ', 'dong_thang': 9, 'nghi_truoc_sinh': 8})
        self.assertEqual(found.facts['nghi_truoc_sinh'], 8)

    def test_paying_in_the_birth_month_is_taken_from_the_words(self):
        for words, value in (('Giả sử tôi vẫn đóng hợp lệ trong tháng sinh', 'co'), ('Tháng sinh không đóng bảo hiểm', 'khong'), ('Tôi không đóng bảo hiểm tháng sinh', 'khong'),
                             ('Tháng sinh tôi vẫn đóng bình thường', 'co')):
            question = f'{words}. Tôi sinh ngày 15/07/2026. Tôi đủ điều kiện không?'
            found = read(question, chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'], cau_hoi_doc_lap=question, du_kien={'gioi': 'nữ', 'sinh_con': '2026-07-15'})
            self.assertEqual(found.facts.get('dong_thang_sinh'), value, words)

    def test_the_day_left_out_is_taken_from_the_words(self):
        question = 'Tôi sinh ngày 15/07/2026, đóng các tháng 02/2026 và 06/2026. Tôi đủ điều kiện không?'
        found = read(question, chu_de='thai_san', bai_tinh='thai_san', cau_hoi_doc_lap=question, du_kien={'gioi': 'nữ', 'sinh_con': '2026-07'})
        self.assertEqual(found.facts['sinh_con'], '2026-07-15')
        question = 'Em xem lại biên nhận, ngày nộp đủ là 15/06/2026. Có kịp hạn không?'
        found = read(question, [('Em nghỉ việc ngày 16/03/2026, nộp hồ sơ ngày 17/06/2026, kịp hạn không?', 'Không kịp.')], chu_de='that_nghiep', bai_tinh='',
                     cau_hoi_doc_lap=question, du_kien={'nghi_viec': '2026-03', 'nop_ho_so': '2026-06'})
        self.assertEqual((found.facts['ngay_nghi_viec'], found.facts['nop_ho_so']), ('2026-03-16', '2026-06-15'))

    def test_never_paid_out_is_not_a_missing_file(self):
        from guidance import personal_note
        self.assertIsNone(personal_note('Tôi đóng 10 năm, chưa nhận BHXH một lần. Rút thì được bao nhiêu?'))
        self.assertIsNone(personal_note('Tôi chưa nhận bảo hiểm xã hội một lần, giờ rút được bao nhiêu?'))
        self.assertIsNotNone(personal_note('Tôi nộp hồ sơ hai tháng rồi mà chưa nhận được tiền'))

    def test_the_first_word_answers_the_words_really_said(self):
        # Câu viết lại mất ý "chắc bị loại", nên phải xét theo lời gốc.
        self.assertEqual(clear_lead(clear_lead('Có, bạn được 1.265.000 đồng.', 'Tôi có được hưởng không?'), 'Có lương hưu thì chắc tôi bị loại khỏi diện hưởng, đúng không?'),
                         'Không, bạn được 1.265.000 đồng.')

    def test_fund_and_company_together(self):
        question = 'Tôi suy giảm 25%, đóng 8 năm, lương đóng quỹ 8,4 triệu, lương bồi thường 10,4 triệu, không hoàn toàn lỗi tôi. Cộng tiền quỹ và mức bồi thường của công ty thì bao nhiêu? Tôi chỉ hỏi hai khoản đó.'
        found = read(question, chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', y_hoi=['tien'], cau_hoi_doc_lap=question,
                     du_kien={'suy_giam': 25, 'dong_thang': 96, 'luong': 8400000, 'luong_boi_thuong': 10400000, 'loi_mot_phan': True, 'ben_tra': 'quy'})
        self.assertNotIn('ben_tra', found.facts)
        self.assertIn('137.790.000 đồng', answer_of(found))
        question = 'Tôi suy giảm 25%, đóng 8 năm, lương 8,4 triệu. Tôi tưởng lấy một mức tính cả hai bên, đúng không? Tính lại riêng tiền quỹ giúp tôi.'
        found = read(question, chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', y_hoi=['tien'], cau_hoi_doc_lap=question, du_kien={'suy_giam': 25, 'dong_thang': 96, 'luong': 8400000})
        self.assertEqual(found.facts['ben_tra'], 'quy')
        self.assertTrue(answer_of(found).startswith('Quỹ bảo hiểm trả bạn 59.790.000 đồng'), answer_of(found))

    def test_two_earlier_people_are_compared(self):
        def file_(person, facts):
            return Understood('hoi', 'y_te', '', [], ('tien',), '2026-07', person, facts, None, 'vien_phi', facts, 'vien_phi')
        from contextlib import nullcontext
        import understanding
        from tests.test_understanding import model
        files = (file_('mẹ bạn', BillTests.MUM), replace(file_('mẹ bạn', {**BillTests.MUM, 'muc_huong': 80}), supposed=True), file_('bố bạn', BillTests.DAD))
        question = 'Trong hai lượt khám thật của bố mẹ em, quỹ trả cho ai nhiều hơn và chênh bao nhiêu?'
        found = understanding.understand(question, [('Mẹ em khám', 'Quỹ trả.')], model(chu_de='y_te', bai_tinh='', nguoi='bạn', y_hoi=['tien'], cau_hoi_doc_lap=question),
                                         lambda level: nullcontext(), TODAY, files)
        self.assertIn('2.425.000 đồng', answer_of(found))

    def test_the_same_reminder_is_said_once(self):
        text = 'Bạn được nhận một lần 25.300.000 đồng. Theo khoản 2 Điều 85 Luật Bảo hiểm xã hội số 41/2024/QH15, mức này bằng 10 lần mức tham chiếu. Gia đình nộp hồ sơ trong 90 ngày kể từ ngày mất nhé.'
        heard = ['Con bạn được 1.265.000 đồng mỗi tháng. Gia đình nộp hồ sơ trong 90 ngày kể từ ngày mất nhé.']
        self.assertNotIn('90 ngày', follow_on(text, heard))
        self.assertIn('90 ngày', follow_on(text, ['Chào bạn.']))


class DeadlineTests(unittest.TestCase):
    def ask(self, question='Tôi nộp có kịp hạn không?', **facts):
        return said('that_nghiep', 'dieu_kien', sum='han_nop', question=question, **facts)

    def test_one_day_late_and_last_day(self):
        self.assertTrue(self.ask(ngay_nghi_viec='2026-03-16', nop_ho_so='2026-06-17').startswith('Không kịp, bạn nộp trễ 1 ngày'))
        self.assertTrue(self.ask(ngay_nghi_viec='2026-03-16', nop_ho_so='2026-06-16').startswith('Kịp'))

    def test_month_without_that_day_ends_on_its_last_day(self):
        self.assertIn('28/02/2027', self.ask(ngay_nghi_viec='2026-11-30'))

    def test_without_the_leaving_day_it_asks(self):
        text = self.ask(nop_ho_so='2026-06-17')
        self.assertTrue(text.startswith('Chưa kết luận được'), text)
        self.assertIn('từ ngày 17/03/2026 trở đi', text)
        self.assertTrue(text.endswith('ngày nào?'))


class MaternityTests(unittest.TestCase):
    def test_rest_ordered_by_a_doctor_needs_three_months(self):
        text = said('thai_san', 'dieu_kien', cac_dot=months('2025-06', '2026-02', '2026-06'), **PREGNANT)
        self.assertTrue(text.startswith('Chưa'), text)
        for part in ('2 tháng', 'thiếu 1 tháng', 'khoản 3 Điều 50', 'đủ 3 tháng'):
            self.assertIn(part, text)
        self.assertNotIn('đủ 6 tháng', text)

    def test_birth_month_counts_only_when_paid(self):
        paid = months('2025-06', '2026-02', '2026-06')
        self.assertTrue(said('thai_san', 'dieu_kien', cac_dot=paid, dong_thang_sinh='co', **PREGNANT).startswith('Có, bạn đủ điều kiện'))
        early = {**PREGNANT, 'sinh_con': '2026-07-14'}
        self.assertTrue(said('thai_san', 'dieu_kien', cac_dot=paid, dong_thang_sinh='co', **early).startswith('Chưa'))

    def test_unknown_months_are_asked_with_the_right_threshold(self):
        text = said('thai_san', 'dieu_kien', dong_thang_sinh='khong', **PREGNANT)
        self.assertIn('3 tháng', text)
        self.assertIn('từ 07/2025 đến 06/2026', text)
        self.assertNotIn('6 tháng trong', text)
        self.assertTrue(text.endswith('?'))


class LumpSumTests(unittest.TestCase):
    def test_old_enough_never_waits_twelve_months(self):
        text = said('mot_lan', gioi='nam', du_tuoi=True, truoc_2014=28, tu_2014=122, luong=8_400_000)
        self.assertIn('201.600.000 đồng', text)
        self.assertNotIn('12 tháng không đóng', text)
        self.assertIn('điểm a khoản 1 Điều 70', text)

    def test_the_other_choice_is_answered_when_asked(self):
        text = said('mot_lan', gioi='nam', du_tuoi=True, truoc_2014=28, tu_2014=122, luong=8_400_000,
                    question='Rút thì được bao nhiêu, giữ lại đóng tiếp cho đủ hưu thì còn thiếu mấy tháng?')
        self.assertIn('201.600.000 đồng', text)
        self.assertIn('thiếu 30 tháng', text)

    def test_paying_once_for_the_missing_years(self):
        text = said('huu_tri', gioi='nam', du_tuoi=True, truoc_2014=28, tu_2014=122, luong=8_400_000, dong_cho_du=True, luong_dong_them=4_800_000)
        for part in ('3.120.000 đồng', '40%', '7.800.000 đồng', 'Điều 11 Nghị định số 159/2025/NĐ-CP'):
            self.assertIn(part, text)

    def test_paying_once_is_allowed_up_to_five_years(self):
        text = said('huu_tri', 'dieu_kien', person='vợ bạn', gioi='nữ', du_tuoi=True, dong_thang=176, loai_dong='tu_nguyen', dong_cho_du=True)
        for part in ('thiếu 4 tháng', 'khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP', 'tháng liền sau'):
            self.assertIn(part, text)
        self.assertTrue(said('huu_tri', 'dieu_kien', gioi='nữ', du_tuoi=True, dong_thang=100, dong_cho_du=True).startswith('Chưa'))


class DeathTests(unittest.TestCase):
    DEAD = dict(person='chồng bạn', happened='2026-11', dong_thang=192)
    WIDOW = dict(nguoi='bạn', quan_he='vo_chong', gioi='nữ', tuoi=59)

    def ask(self, question, *people, **more):
        return said('tu_tuat', 'dieu_kien', 'tuat_thang', question=question, than_nhan=list(people), **self.DEAD, **more)

    def test_income_not_told_is_a_condition(self):
        text = self.ask('Riêng tôi có được hưởng tuất hằng tháng không?', self.WIDOW)
        self.assertTrue(text.startswith('Có, nếu bạn không có lương hưu'), text)

    def test_small_pension_is_the_reason(self):
        text = self.ask('Có lương hưu thì tôi bị loại, đúng không?', {**self.WIDOW, 'thu_nhap': 2_500_000})
        self.assertIn('1.265.000 đồng', text)
        self.assertIn('2.500.000 đồng', text)
        self.assertIn('thấp hơn', text)
        self.assertNotIn('mà không có lương', text)

    def test_pension_equal_to_the_reference_level_is_too_much(self):
        text = self.ask('Lương hưu bằng đúng mức tham chiếu thì tôi còn được không?', {**self.WIDOW, 'bang_tham_chieu': True})
        self.assertTrue(text.startswith('Không'), text)

    def test_only_the_people_asked_about(self):
        child = dict(nguoi='con bạn', quan_he='con', tuoi=17)
        mother = dict(nguoi='mẹ chồng bạn', quan_he='cha_me', gioi='nữ', tuoi=65, di_lam=True)
        text = self.ask('Hai người ấy ai được hưởng tuất tháng, bao nhiêu?', {**self.WIDOW, 'thu_nhap': 2_500_000}, mother, child, hoi_ai=['mẹ chồng bạn', 'con bạn'])
        self.assertTrue(text.startswith('Con bạn được 1.265.000 đồng'), text)
        self.assertIn('Mẹ chồng bạn đang đi làm có lương nên không được', text)

    def test_earlier_relatives_stay_on_file(self):
        from understanding import filed
        first = 'Chồng tôi mất tháng 11/2026, đóng 16 năm. Con tôi 17 tuổi được bao nhiêu?'
        one = read(first, chu_de='tu_tuat', bai_tinh='tu_tuat', xay_ra='2026-11', nguoi='chồng bạn', cau_hoi_doc_lap=first,
                   du_kien={'dong_thang': 192, 'than_nhan': [{'nguoi': 'con bạn', 'quan_he': 'con', 'tuoi': 17}]})
        from unittest.mock import patch
        import understanding
        second = 'Còn tôi 59 tuổi, lương hưu 2,5 triệu. Cộng cả hai mẹ con được bao nhiêu?'
        from tests.test_understanding import model
        from contextlib import nullcontext
        two = understanding.understand(second, [(first, 'Con bạn được 1.265.000 đồng.')], model(
            chu_de='tu_tuat', bai_tinh='tu_tuat', nguoi='chồng bạn', ho_so=1, cau_hoi_doc_lap=second, y_hoi=['tien'],
            du_kien={'than_nhan': [{'nguoi': 'bạn', 'quan_he': 'vo_chong', 'gioi': 'nữ', 'tuoi': 59, 'thu_nhap': 2500000}]}),
            lambda level: nullcontext(), TODAY, filed((), one))
        self.assertEqual({item['nguoi'] for item in two.facts['than_nhan']}, {'bạn', 'con bạn'})
        self.assertIn('2.530.000 đồng', answer_of(two))


class BillTests(unittest.TestCase):
    MUM = dict(muc_huong=95, tong_hoa_don=7_400_000, trong_pham_vi=5_000_000, vien='tu_di', dieu_tri='ngoai_tru', cap_vien='chuyen_sau', tuyen_cu='tinh')
    DAD = dict(muc_huong=80, tong_hoa_don=8_200_000, trong_pham_vi=6_000_000, vien='cap_cuu')

    def test_two_people_are_compared_in_money(self):
        other = Understood('hoi', 'y_te', '', [], ('tien',), '2026-07', 'mẹ bạn', self.MUM, None, 'vien_phi')
        text = said('y_te', 'tien', person='bố bạn', happened='2026-07', other=other, sum='vien_phi',
                    question='Quỹ trả cho ai nhiều hơn và chênh bao nhiêu?', **self.DAD)
        for part in ('Bố bạn', '2.425.000 đồng', '4.800.000 đồng', '2.375.000 đồng'):
            self.assertIn(part, text)

    def test_open_result_is_never_replaced_by_a_guess(self):
        text = said('y_te', 'tien', sum='vien_phi', happened='2026-07', **{**self.MUM, 'tuyen_cu': None})
        guess = 'Quỹ trả 2.375.000 đồng. Theo khoản 4 Điều 22 Luật Bảo hiểm y tế, trường hợp này được 50% mức hưởng.'
        self.assertFalse(fits(guess, text, 'Quỹ trả bao nhiêu?', text))


class AccidentTests(unittest.TestCase):
    def test_both_sides_added_up(self):
        text = said('tai_nan_lao_dong', 'tong', 'tien', suy_giam=25, dong_thang=96, luong=8_400_000, luong_boi_thuong=10_400_000, loi_mot_phan=True, happened='2026-07',
                    question='Cộng tiền quỹ và mức bồi thường của công ty thì bao nhiêu?')
        for part in ('137.790.000 đồng', '59.790.000 đồng', '78.000.000 đồng'):
            self.assertIn(part, text)


class NumberTests(unittest.TestCase):
    def test_share_of_a_share_is_known(self):
        law = 'được quỹ thanh toán 50% mức hưởng.'
        asked = 'Thẻ mức 95%, hóa đơn 7,4 triệu đồng, trong đó 5 triệu đồng thuộc phạm vi.'
        self.assertEqual(strange_numbers('Quỹ trả 2.375.000 đồng, mẹ bạn tự trả 5.025.000 đồng.', [law, asked]), [])
        self.assertEqual(strange_numbers('Quỹ trả 2.345.000 đồng.', [law, asked]), ['2345000'])


class DraftTests(unittest.TestCase):
    LEAK = ('Câu hỏi: Em chỉ hỏi có kịp hạn không? Cần hỏi lại để xác định. Let\'s check instructions: - Câu 1: nói thẳng kết quả. '
            'Matches constraints (3 sentences, short, no bullets).Có, nếu bạn nộp trong vòng 3 tháng kể từ ngày nghỉ. Ngày chính xác bạn chấm dứt hợp đồng là ngày nào?')

    def test_leaked_notes_are_seen(self):
        self.assertTrue(drafty(self.LEAK))
        for text in ('Nhưng câu hỏi của bạn đã nêu rõ ngày nghỉ. Chờ chút, bạn có 3 tháng.', 'Theo ngữ cảnh, bạn được 5 triệu đồng.', 'Biết vậy, vợ bạn được đóng.',
                     '- Ngày nộp hồ sơ: 17/06/2026. - Hạn nộp: 3 tháng.', ' '.join(['từ'] * 130)):
            self.assertTrue(drafty(text), text)

    def test_ordinary_answers_are_not_drafts(self):
        for text in ('Chưa, bạn còn thiếu 3 tháng. Theo khoản 2 Điều 50 Luật Bảo hiểm xã hội số 41/2024/QH15, bạn cần đủ 6 tháng.',
                     'Emily check giúp bạn nhé.', 'Mẹ bạn nộp hồ sơ ở BHXH Hà Nội. Công ty Let It Go phải trả lương.'):
            self.assertFalse(drafty(text), text)

    def test_the_final_answer_is_recovered(self):
        self.assertEqual(final_part(self.LEAK), 'Có, nếu bạn nộp trong vòng 3 tháng kể từ ngày nghỉ. Ngày chính xác bạn chấm dứt hợp đồng là ngày nào?')


class LeadTests(unittest.TestCase):
    def test_yes_to_a_wrong_fear_is_dropped(self):
        self.assertEqual(clear_lead('Có, bạn được 1.265.000 đồng mỗi tháng.', 'Có lương hưu thì chắc tôi bị loại, đúng không?'), 'Không, bạn được 1.265.000 đồng mỗi tháng.')
        self.assertEqual(clear_lead('Có, bạn nộp ngày 15/06/2026 là kịp hạn.', 'Vậy vẫn trễ đúng không?'), 'Không, bạn nộp ngày 15/06/2026 là kịp hạn.')

    def test_other_leads_stay(self):
        for answer, question in (('Có, bạn được hưởng.', 'Tôi được hưởng đúng không?'), ('Có, bạn nộp trễ 1 ngày.', 'Vậy là trễ đúng không?'),
                                 ('Không, bạn vẫn được.', 'Tôi bị loại đúng không?'), ('Có, bạn được hưởng.', 'Tôi có được hưởng không?')):
            self.assertEqual(clear_lead(answer, question), answer)


if __name__ == '__main__':
    unittest.main()
