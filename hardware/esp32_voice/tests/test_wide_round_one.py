"""Câu mới của đợt hỏi rộng 23/12, vòng 1: mỗi test là một câu hệ thống từng trả lời lệch hoặc không tìm ra điều luật."""
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG
from query_router import glossary_suffix


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None)
    engine.today = lambda: date(2026, 12, 23)
    return engine._facts(question)


class SearchHintTest(unittest.TestCase):
    """Câu đời thường được gắn đúng tên điều luật cần tìm; câu không liên quan thì để nguyên."""

    def test_everyday_words_lead_to_the_article(self):
        for question, term in (('sinh viên đi làm thêm theo hợp đồng 3 tháng lương 3 triệu có phải đóng bảo hiểm xã hội không', 'đối tượng tham gia bảo hiểm xã hội bắt buộc'),
                               ('tiền thưởng doanh số thay đổi hằng tháng có phải đóng bảo hiểm xã hội không', 'phụ cấp lương và các khoản bổ sung khác'),
                               ('sổ bảo hiểm ghi sai ngày sinh thì sửa ở đâu', 'điều chỉnh thông tin đăng ký'),
                               ('nộp hồ sơ bảo hiểm qua mạng được không', 'giao dịch điện tử'),
                               ('nhờ người khác lĩnh lương hưu hộ có được không', 'hình thức chi trả lương hưu'),
                               ('kính cận cho học sinh có được bảo hiểm trả không', 'các trường hợp không được hưởng bảo hiểm y tế')):
            with self.subTest(question=question):
                self.assertIn(term, glossary_suffix(question))

    def test_unrelated_words_add_nothing(self):
        for question in ('vợ sinh con thì chồng được nghỉ mấy ngày', 'nữ sinh năm 1975 bao giờ nghỉ hưu', 'lương hưu tối đa bao nhiêu phần trăm'):
            with self.subTest(question=question):
                self.assertEqual(glossary_suffix(question), '')


class ProcedureTest(unittest.TestCase):
    def check(self, question, *needed, absent=()):
        text = ' '.join(facts(question))
        with self.subTest(question=question):
            for part in needed:
                self.assertIn(part, text)
            for part in absent:
                self.assertNotIn(part, text)

    def test_papers(self):
        self.check('hồ sơ hưởng thai sản cho người vợ sinh con gồm những gì', 'khoản 1 Điều 61', 'giấy khai sinh', absent=['05 ngày làm việc nếu'])
        self.check('hồ sơ rút bảo hiểm xã hội một lần gồm những gì', 'khoản 1 Điều 78', 'sổ bảo hiểm xã hội', absent=['ung thư, bại liệt'])
        self.check('đi làm hồ sơ rút một lần thì mang theo giấy tờ gì', 'khoản 1 Điều 78')
        self.check('hồ sơ xin trợ cấp thất nghiệp gồm giấy tờ gì', 'khoản 1 Điều 14 Nghị định số 374/2025/NĐ-CP', 'chấm dứt hợp đồng')
        self.check('hồ sơ xin hưởng lương hưu gồm những gì', 'Điều 77')
        self.check('đóng tự nguyện làm hồ sơ lương hưu cần giấy tờ gì', 'Điều 105')
        self.check('hồ sơ hưởng tuất gồm những giấy tờ gì', 'Điều 90', 'khai tử')
        self.check('hồ sơ hưởng tai nạn lao động gồm gì', 'Điều 57', 'Biên bản giám định')

    def test_deadlines_and_waiting(self):
        self.check('nộp giấy nghỉ ốm cho công ty chậm nhất bao nhiêu ngày', 'khoản 1 Điều 48', '45 ngày', absent=['30, 40 hoặc 60'])
        self.check('nộp hồ sơ rút một lần thì bao lâu nhận được tiền', 'khoản 3 Điều 79', '07 ngày làm việc')
        self.check('nộp hồ sơ thai sản xong mấy ngày thì có tiền', 'khoản 3 Điều 62', '07 ngày làm việc')
        self.check('nộp hồ sơ tuất trong bao lâu', 'Điều 91', '90 ngày')
        self.check('nộp hồ sơ lương hưu xong bao lâu thì được giải quyết', 'khoản 3 Điều 79', '20 ngày')
        self.check('nộp hồ sơ lương hưu trước khi nghỉ bao nhiêu ngày', 'khoản 1 Điều 79', '20 ngày')

    def test_other_questions_are_left_alone(self):
        for question in ('đang đi làm mà ốm 10 ngày thì được bao nhiêu tiền', 'nghỉ việc 2 tháng rồi còn kịp làm thất nghiệp không', 'vợ tôi sinh con thì tôi được nghỉ mấy ngày'):
            with self.subTest(question=question):
                self.assertNotIn('Hồ sơ', ' '.join(facts(question)))


