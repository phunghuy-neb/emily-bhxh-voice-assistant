"""Nhớ trọn cuộc trò chuyện theo từng người (23/12: hỏi mẹ mà trả lời về bố, câu thứ năm quên người hỏi là nam)."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adaptive_rag import AdaptiveRAG
from people import document_reply, people, said_in_full, short_reply, told_only, with_known


class PeopleTests(unittest.TestCase):
    def test_each_person_keeps_their_own_numbers(self):
        known = people(['bố tôi 61 tuổi đóng 19 năm đã được nghỉ hưu chưa', 'mẹ tôi 56 tuổi đóng 22 năm thì sao'])
        self.assertEqual((known['bố']['tuoi'], known['bố']['dong']), ('61 tuổi', '19 năm'))
        self.assertEqual((known['mẹ']['tuoi'], known['mẹ']['dong']), ('56 tuổi', '22 năm'))
        self.assertEqual((known['bố']['gioi'], known['mẹ']['gioi']), ('nam', 'nữ'))
        self.assertNotIn('dong', known.get('tôi', {}))

    def test_later_words_replace_earlier_ones_but_a_supposition_does_not(self):
        self.assertEqual(people(['tôi đóng 18 năm', 'à nhầm, tôi đóng 20 năm'])['tôi']['dong'], '20 năm')
        self.assertEqual(people(['tôi đóng 18 năm', 'nếu tôi đóng 25 năm thì sao'])['tôi']['dong'], '18 năm')
        self.assertEqual(people(['tôi đóng 18 năm', 'đóng thêm 2 năm nữa thì sao'])['tôi']['dong'], '18 năm')

    def test_a_spouse_tells_the_askers_sex(self):
        self.assertEqual(people(['vợ tôi sinh đôi'])['tôi']['gioi'], 'nam')
        self.assertEqual(people(['chồng em đóng 5 năm'])['tôi']['gioi'], 'nữ')
        self.assertNotIn('gioi', people(['tôi đóng 5 năm'])['tôi'])

    def test_a_pronoun_means_the_last_relative_of_that_sex(self):
        known = people(['vợ tôi đóng 5 năm, sinh đôi thì được nghỉ mấy tháng', 'cô ấy lương 9 triệu thì nhận được bao nhiêu tiền'])
        self.assertEqual(known['vợ']['luong'], 'lương 9 triệu')
        self.assertNotIn('luong', known['tôi'])


class WithKnownTests(unittest.TestCase):
    def test_facts_from_the_first_turn_reach_the_fifth(self):
        told = ['tôi là nam, đóng 18 năm, lương bình quân 10 triệu', 'vợ tôi sinh mổ thì tôi được nghỉ mấy ngày',
                'tôi ốm nghỉ 5 ngày thì được hưởng bao nhiêu phần trăm', 'hộ gia đình tôi mua bảo hiểm y tế người thứ hai đóng bao nhiêu']
        said = with_known('quay lại chuyện của tôi, đủ tuổi thì lương hưu được bao nhiêu', told)
        for part in ('nam', '18 năm', 'bình quân 10 triệu', 'lương hưu'):
            self.assertIn(part, said)

    def test_only_what_the_topic_needs_is_added(self):
        told = ['tôi là nam, đóng 18 năm, lương bình quân 10 triệu']
        self.assertIsNone(with_known('hộ gia đình tôi mua bảo hiểm y tế người thứ hai đóng bao nhiêu', told))
        self.assertIsNone(with_known('Emily là ai', told))

    def test_the_other_parent_is_not_given_the_first_ones_years(self):
        told = ['bố tôi 61 tuổi đóng 19 năm đã được nghỉ hưu chưa', 'mẹ tôi 56 tuổi đóng 22 năm thì sao', 'bố tôi về hưu được bao nhiêu phần trăm']
        said = with_known('còn mẹ tôi', told)
        self.assertIn('22 năm', said)
        self.assertIn('mẹ', said)
        self.assertIn('phần trăm', said)
        self.assertNotIn('19 năm', said)
        said = with_known('mẹ tôi 56 tuổi đóng 22 năm thì sao', told[:1])
        self.assertIn('nghỉ hưu chưa', said)
        self.assertNotRegex(said, r'\bbố\b|61 tuổi|19 năm')

    def test_the_husband_of_a_mother_of_twins(self):
        said = with_known('còn tôi thì được nghỉ mấy ngày', ['vợ tôi đóng 5 năm, sinh đôi thì được nghỉ mấy tháng'])
        self.assertRegex(said, r'(?:chồng|vợ).*sinh đôi')
        self.assertIn('mấy ngày', said)

    def test_a_new_number_keeps_the_condition_being_discussed(self):
        told = ['tôi đóng 31 năm, bệnh dài ngày nghỉ hết 60 ngày vẫn phải điều trị thì được bao nhiêu phần trăm',
                'thế đóng 20 năm thì sao', 'thông tư số mấy vậy']
        said = with_known('lương 12 triệu thì mỗi ngày được bao nhiêu tiền', told)
        for part in ('bệnh dài ngày', '20 năm', '12 triệu', 'mỗi ngày'):
            self.assertIn(part, said)
        self.assertNotIn('31 năm', said)

    def test_a_general_question_does_not_take_personal_facts(self):
        told = ['tôi là nam, đóng 18 năm, 45 tuổi thì bao giờ được nghỉ hưu']
        for general in ('người lao động đóng 30 năm thì lương hưu bao nhiêu phần trăm', 'tuổi nghỉ hưu của lao động nữ là bao nhiêu',
                        'công ty không chốt sổ thì phải làm sao', 'nữ thì sao', 'điều kiện hưởng lương hưu là gì',
                        'hồ sơ hưởng lương hưu gồm những gì', 'Emily là ai', 'bảo hiểm tự nguyện có những chế độ nào'):
            with self.subTest(general=general):
                self.assertIsNone(with_known(general, told))

    def test_one_child_instead_of_twins(self):
        told = ['vợ tôi đóng 5 năm, sinh đôi thì được nghỉ mấy tháng', 'cô ấy lương 9 triệu thì nhận được bao nhiêu tiền']
        said = with_known('thế nếu chỉ sinh một con thì sao', told)
        for part in ('vợ', 'sinh 1 con', 'lương 9 triệu', 'bao nhiêu tiền'):
            self.assertIn(part, said)
        self.assertNotIn('sinh đôi', said)

    def test_a_question_that_leans_on_the_topic_names_it(self):
        told = ['tôi nghỉ việc, đóng 40 tháng thất nghiệp, lương 10 triệu được mấy tháng']
        for question in ('mỗi tháng được bao nhiêu tiền', 'vợ tôi đóng 20 tháng thì được mấy tháng', 'bị sa thải thì sao'):
            with self.subTest(question=question):
                self.assertIn('thất nghiệp', with_known(question, told))
        self.assertNotIn('40 tháng', with_known('vợ tôi đóng 20 tháng thì được mấy tháng', told))
        self.assertNotIn('nghỉ việc', with_known('bị sa thải thì sao', told))

    def test_years_of_social_insurance_are_not_unemployment_months(self):
        told = ['tôi là nữ, đóng 25 năm, sinh năm 1972 thì bao giờ nghỉ hưu']
        self.assertNotIn('25 năm', with_known('tôi có được trợ cấp thất nghiệp không', told) or '')

    def test_a_salary_alone_asks_for_the_money(self):
        said = with_known('lương bình quân 8 triệu thì sao', ['tôi là nữ, đóng 25 năm, sinh năm 1972 thì bao giờ nghỉ hưu'])
        for part in ('nữ', '25 năm', '8 triệu', 'lương hưu', 'bao nhiêu tiền'):
            self.assertIn(part, said)
        self.assertNotIn('bao giờ', said)

    def test_small_talk_and_pointing_words_are_left_alone(self):
        told = ['tôi là nữ, đóng 25 năm, sinh năm 1972 thì bao giờ nghỉ hưu']
        for question in ('cảm ơn em', 'tôi hiểu rồi', 'thế bố đang hưởng lương hưu mất thì gia đình có được khoản này không', 'mức đó tính thế nào'):
            with self.subTest(question=question):
                self.assertIsNone(with_known(question, told))

    def test_the_rebuilt_question_reads_cleanly(self):
        self.assertNotRegex(with_known('thế chồng tôi đóng 25 năm', ['tôi là nữ, đóng 20 năm, sinh năm 1972 thì bao giờ nghỉ hưu']), r'là thì|, ,|cô ấy')


class ShortReplyTests(unittest.TestCase):
    def test_a_number_answers_what_emily_just_asked(self):
        asked = 'Bạn có thể được hưởng. Bạn đã đóng bảo hiểm thất nghiệp được bao nhiêu tháng?'
        said = short_reply('30 tháng', 'tôi nghỉ việc có được trợ cấp thất nghiệp không', asked)
        self.assertIn('trợ cấp thất nghiệp', said)
        self.assertIn('đóng bảo hiểm thất nghiệp 30 tháng', said)
        said = short_reply('dạ được 22 năm rồi', 'mẹ tôi 56 tuổi đã được nghỉ hưu chưa', 'Mẹ bạn đã đóng bảo hiểm xã hội được bao nhiêu năm?')
        self.assertIn('đóng bảo hiểm xã hội 22 năm', said)
        said = short_reply('8 triệu', 'tôi đóng 30 tháng được bao nhiêu tiền thất nghiệp', 'Lương bình quân 6 tháng cuối của bạn là bao nhiêu?')
        self.assertRegex(said, r'lương bình quân[^.]* 8 triệu')
        self.assertIn('nữ', short_reply('nữ', 'tôi đóng 20 năm được bao nhiêu phần trăm', 'Bạn là nam hay nữ?'))
        self.assertIn('58 tuổi', short_reply('58 tuổi', 'tôi đóng 20 năm được nghỉ hưu chưa', 'Bạn năm nay bao nhiêu tuổi?'))

    def test_a_new_question_is_not_a_reply(self):
        self.assertIsNone(short_reply('30 tháng thì được mấy tháng trợ cấp', 'tôi nghỉ việc có được trợ cấp không', 'Bạn đã đóng được bao nhiêu tháng?'))
        self.assertIsNone(short_reply('30 tháng', 'tôi nghỉ việc có được trợ cấp không', 'Bạn được hưởng 3 tháng.'))

    def test_a_question_about_someone_else_is_not_a_reply(self):
        asked = 'Bạn cho mình biết tháng và năm sinh của bố bạn được không?'
        for text in ('mẹ tôi 56 tuổi đóng 22 năm thì sao', 'còn mẹ tôi 56 tuổi', 'thế đóng 20 năm thì sao', 'nếu 1965 thì sao'):
            with self.subTest(text=text):
                self.assertIsNone(short_reply(text, 'bố tôi 61 tuổi đã được nghỉ hưu chưa', asked))
        self.assertIn('bố tôi sinh tháng 8 năm 1965', short_reply('tháng 8 năm 1965', 'bố tôi 61 tuổi đã được nghỉ hưu chưa', asked))

    def test_a_bare_amount_is_the_salary_and_a_bare_length_the_time_paid(self):
        told = ['tôi nghỉ việc có được trợ cấp thất nghiệp không']
        self.assertIn('lương 10 triệu', with_known('10 triệu', told))
        self.assertRegex(with_known('dạ 30 tháng ạ', told), r'đóng 30 tháng.*thất nghiệp')
        words = said_in_full([(told[0], 'Bạn đã nộp hồ sơ chưa?'), ('30 tháng', 'Đáp.'), ('10 triệu', 'Đáp.')])
        known = people(words)['tôi']
        self.assertEqual((known['dong'], known['luong']), ('30 tháng', 'lương 10 triệu'))


class SubstantiveQuestionTests(unittest.TestCase):
    def test_a_new_situation_is_asked_in_its_own_words(self):
        told = ['tôi bị sa thải, đóng thất nghiệp 4 năm, có được trợ cấp không', 'trong lúc đó tôi có được bảo hiểm y tế không']
        said = with_known('quay lại cái trợ cấp thất nghiệp, tôi kiếm được việc mới sau 2 tháng thì sao', told)
        self.assertIn('việc mới sau 2 tháng thì sao', said)
        self.assertNotIn('y tế', said)
        self.assertIn('4 năm', said)

    def test_paying_longer_adds_to_the_known_time(self):
        told = ['tôi là nữ, đóng 25 năm thì được bao nhiêu phần trăm', 'chồng tôi ốm nghỉ mấy ngày', 'hộ gia đình đóng bao nhiêu', 'thủ tục thế nào']
        for question in ('nếu tôi đóng thêm 5 năm nữa thì lương hưu được bao nhiêu phần trăm', 'tôi đóng thêm 5 năm thì về hưu được bao nhiêu phần trăm'):
            with self.subTest(question=question):
                said = with_known(question, told)
                self.assertIn('đóng 30 năm', said)
                self.assertNotRegex(said, r'25 năm|thêm 5')

    def test_paying_longer_with_nothing_else_repeats_the_last_question(self):
        said = with_known('nếu đóng thêm 5 năm nữa thì sao', ['tôi là nữ, đóng 25 năm thì được bao nhiêu phần trăm'])
        for part in ('nữ', 'đóng 30 năm', 'bao nhiêu phần trăm'):
            self.assertIn(part, said)

    def test_the_person_is_named_first(self):
        said = with_known('thế nếu chỉ sinh một con thì sao', ['vợ tôi đóng 5 năm, sinh đôi, lương 9 triệu thì nhận được bao nhiêu tiền'])
        self.assertRegex(said, r'^vợ tôi')


class ToldOnlyTests(unittest.TestCase):
    """Người hỏi mới chỉ kể về mình: nhắc lại và hỏi họ muốn biết gì (23/12 M01: "đóng 18 năm được 40%" là sai)."""
    def test_facts_without_a_question(self):
        reply = told_only('tôi là nam, đóng 18 năm, lương bình quân 10 triệu', [])
        for part in ('nam', '18 năm', 'lương bình quân 10 triệu', '?'):
            self.assertIn(part, reply)
        self.assertRegex(told_only('mẹ tôi 56 tuổi, đóng 22 năm', []), r'^Vâng, mẹ bạn')

    def test_a_question_or_an_addition_is_answered_as_usual(self):
        self.assertIsNone(told_only('tôi là nam, đóng 18 năm được bao nhiêu phần trăm', []))
        self.assertIsNone(told_only('tôi đóng 18 năm', ['nam được bao nhiêu phần trăm lương hưu']))
        self.assertIsNone(told_only('tôi bị sa thải, đóng thất nghiệp 4 năm', []))
        self.assertIsNone(told_only('bảo hiểm thai sản', []))


class DocumentNumberTests(unittest.TestCase):
    answer = 'Bạn được hưởng mức 55%. Theo điểm b khoản 3 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15, mức này áp dụng cho người đóng từ đủ 15 năm.'

    def test_the_document_just_cited_is_read_in_full(self):
        for question in ('luật số mấy vậy', 'luật nào vậy', 'điều mấy', 'căn cứ vào đâu', 'văn bản nào thế'):
            with self.subTest(question=question):
                said = document_reply(question, self.answer)
                self.assertIn('điểm b khoản 3 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15', said)

    def test_wrong_kind_of_document_is_corrected(self):
        self.assertRegex(document_reply('thông tư số mấy vậy', self.answer), r'không phải thông tư')

    def test_other_questions_pass(self):
        for question in ('thông tư nào quy định về thai sản', 'điều kiện hưởng là gì', 'luật nào nói về tuổi nghỉ hưu', 'thế được mấy tháng'):
            with self.subTest(question=question):
                self.assertIsNone(document_reply(question, self.answer))
        self.assertIsNone(document_reply('luật số mấy vậy', 'Bạn muốn hỏi gì?'))


class RememberingEngineTests(unittest.TestCase):
    """Cả luồng trả lời với Gemini giả: dữ kiện đưa cho Gemini phải là của đúng người, đúng số đã khai."""
    def setUp(self):
        from tests.test_adaptive_rag import FakeGenerator, FakePost, FakePre, FakeRetriever, fake_thinking
        self.state = {'level': None, 'levels': []}
        self.generator = FakeGenerator(self.state, ['Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, bạn được hưởng.'])
        self.engine = AdaptiveRAG(FakePre(), FakeRetriever(), FakePost(), self.generator, lambda **_: 'assembled',
                                  lambda level: fake_thinking(self.state, level), today=lambda: date(2026, 12, 23))

    def ask(self, *questions):
        for question in questions:
            answer = self.engine.answer(question, 'a')
        given = self.generator.calls[-1][0]
        return given.context_string, given.query, answer

    def test_mother_after_father(self):
        context, query, _ = self.ask('bố tôi 61 tuổi đóng 19 năm đã được nghỉ hưu chưa', 'mẹ tôi 56 tuổi đóng 22 năm thì sao',
                                     'bố tôi về hưu được bao nhiêu phần trăm', 'còn mẹ tôi')
        self.assertIn('59%', context)
        self.assertNotIn('44%', context)
        self.assertIn('mẹ tôi', query)


class TopicOfTheConversationTest(unittest.TestCase):
    """Câu hỏi tiếp phải giữ đúng chế độ đang nói, không nhảy sang lương hưu (H011, đo 23/12)."""
    def test_social_pension_is_not_a_pension(self):
        for first in ('Bà tôi 76 tuổi, không có lương hưu hay trợ cấp BHXH hằng tháng. Bà có đủ điều kiện hưởng trợ cấp hưu trí xã hội không?',
                      'ông nội tôi 78 tuổi không có lương hưu thì được nhà nước trợ cấp gì',
                      'mẹ em 75 tuổi, chưa bao giờ đóng bảo hiểm, có được trợ cấp hưu trí xã hội không'):
            for then in ('Vậy mỗi tháng được bao nhiêu?', 'mỗi tháng được mấy đồng', 'thế bao lâu thì có tiền'):
                full = with_known(then, said_in_full([(first, 'Có, bà của bạn đủ điều kiện.')]))
                with self.subTest(first=first, then=then):
                    self.assertIn('trợ cấp hưu trí xã hội', full)
                    self.assertNotIn('Về lương hưu', full)

    def test_a_real_pension_stays(self):
        full = with_known('vậy mỗi tháng được bao nhiêu', said_in_full([('Mẹ tôi 58 tuổi, đóng 20 năm, có được nghỉ hưu chưa?', 'Có')]))
        self.assertIn('lương hưu', full)
        self.assertIn('20 năm', full)

    def test_accident_at_work(self):
        full = with_known('vậy mỗi tháng được bao nhiêu', said_in_full([('tôi bị tai nạn lao động suy giảm 40% thì có được trợ cấp không', 'Có')]))
        self.assertIn('tai nạn lao động', full)
        self.assertIn('suy giảm 40%', full)
        full = with_known('thế công ty phải trả tôi bao nhiêu nếu lương 10 triệu', said_in_full([('tôi bị tai nạn lao động giám định mất 25% sức thì được gì', 'Có')]))
        self.assertIn('25%', full)


if __name__ == '__main__':
    unittest.main()
