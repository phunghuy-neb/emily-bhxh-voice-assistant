"""Cách nói đã chốt 23/12: kết quả trước, vì sao kèm căn cứ, phải làm gì; không hỏi "muốn biết thêm gì không"."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adaptive_prompt import reader_wording
from adaptive_rag import AdaptiveRAG, drop_fact_label, in_shape, one_paragraph, right_basis, with_basis
from adaptive_prompt import reader_wording
from answer_flow import CLOSE, offer_reply, wrap_answerer
from answer_shape import drop_offer, result_first
from conversation_memory import ConversationMemory

LUAT = 'khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15'
BHXH = 'khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15'


class ResultFirstTests(unittest.TestCase):
    def test_result_leads_and_the_basis_stays_with_it(self):
        self.assertEqual(
            result_first(f'Theo {LUAT}, bạn bị sa thải vẫn được hưởng trợ cấp. Bạn nhớ nộp hồ sơ trong 3 tháng.'),
            f'Bạn bị sa thải vẫn được hưởng trợ cấp, theo {LUAT}. Bạn nhớ nộp hồ sơ trong 3 tháng.')
        self.assertEqual(result_first(f'Theo {BHXH}, tỷ lệ lương hưu là 59%.'), f'Tỷ lệ lương hưu là 59%, theo {BHXH}.')

    def test_the_basis_is_not_given_to_a_sentence_of_another_article(self):
        said = result_first(f'Theo {BHXH}, tỷ lệ lương hưu là 59%. Bạn đủ tuổi nghỉ hưu vào tháng 5/2030.')
        self.assertEqual(said, f'Tỷ lệ lương hưu là 59%, theo {BHXH}. Bạn đủ tuổi nghỉ hưu vào tháng 5/2030.')

    def test_a_long_result_gets_the_basis_in_its_own_sentence(self):
        result = 'bạn đóng 28 năm và nghỉ hưu đúng tuổi thì mỗi tháng nhận 5.900.000 đồng, tức là 59% của mức bình quân tiền lương làm căn cứ đóng'
        self.assertEqual(result_first(f'Theo {BHXH}, {result}.'), f'B{result[1:]}. Căn cứ là {BHXH}.')

    def test_answers_already_in_shape_are_untouched(self):
        for said in (f'Có, bạn vẫn được hưởng trợ cấp. Theo {LUAT}, người bị sa thải vẫn được hưởng.',
                     'Bạn là nam hay nữ?', f'Theo {BHXH}.', 'Theo quy định thì có.', 'Mình chỉ hỗ trợ các câu hỏi về bảo hiểm xã hội thôi.'):
            with self.subTest(said=said):
                self.assertEqual(result_first(said), said)

    def test_law_title_with_a_comma(self):
        law = 'khoản 2 Điều 49 Luật An toàn, vệ sinh lao động số 84/2015/QH13'
        self.assertEqual(result_first(f'Theo {law}, bạn được trợ cấp hằng tháng.'), f'Bạn được trợ cấp hằng tháng, theo {law}.')

    def test_two_articles_of_one_law(self):
        self.assertEqual(result_first('Theo khoản 3 và khoản 5 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15, mỗi ngày bạn được 275.000 đồng.'),
                         'Mỗi ngày bạn được 275.000 đồng, theo khoản 3 và khoản 5 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15.')


class DropOfferTests(unittest.TestCase):
    def test_empty_offers_are_removed_wherever_they_stand(self):
        for offer in ('Bạn có muốn biết thêm gì không?', 'Bạn có muốn biết thêm về cách tính lương hưu không?',
                      'Bạn có muốn mình hướng dẫn thủ tục không?', 'Bạn có cần biết thêm thông tin gì không ạ?',
                      'Bạn có muốn tìm hiểu thêm về mức đóng không?', 'Bạn có muốn biết mức hưởng không?'):
            with self.subTest(offer=offer):
                self.assertEqual(drop_offer(f'Bạn được 59%. {offer}'), 'Bạn được 59%.')

    def test_questions_about_missing_facts_stay(self):
        for asked in ('Bạn đã đóng được bao nhiêu tháng?', 'Bạn là nam hay nữ?', 'Vợ bạn sinh thường hay sinh mổ?',
                      'Bạn muốn rút một lần hay chờ lương hưu?'):
            with self.subTest(asked=asked):
                self.assertEqual(drop_offer(f'Có thể được, nếu đủ thời gian đóng. {asked}'), f'Có thể được, nếu đủ thời gian đóng. {asked}')

    def test_an_answer_that_is_only_an_offer_is_kept(self):
        self.assertEqual(drop_offer('Bạn muốn biết thêm điều gì ạ?'), 'Bạn muốn biết thêm điều gì ạ?')


class GuardsOnTheNewShapeTests(unittest.TestCase):
    """Các lớp bảo đảm trước đây đọc căn cứ ở câu đầu; nay căn cứ nằm ở câu thứ hai."""
    RATE = 'Theo điểm b khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, lao động nam đóng 20 năm được 45%. Như vậy, đóng 28 năm thì tỷ lệ lương hưu là 61%.'

    def test_wrong_article_beside_the_right_rate_is_replaced(self):
        said = 'Bạn được 61%. Theo khoản 2 Điều 70 Luật Bảo hiểm xã hội số 41/2024/QH15, mức này dành cho nam đóng 28 năm.'
        self.assertEqual(right_basis(said, [self.RATE]),
                         'Bạn được 61%. Theo điểm b khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, mức này dành cho nam đóng 28 năm.')

    def test_basis_left_out_is_put_back(self):
        # k3_34, j1_45 23/12: dữ kiện có điều luật mà lời đáp chỉ nói "theo quy định" hoặc không nói gì.
        law = 'điểm b khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15'
        for said, expected in (
                ('Bạn được 61%. Mỗi năm đóng thêm được cộng 2%.', f'Bạn được 61%. Theo {law}, mỗi năm đóng thêm được cộng 2%.'),
                ('Bạn được 61%. Theo quy định, nam đóng 20 năm được 45%.', f'Bạn được 61%. Theo {law}, nam đóng 20 năm được 45%.'),
                ('Bạn được 61%. Lương của bạn bao nhiêu?', f'Bạn được 61%, theo {law}. Lương của bạn bao nhiêu?'),
                ('Bạn được 61%.', f'Bạn được 61%, theo {law}.')):
            with self.subTest(said=said):
                self.assertEqual(with_basis(said, [self.RATE]), expected)
        other = 'Bạn mang sổ bảo hiểm đến trung tâm dịch vụ việc làm.'
        self.assertEqual(with_basis(other, [self.RATE]), other)
        self.assertEqual(with_basis('Bạn là nam hay nữ?', [self.RATE]), 'Bạn là nam hay nữ?')
        self.assertEqual(with_basis('Bạn được 61%.', []), 'Bạn được 61%.')

    def test_yes_is_only_for_yes_or_no_questions(self):
        said = 'Có, bạn được trả ít nhất 300% lương.'
        self.assertEqual(in_shape(said, 'làm thêm ngày lễ được trả bao nhiêu phần trăm lương'), 'Bạn được trả ít nhất 300% lương.')
        for asked in ('làm ngày lễ có được thêm tiền không', 'được 300% đúng chưa', 'thuốc ngoài danh mục em phải trả hết à', ''):
            with self.subTest(asked=asked):
                self.assertEqual(in_shape(said, asked), said)
        self.assertEqual(in_shape('Có, nếu bạn đóng đủ 12 tháng.', 'được bao nhiêu'), 'Có, nếu bạn đóng đủ 12 tháng.')

    def test_question_ends_with_a_question_mark(self):
        self.assertEqual(in_shape('Bạn được 61%. Bạn đã nộp đủ hồ sơ chưa.', ''), 'Bạn được 61%. Bạn đã nộp đủ hồ sơ chưa?')
        self.assertEqual(in_shape('Bạn được 61%. Bạn đủ tuổi nhưng đóng chưa đủ.', ''), 'Bạn được 61%. Bạn đủ tuổi nhưng đóng chưa đủ.')

    def test_questions_without_a_mark_or_a_verdict_word(self):
        for asked in ('Bạn làm ở khu vực nhà nước hay tư nhân', 'Bạn nghỉ hưu ở độ tuổi nào vậy', 'Bạn đã đóng được bao nhiêu năm'):
            with self.subTest(asked=asked):
                self.assertEqual(in_shape(f'Bạn được 61%. {asked}.', ''), f'Bạn được 61%. {asked}?')
        for said in ('Bạn nộp trực tiếp hay qua mạng đều được', 'Bạn nên đóng tiếp cho đủ năm nào hay năm đó'):
            with self.subTest(said=said):
                self.assertEqual(in_shape(f'Bạn được 61%. {said}.', ''), f'Bạn được 61%. {said}.')

    def test_role_label_is_not_spoken(self):
        self.assertEqual(reader_wording('[Assistant] Chưa, bạn chưa đủ tuổi.'), 'Chưa, bạn chưa đủ tuổi.')

    def test_name_of_the_fact_section_before_a_law(self):
        self.assertEqual(drop_fact_label('Bạn được 45%. Theo mục dữ kiện tính sẵn theo luật của Luật Bảo hiểm xã hội số 41/2024/QH15, đó là mức của bạn.'),
                         'Bạn được 45%. Theo Luật Bảo hiểm xã hội số 41/2024/QH15, đó là mức của bạn.')

    def test_right_article_stays(self):
        said = 'Bạn được 61%. Theo điểm b khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, nam đóng đủ 20 năm được 45%, mỗi năm thêm 2%.'
        self.assertEqual(right_basis(said, [self.RATE]), said)


class LongConversationTests(unittest.TestCase):
    """Lỗi đọc thấy khi hỏi thật tám cuộc trò chuyện dài sáng 23/12."""
    PENSION_AGE = 'Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, tuổi nghỉ hưu tăng dần. Như vậy, lao động nữ 56 tuổi chưa đủ tuổi nghỉ hưu.'
    RATE = 'Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, mức khởi đầu là 45%. Như vậy, lao động nữ đóng 22 năm thì tỷ lệ lương hưu là 59%.'


    def test_a_line_break_without_a_full_stop_still_ends_the_sentence(self):
        self.assertEqual(one_paragraph('75%\nTheo khoản 2 Điều 45, mức hưởng là 75%.'), '75%. Theo khoản 2 Điều 45, mức hưởng là 75%.')
        self.assertEqual(one_paragraph('Bạn được\n59% lương.\n\nTheo Điều 66, vậy.'), 'Bạn được 59% lương. Theo Điều 66, vậy.')


    def test_also_under_the_same_law_is_moved_too(self):
        self.assertEqual(result_first(f'Cũng theo {LUAT}, bạn được 4 tháng. Bạn nhớ nộp hồ sơ.'), f'Bạn được 4 tháng, cũng theo {LUAT}. Bạn nhớ nộp hồ sơ.')


class SettledByCodeTests(unittest.TestCase):
    """Hai lần hỏi thật ra hai kết luận khác nhau (23/12): kết luận lấy từ dữ kiện đã tính."""
    def setUp(self):
        self.engine = AdaptiveRAG(None, None, None, None, None, None)
        self.engine.today = lambda: date(2026, 12, 23)


    def test_ten_hard_years_do_not_allow_an_early_pension(self):
        ten = ' '.join(self.engine._facts('tôi nam 56 tuổi làm nghề nặng nhọc 10 năm, đóng 19 năm thì nghỉ hưu được chưa'))
        self.assertNotIn('sớm nhất', ten)
        self.assertIn('chưa đủ tuổi nghỉ hưu', ten)
        self.assertIn('phải có từ đủ 15 năm làm nghề nặng nhọc', ten)
        sixteen = ' '.join(self.engine._facts('tôi nam 56 tuổi làm nghề nặng nhọc 16 năm, đóng 19 năm thì nghỉ hưu được chưa'))
        self.assertIn('sớm nhất', sixteen)
        # Chỉ nói số năm đóng thì vẫn nêu trường hợp đủ 15 năm làm nghề, như trước.
        self.assertIn('sớm nhất', ' '.join(self.engine._facts('tôi nam 56 tuổi làm nghề nặng nhọc, đóng 19 năm thì nghỉ hưu được chưa')))


    def test_this_money_means_the_allowance_just_discussed(self):
        from people import with_known
        said = ['tôi nghỉ việc có được trợ cấp thất nghiệp không', 'tôi đóng bảo hiểm thất nghiệp 30 tháng', '10 triệu']
        full = with_known('bị sa thải thì có mất khoản này không', said)
        self.assertIn('có mất trợ cấp thất nghiệp không', full)
        self.assertIn('30 tháng', full)
        self.assertNotIn('10 triệu', full)
        self.assertIsNone(with_known('mức đó tính thế nào', said))


    def test_two_possible_years_come_with_the_months(self):
        # K04 23/12: Gemini tự nói "sinh tháng 1 đến tháng 6" cho năm 2027, đúng ra là tới tháng 8.
        fact = ' '.join(self.engine._facts('tôi là nữ sinh năm 1975 làm nghề nặng nhọc 16 năm thì sớm nhất năm nào được về hưu'))
        self.assertIn('Sinh từ tháng 1 đến tháng 8/1975 thì vào năm 2027. Sinh từ tháng 9/1975 thì vào năm 2028.', fact)
        fact = ' '.join(self.engine._facts('nam sinh năm 1966 khi nào nghỉ hưu'))
        self.assertIn('Sinh từ tháng 1 đến tháng 3/1966 thì vào năm 2027.', fact)
        self.assertNotIn('Sinh từ tháng', ' '.join(self.engine._facts('nữ sinh năm 2004 nghỉ hưu năm nào')))


    def told(self, question):
        return ' '.join(self.engine._facts(question))


    def test_a_child_turning_six_before_school_keeps_the_card_until_september(self):
        self.assertIn('thẻ của cháu dùng được đến hết ngày 30 tháng 9 năm đó', self.told('Con tôi sắp tròn 6 tuổi vào tháng 4, thẻ bảo hiểm y tế của cháu dùng được tới khi nào?'))
        self.assertIn('đến ngày cháu đủ 72 tháng tuổi', self.told('con tôi tròn 6 tuổi vào tháng 11 thì thẻ bảo hiểm y tế dùng đến khi nào'))
        self.assertIn('30 tháng 9', self.told('thẻ bảo hiểm y tế của trẻ em dưới 6 tuổi có giá trị đến khi nào'))
        self.assertNotIn('72 tháng', self.told('con tôi 6 tuổi bị ốm, đi khám bảo hiểm y tế được trả bao nhiêu'))

    def test_going_back_to_work_early_after_birth(self):
        said = self.told('Sinh xong 3 tháng tôi muốn đi làm sớm, vừa nhận lương vừa nhận thai sản có được không?')
        self.assertIn('3 tháng thì chưa được đi làm sớm', said)
        self.assertIn('vừa có tiền lương vừa vẫn hưởng trợ cấp thai sản', said)
        self.assertIn('sinh được 5 tháng thì được đi làm sớm', self.told('sinh con được 5 tháng em đi làm lại sớm thì có được nhận cả lương lẫn thai sản không'))

    def test_app_drivers(self):
        said = self.told('Tôi chạy Grab thì có thuộc diện bắt buộc đóng bảo hiểm xã hội không?')
        self.assertIn('không có hợp đồng lao động thì không thuộc diện bắt buộc', said)
        self.assertIn('khoản 1 Điều 2', said)
        self.assertIn('không có hợp đồng lao động', self.told('em làm shipper có phải đóng bảo hiểm xã hội bắt buộc không'))


    def test_an_unknown_article_is_never_read_out(self):
        self.assertEqual(reader_wording('Theo khoản 2 Điều khoản chưa xác định Luật An toàn, vệ sinh lao động số 84/2015/QH13, công ty phải trả.'),
                         'Theo Luật An toàn, vệ sinh lao động số 84/2015/QH13, công ty phải trả.')
        self.assertEqual(reader_wording('Cơ quan chưa xác định được mức suy giảm.'), 'Cơ quan chưa xác định được mức suy giảm.')


    def test_filing_late_loses_this_time_only(self):
        for question in ('nộp hồ sơ hưởng trợ cấp thất nghiệp trễ hạn thì sao', 'hồ sơ trợ cấp thất nghiệp nộp muộn có được không',
                         'quá hạn nộp hồ sơ trợ cấp thất nghiệp thì có được giải quyết không'):
            with self.subTest(question):
                fact = ' '.join(self.engine._facts(question))
                self.assertIn('nộp trễ hạn thì không được hưởng trợ cấp thất nghiệp lần này', fact)
                self.assertIn('khoản 1 Điều 35', fact)
        self.assertNotIn('nộp trễ hạn', ' '.join(self.engine._facts('công ty nộp bảo hiểm thất nghiệp muộn 2 tháng, tôi đóng 30 tháng được mấy tháng trợ cấp')))


    def test_pension_money_without_a_wage_still_gives_the_rate(self):
        facts = self.engine._facts('bố tôi là nam, 61 tuổi, đóng 19 năm. Về lương hưu, bố tôi được bao nhiêu tiền')
        self.assertTrue(any('tỷ lệ lương hưu là 44%' in fact and 'cần biết mức bình quân tiền lương' in fact for fact in facts))
        self.assertFalse(any('tỷ lệ lương hưu là' in fact for fact in self.engine._facts('đóng 19 năm rồi, giờ mỗi tháng đóng bao nhiêu tiền để có lương hưu')))

    def test_dismissed_with_enough_months_is_told_plainly(self):
        fact = ' '.join(self.engine._facts('tôi bị sa thải, đóng thất nghiệp 4 năm, có được trợ cấp không'))
        self.assertIn('Như vậy, người bị sa thải vẫn được hưởng trợ cấp thất nghiệp.', fact)
        fact = ' '.join(self.engine._facts('bị sa thải thì có được trợ cấp thất nghiệp không'))
        self.assertIn('nếu đủ thời gian đóng và nộp hồ sơ trong 03 tháng', fact)


class AfterTheAnswerTests(unittest.TestCase):
    def test_short_words_after_a_finished_answer_close_politely(self):
        for word in ('không', 'thôi cảm ơn', 'vâng', 'ok', 'đủ rồi'):
            with self.subTest(word=word):
                self.assertEqual(offer_reply(word, 'Bạn được 59%. Bạn nhớ nộp hồ sơ trong 3 tháng.'), (CLOSE, None))

    def test_short_words_answering_a_question_are_real_answers(self):
        self.assertEqual(offer_reply('không', 'Có thể được. Bạn có làm nghề nặng nhọc không?'), (None, None))

    def test_question_that_asks_for_no_fact_is_dropped(self):
        for extra in ('Bạn đã chuẩn bị đủ giấy tờ cần thiết chưa?', 'Bạn đã xác định được địa điểm nộp hồ sơ chưa?', 'Bạn có muốn yêu cầu công ty nhận lại làm việc không?'):
            self.assertEqual(drop_offer('Bạn nộp cho cơ quan bảo hiểm xã hội. ' + extra), 'Bạn nộp cho cơ quan bảo hiểm xã hội.')
        kept = 'Bạn được nghỉ 6 tháng. Bạn đã đóng đủ 6 tháng chưa?'
        self.assertEqual(drop_offer(kept), kept)


if __name__ == '__main__':
    unittest.main()