class PreciseRuleTest(ProcedureTest):
    def test_evasion_has_a_time_limit_and_exceptions(self):
        self.check('quá bao nhiêu ngày không đóng thì bị coi là trốn đóng bảo hiểm xã hội', 'khoản 1 Điều 39', '60 ngày')
        self.check('công ty không đăng ký đóng bảo hiểm cho tôi sau 2 tháng làm việc thì có phải là trốn đóng không', '60 ngày', '30 ngày')
        self.check('công ty bị bão lũ không đóng được bảo hiểm có bị coi là trốn đóng không', 'Điều 4 Nghị định số 274/2025/NĐ-CP', 'không bị coi là trốn đóng')
        self.check('chậm đóng với trốn đóng bảo hiểm xã hội khác nhau chỗ nào', '60 ngày', 'chậm đóng')
        self.check('công ty trốn đóng bảo hiểm bị phạt cao nhất bao nhiêu tiền', 'Điều 44 Nghị định số 283/2026/NĐ-CP', '75.000.000 đồng')
        self.check('công ty nợ bảo hiểm làm tôi không được hưởng thai sản thì tôi được bồi thường không', 'khoản 8 Điều 13', 'bồi thường')


    def test_who_must_join(self):
        self.check('thử việc ghi luôn trong hợp đồng lao động 1 năm thì tháng thử việc có đóng bảo hiểm xã hội không', 'điểm a khoản 1 Điều 2', 'vẫn phải đóng')
        self.check('em ký hợp đồng 1 tháng rồi gia hạn từng tháng một, công ty bảo không phải đóng bảo hiểm xã hội có đúng không', 'điểm a khoản 1 Điều 2', 'từ đủ 01 tháng')
        self.check('hợp đồng của tôi ghi là hợp đồng cộng tác viên nhưng ngày nào cũng chấm công, có sếp quản lý thì có phải đóng bảo hiểm xã hội không', 'tên gọi khác')
        self.check('giám đốc điều hành cùng lúc hai công ty thì đóng bảo hiểm xã hội ở công ty nào', 'khoản 5 Điều 2', 'đầu tiên')
        self.check('công an nhân dân, bộ đội có đóng bảo hiểm xã hội không', 'điểm d', 'điểm đ khoản 1 Điều 2')
        self.check('công ty đóng bao nhiêu phần trăm vào quỹ ốm đau và thai sản, người lao động có phải góp không', '3%', 'Điều 34', absent=['75%'])
        self.check('nghỉ không lương 10 ngày làm việc trong tháng có phải đóng bảo hiểm tháng đó không', '14 ngày', 'vẫn phải đóng')

    def test_gaps_found_when_rerun(self):
        self.check('vừa có 8 năm đóng bắt buộc vừa có 9 năm tự nguyện thì có được cộng để hưởng lương hưu không', 'khoản 1 Điều 17 Nghị định số 158/2025/NĐ-CP', '17 năm', 'đủ 15 năm')
        self.check('tôi đóng bắt buộc 6 năm, tự nguyện 5 năm thì cộng lại có đủ hưởng lương hưu không', '11 năm', 'còn thiếu 4 năm')
        self.check('rút bảo hiểm một lần rồi sau này có được đóng lại từ đầu không', 'khoản 3 Điều 5', 'tính lại từ đầu')
        self.check('người lao động đóng bảo hiểm tự nguyện bị ốm có được trợ cấp không', 'khoản 3 Điều 4', 'không có chế độ ốm đau')
        self.check('đóng tự nguyện có được hưởng thất nghiệp hay ốm đau không', 'khoản 3 Điều 4', 'không có')
        self.check('ông 78 tuổi đang có lương hưu 3 triệu có được thêm 500 nghìn không', 'điểm b khoản 1 Điều 2 Nghị định số 176/2025/NĐ-CP', 'không được')
        self.check('nữ đóng 34 năm thì được trợ cấp một lần mấy tháng lương', 'Điều 68', '2 tháng')
        self.check('nam đóng 38 năm khi về hưu được trợ cấp thêm mấy tháng lương', 'Điều 68', '1,5 tháng')
        self.check('lương đóng bảo hiểm xã hội thấp nhất bây giờ là bao nhiêu', 'điểm đ khoản 1 Điều 31', '2.530.000 đồng')
        self.check('quỹ tai nạn lao động bệnh nghề nghiệp ai đóng và đóng bao nhiêu', '0,5%', 'người lao động không phải đóng')
        self.check('hạ sĩ quan nghĩa vụ quân sự thì ai đóng bảo hiểm xã hội cho', '22%')
        self.check('công ty trừ lương tôi tiền bảo hiểm mà không nộp thì tội gì', 'khoản 1 Điều 9', 'hình sự')
        self.check('mức tham chiếu là gì, hiện bằng bao nhiêu', 'Điều 7', '2.530.000 đồng')
        self.check('đủ tuổi hưu, đóng 9 năm, chưa đủ 75 tuổi, không muốn rút một lần thì có trợ cấp hằng tháng không', 'Điều 23', 'hằng tháng', absent=['ba cách'])


    def test_jobless_and_accident(self):
        self.check('đóng thất nghiệp 13 tháng trong 2 năm trước khi nghỉ thì đủ điều kiện không', 'điểm b khoản 1 Điều 38', '24 tháng', 'đủ')
        self.check('làm hợp đồng mùa vụ 8 tháng, đóng thất nghiệp đủ 12 tháng trong 36 tháng thì có được hưởng không', 'điểm b khoản 1 Điều 38', '36 tháng')
        self.check('người đủ tuổi nghỉ hưu nghỉ việc có được trợ cấp thất nghiệp không', 'điểm a khoản 1 Điều 38', 'lương hưu')
        self.check('lần trước đã hưởng thất nghiệp rồi, giờ làm lại 15 tháng nghỉ tiếp thì được mấy tháng', 'khoản 2 Điều 35', '3 tháng')
        self.check('tai nạn lao động suy giảm 5% được mấy lần lương cơ sở', 'khoản 2 Điều 48', '5 lần')
        self.check('tai nạn lao động suy giảm 12% thì được mấy tháng lương cơ sở', '8,5 lần')
        self.check('người lao động chết vì tai nạn lao động thì gia đình được trợ cấp mấy tháng lương cơ sở', 'Điều 53', '36 lần')
        self.check('ai trả tiền khám giám định thương tật tai nạn lao động', 'khoản 1 Điều 42', 'dưới 5%')

    def test_periodic_checkup_is_not_refused(self):
        self.assertNotIn('Điều 23', ' '.join(facts('khám sức khỏe định kỳ có được bảo hiểm y tế thanh toán không')))


    def test_each_sentence_can_be_heard(self):
        import re
        import inspect
        source = inspect.getsource(PreciseRuleTest) + inspect.getsource(ProcedureTest)
        for question in re.findall(r"(?:check|said)\('([^']{25,})'", source):
            for sentence in re.split(r'(?<=[.?!])\s+', ' '.join(facts(question))):
                with self.subTest(question=question[:40]):
                    self.assertLessEqual(len(sentence.split()), 42, sentence)


if __name__ == '__main__':
    unittest.main()
