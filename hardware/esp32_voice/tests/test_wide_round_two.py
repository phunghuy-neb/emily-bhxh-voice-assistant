"""Câu mới của đợt hỏi rộng 23/12, vòng 2: gõ không dấu, viết tắt, tiếng địa phương và các quy định từng trả lời lệch."""
import unittest

from accent_restore import restore
from query_router import glossary_suffix
from question_text import clean_question
from tests.test_wide_round_one import facts


class TypedByHandTest(unittest.TestCase):
    """Trang hỏi đáp gõ chữ: người hỏi hay bỏ dấu, viết tắt, viết như nói."""

    def test_sentence_without_accents(self):
        for typed, meant in (('nghi om 3 ngay luong 10 trieu duoc bao nhieu tien', 'nghỉ ốm 3 ngày lương 10 triệu được bao nhiêu tiền'),
                             ('mat so bao hiem xa hoi co lam lai duoc khong', 'mất sổ bảo hiểm xã hội có làm lại được không'),
                             ('Toi nghi viec duoc 2 thang chua nop ho so that nghiep, con kip khong', 'Tôi nghỉ việc được 2 tháng chưa nộp hồ sơ thất nghiệp, còn kịp không')):
            with self.subTest(typed=typed):
                self.assertEqual(clean_question(typed), meant)

    def test_restoring_leaves_numbers_and_accented_words(self):
        self.assertEqual(restore('đóng 15,5 năm, lương 7.200.000 đồng'), 'đóng 15,5 năm, lương 7.200.000 đồng')
        self.assertEqual(restore(''), '')

    def test_accented_question_is_untouched(self):
        for question in ('Em đi thi có ảnh hưởng thai sản không', 'con ba tuổi ốm thì mẹ nghỉ mấy ngày', 'theo điểm e khoản 1 thì sao', 'lương tháng 13 có đóng không'):
            with self.subTest(question=question):
                self.assertEqual(clean_question(question), question)

    def test_short_forms(self):
        for typed, part in (('hđlđ 1 tháng có phải đóng bhxh bb k ạ', 'hợp đồng lao động 1 tháng có phải đóng bảo hiểm xã hội bắt buộc không'),
                            ('mức đóng bhxh tn thấp nhất là bn 1 tháng', 'bảo hiểm xã hội tự nguyện thấp nhất là bao nhiêu'),
                            ('e mới sinh bé dc 2 tháng, lương đóng bh 7tr thì mỗi tháng nhận nhiu', 'em mới sinh bé được 2 tháng, lương đóng bảo hiểm 7 triệu thì mỗi tháng nhận bao nhiêu'),
                            ('nlđ bị tnlđ thì đc hưởng tctn ko', 'người lao động bị tai nạn lao động thì được hưởng trợ cấp thất nghiệp không')):
            with self.subTest(typed=typed):
                self.assertIn(part, clean_question(typed))

    def test_southern_and_central_words(self):
        for typed, part in (('má tui 76 tuổi hổng có lương hưu', 'mẹ tôi 76 tuổi không có lương hưu'),
                            ('tui mần 2 năm rồi giờ rút bảo hiểm được hông', 'tôi làm 2 năm rồi giờ rút bảo hiểm được không'),
                            ('giờ mẹ em được cái chi', 'được cái gì')):
            with self.subTest(typed=typed):
                self.assertIn(part, clean_question(typed))
        self.assertIn('chi phí', clean_question('bảo hiểm trả chi phí khám không'))


class SearchHintTest(unittest.TestCase):
    def test_words_lead_to_the_article(self):
        for question, term in (('giấy của phòng khám tư có được hưởng tiền ốm không', 'giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội'),
                               ('công ty đóng thừa tiền bảo hiểm có đòi lại được không', 'hoàn trả'),
                               ('trợ cấp nuôi con nhỏ công ty cho thêm có phải đóng bảo hiểm xã hội không', 'phụ cấp lương và các khoản bổ sung khác')):
            with self.subTest(question=question):
                self.assertIn(term, glossary_suffix(question))


class RuleCase(unittest.TestCase):
    def check(self, question, *needed, absent=()):
        text = ' '.join(facts(clean_question(question)))
        with self.subTest(question=question):
            for part in needed:
                self.assertIn(part, text)
            for part in absent:
                self.assertNotIn(part, text)


