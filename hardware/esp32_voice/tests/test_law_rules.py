import os
import tempfile
import unittest
from unittest.mock import patch

import law_rules
from law_rules import CODES, RULES, chosen, learn
from law_sheet import CODE, LAWS, PAPER


class LawRules(unittest.TestCase):
    def assertFinds(self, code, question, turns=(), codes=()):
        self.assertIn(code, chosen(question, turns, codes))

    def test_every_rule_is_cited_with_a_known_law(self):
        lines = [line for line in RULES.splitlines() if line.startswith('- ')]
        self.assertGreater(len(lines), 200)
        self.assertEqual([line for line in lines if not CODE.search(line) and not PAPER.search(line)], [])
        self.assertEqual(RULES.count('['), len(CODE.findall(RULES)))
        self.assertEqual({CODE.fullmatch(code)[1] for code in CODES} - set(LAWS), set())

    def test_rules_follow_the_question(self):
        self.assertFinds('[BHXH 9.9]', 'Kẹt tiền quá em mang sổ bảo hiểm xã hội đi cầm được không?')
        self.assertFinds('[BHXH 92.1]', 'Ba mất đã 5 tháng giờ nhà mới nộp hồ sơ tử tuất thì có bị trễ hạn không nhận nữa không?')
        self.assertFinds('[TT12 5.4]', 'Con sốt, hai vợ chồng cùng nghỉ chăm con ốm một lượt thì cả hai có tiền không?')
        self.assertFinds('[ND188 50.4]', 'Mẹ em đang nằm viện thì thẻ bảo hiểm y tế hết hạn, giờ sao?')
        self.assertFinds('[VL 33.7]', 'Công ty không đóng bảo hiểm thất nghiệp cho em, giờ em nghỉ việc thì đòi ai?')
        self.assertFinds('[LD 125]', 'Em tự ý bỏ việc 6 ngày thì công ty có được sa thải không?')

    def test_short_follow_up_uses_the_previous_question(self):
        self.assertFinds('[BHXH 61]', 'Vậy cần giấy tờ gì?', [('Em sinh con tháng 3 thì được hưởng thai sản bao nhiêu?', 'Bạn được 30 triệu.')])

    def test_rule_about_an_article_just_found_is_preferred(self):
        question = 'Trường hợp này thì sao?'
        self.assertNotIn('[TT28 13]', chosen(question, (), ()))
        self.assertFinds('[TT28 13]', question, codes={'[TT28 13]', '[TT28 12.4]'})

    def test_chosen_rules_stay_short(self):
        self.assertLess(len(chosen('Công ty nợ bảo hiểm xã hội, em nghỉ việc, bị tai nạn lao động, sinh con, nằm viện thì được gì?', (), ())), 7500)

    def test_plain_words_reach_a_rule_with_the_same_meaning(self):
        question = 'Sếp cầm tấm bằng của tui hoài hổng trả'
        self.assertNotIn('[LD 17.1]', chosen(question))

        def embed(texts):
            return [[1.0, 0.0] if 'LD 17.1' in text or text == question else [0.0, 1.0] for text in texts]
        with patch.object(law_rules, '_meaning', None):
            learn(embed)
            self.assertIn('[LD 17.1]', chosen(question).splitlines()[0])

    def test_vectors_are_kept_for_the_next_start(self):
        asked = []

        def embed(texts):
            asked.append(len(texts))
            return [[1.0, 0.0] for _ in texts]
        with tempfile.TemporaryDirectory() as folder, patch.object(law_rules, '_meaning', None):
            path = os.path.join(folder, 'nghia.json')
            learn(embed, path)
            learn(embed, path)
        self.assertEqual(len(asked), 1)

    def test_broken_embedding_still_leaves_the_words(self):
        def embed(texts):
            if len(texts) == 1:
                raise RuntimeError('hỏng')
            return [[1.0, 0.0] for _ in texts]
        with patch.object(law_rules, '_meaning', None):
            learn(embed)
            self.assertFinds('[BHXH 9.9]', 'Em mang sổ bảo hiểm xã hội đi cầm cố được không?')

    def test_rules_for_police_or_extra_pension_stay_out_of_ordinary_questions(self):
        for question in ('con tôi bị ốm thì được nghỉ mấy ngày', 'mẹ mất sau khi sinh thì cha được nghỉ bao lâu', 'tôi muốn ngừng đóng thì báo trước mấy ngày'):
            topics = [line.split(':', 1)[0].lower() for line in chosen(question).splitlines()]
            self.assertFalse([topic for topic in topics if 'công an' in topic or 'hưu trí bổ sung' in topic], question)
        self.assertIn('Công an', chosen('chồng tôi là công an, con ốm thì được nghỉ mấy ngày'))
        self.assertIn('hưu trí bổ sung', chosen('công ty mời tham gia quỹ hưu trí bổ sung thì đóng bao nhiêu'))
        self.assertIn('Công an', chosen('con ốm thì sao', turns=[('chồng tôi là công an', 'Dạ.')]))

    def test_damage_rates_of_work_diseases_wait_for_a_work_question(self):
        self.assertNotIn('Bệnh do công việc', chosen('bị viêm gan B thì tự đi viện tỉnh có được trả tiền không'))
        self.assertIn('35 năm', chosen('bố em làm thợ đá bị bụi phổi silic, nghỉ việc lâu rồi còn được tính là bệnh nghề nghiệp không'))

    def test_fines_and_complaint_steps_wait_for_a_question_about_them(self):
        for question in ('công ty em trả lương thử việc 80% thì được bao nhiêu', 'em mang thai tháng thứ 8 có phải làm đêm không', 'em nghỉ việc thì nộp hồ sơ thất nghiệp ở đâu'):
            topics = [line.split(':', 1)[0].lower() for line in chosen(question).splitlines()]
            self.assertFalse([topic for topic in topics if 'mức phạt' in topic or 'đơn thư' in topic or 'mất sức cũ' in topic], question)
        self.assertIn('[ND283 43.3]', chosen('công ty chậm đóng bảo hiểm xã hội 200 triệu thì bị phạt bao nhiêu tiền'))
        self.assertIn('[ND283 47.1]', chosen('em đang lãnh trợ cấp thất nghiệp mà đi làm không báo thì có bị gì không'))
        self.assertIn('[QD378 31]', chosen('em gửi kiến nghị lên bảo hiểm xã hội thì bao lâu được trả lời'))

    def test_nothing_is_chosen_for_unrelated_talk(self):
        self.assertEqual(chosen('xin chào', (), ()), '')


if __name__ == '__main__':
    unittest.main()