class PayingRuleTest(RuleCase):
    def test_who_joins(self):
        self.check('tổ trưởng dân phố có phải đóng bảo hiểm xã hội bắt buộc không', 'điểm k khoản 1 Điều 2', 'Như vậy, có')
        self.check('sinh viên thực tập không lương ở công ty có phải đóng bảo hiểm xã hội không', 'điểm a khoản 1 Điều 2', 'Như vậy, không')
        self.check('kỹ sư người Nhật ký hợp đồng 3 năm ở Việt Nam có đóng bảo hiểm xã hội không', 'khoản 2 Điều 2', 'đủ 12 tháng', 'Như vậy, có')
        self.check('chuyên gia người Hàn Quốc ký hợp đồng 6 tháng có phải đóng bảo hiểm xã hội không', 'khoản 2 Điều 2', 'Như vậy, không')


    def test_company(self):
        self.check('công ty khai lương 6 triệu với bảo hiểm mà thực trả 15 triệu thì có phải trốn đóng không', 'điểm c khoản 1 Điều 39', 'Như vậy, có')
        self.check('nhà xưởng bị cháy lớn nên chưa nộp được bảo hiểm thì có bị coi là trốn đóng không', 'khoản 1 Điều 4 Nghị định số 274', 'hỏa hoạn lớn', 'không bị coi là trốn đóng')
        self.check('tôi ký giấy với công ty là không tham gia bảo hiểm xã hội để lấy thêm tiền thì tôi có bị phạt không', 'khoản 2 Điều 48', '500.000 đồng', '1.000.000 đồng')
        self.check('chậm đóng bảo hiểm mấy ngày là giám đốc phải đi tù đúng không', 'khoản 2 Điều 40', '0,03%', 'không đúng')
        self.check('công ty mới thành lập thì phải đăng ký bảo hiểm cho nhân viên trong mấy ngày', 'khoản 1 Điều 28', '30 ngày')

    def test_information_and_overpaid(self):
        self.check('làm sao biết tháng này công ty đã đóng bảo hiểm cho tôi chưa', 'điểm c khoản 1 Điều 10', 'hằng tháng')
        self.check('lĩnh nhầm tiền trợ cấp bảo hiểm thì có phải trả lại không', 'điểm b khoản 2 Điều 11', 'hoàn trả')
        self.check('lương hưu nhận qua thẻ ngân hàng thì hằng năm phải làm gì', 'điểm c khoản 2 Điều 11', 'xác minh')


class PensionRuleTest(RuleCase):
    def test_years(self):
        self.check('có đúng là phải đóng đủ 20 năm mới được lương hưu không', 'khoản 1 Điều 64', '15 năm', 'không đúng')
        self.check('nghỉ việc thì số năm đóng bảo hiểm trước đây có bị mất không', 'Điều 71', 'bảo lưu')
        self.check('chuyển sang chạy xe tự do thì đóng tiếp bảo hiểm xã hội thế nào để khỏi mất năm đã đóng', 'bảo lưu', 'tự nguyện')
        self.check('tiền đóng bảo hiểm tự nguyện ngày trước có được tính trượt giá không', 'khoản 2 Điều 104', 'chỉ số giá tiêu dùng')
        self.check('làm hầm lò 11 năm thì có được về hưu sớm 10 tuổi không', 'điểm c khoản 1 Điều 64', 'chưa đủ 15 năm', absent=['Người 10 tuổi'])

    def test_social_pension_with_other_money(self):
        self.check('bà 78 tuổi đang nhận tuất hằng tháng 1.265.000 đồng có được thêm trợ cấp hưu trí xã hội không', 'điểm b khoản 1 Điều 2 Nghị định số 176', 'Như vậy, không')
        self.check('ông 81 tuổi có lương hưu 350 nghìn một tháng thì có được trợ cấp hưu trí xã hội không', 'thấp hơn 500.000 đồng', 'Như vậy, có')
        self.check('cụ 77 tuổi đang nhận trợ cấp khuyết tật 750 nghìn thì có được thêm hưu trí xã hội không', 'khoản 2 Điều 22', 'cao hơn')
        self.check('mẹ tôi 77 tuổi không có lương hưu thì nhà nước có cho đồng nào không', '500.000 đồng')

    def test_death_of_voluntary_payer(self):
        self.check('bố đóng bảo hiểm tự nguyện rồi mất thì con 5 tuổi có được tuất hằng tháng không', 'khoản 1 Điều 110', 'một lần', 'Như vậy, không')


class HealthAndJobTest(RuleCase):
    def test_card(self):
        self.check('sinh mổ có được bảo hiểm y tế thanh toán không', 'điểm a khoản 1 Điều 21', 'Như vậy, có')
        self.check('bé mới đẻ chưa làm thẻ bảo hiểm y tế thì khám bệnh thế nào', 'khoản 2 Điều 37', 'giấy chứng sinh')
        self.check('cháu 10 tuổi mổ mắt lác thì bảo hiểm y tế có trả không', 'khoản 7 Điều 23', 'Như vậy, có')
        self.check('mổ cận cho người 30 tuổi bảo hiểm y tế có trả không', 'khoản 7 Điều 23', 'Như vậy, không')
        self.check('phải bỏ thai vì thai bị dị tật thì bảo hiểm y tế có trả không', 'khoản 5 Điều 23', 'Như vậy, có')
        self.check('mua bảo hiểm y tế hộ gia đình thì nằm viện được trả hết 100% đúng không', '80%', 'không đúng')


if __name__ == '__main__':
    unittest.main()
