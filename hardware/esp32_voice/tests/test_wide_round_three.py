"""Câu mới của đợt hỏi rộng 23/12, vòng 3: hỏi cho hai người, câu khẳng định sai, tình huống đời thường ít gặp."""
import unittest

from asked_life import LIFE_RULES
from question_text import clean_question
from tests.test_wide_round_one import facts
from tests.test_wide_round_two import RuleCase


class TwoPeopleTest(unittest.TestCase):
    """Hai người, hai hoàn cảnh thì tính riêng từng người và nói rõ của ai."""

    def told(self, question):
        return ' '.join(facts(clean_question(question)))

    def test_each_person_gets_an_answer(self):
        for question, parts in (
                ('vợ lương 8 triệu nghỉ ốm 2 ngày, chồng lương 12 triệu nghỉ ốm 3 ngày thì mỗi người được bao nhiêu', ('500.000 đồng', '1.125.000 đồng')),
                ('chị em nghỉ việc sau 3 năm đóng thất nghiệp, em nghỉ sau 5 năm đóng, mỗi người hưởng mấy tháng', ('3 tháng', '5 tháng')),
                ('bố tôi 63 tuổi đóng 19 năm, mẹ tôi 58 tuổi đóng 12 năm, ai được lương hưu', ('63 tuổi', '58 tuổi', '15 năm')),
                ('bà 74 tuổi hộ nghèo, ông 76 tuổi không nghèo, ai được trợ cấp hưu trí xã hội', ('74 tuổi', '76 tuổi', '500.000 đồng')),
                ('con 2 tuổi và con 5 tuổi cùng ốm thì mẹ được nghỉ mỗi bé mấy ngày', ('20 ngày', '15 ngày'))):
            with self.subTest(question=question):
                text = self.told(question)
                for part in parts:
                    self.assertIn(part, text)

    def test_names_who_is_who(self):
        text = self.told('vợ lương 8 triệu nghỉ ốm 2 ngày, chồng lương 12 triệu nghỉ ốm 3 ngày thì mỗi người được bao nhiêu')
        self.assertIn('Như vậy, phần của vợ:', text)
        self.assertIn('Như vậy, phần của chồng:', text)

    def test_one_person_is_not_split(self):
        for question in ('tôi lương 10 triệu, đóng 5 năm, nghỉ việc thì được hưởng thất nghiệp mấy tháng', 'vợ sinh đôi, tôi lương 12 triệu thì tôi được nghỉ mấy ngày'):
            with self.subTest(question=question):
                self.assertNotIn('phần của', self.told(question))


class DateWordTest(unittest.TestCase):
    def test_within_a_year_is_not_last_year(self):
        for question in ('nghỉ ốm 40 ngày trong năm rồi vẫn yếu thì sao', 'trong năm trước sinh đóng được 3 tháng', 'điều trị vô sinh lâu năm rồi mới có con'):
            with self.subTest(question=question):
                self.assertEqual(clean_question(question), question)


class ShorthandTest(unittest.TestCase):
    def test_words_from_the_middle_and_from_chat(self):
        for typed, meant in (('muốn đóng bảo hiểm thì đóng ở mô', 'muốn đóng bảo hiểm thì đóng ở đâu'),
                             ('nghỉ việc thì được chi không', 'nghỉ việc thì được gì không'),
                             ('ck được nghỉ mấy ngày khi vợ sinh', 'chồng được nghỉ mấy ngày khi vợ sinh'),
                             ('bảo hiểm y tế 5 năm lt là gì', 'bảo hiểm y tế 5 năm liên tục là gì')):
            with self.subTest(typed=typed):
                self.assertEqual(clean_question(typed), meant)

    def test_real_words_stay(self):
        for question in ('được chi trả chi phí nào', 'theo điểm r khoản 3 Điều 12', 'bảo hiểm chi bao nhiêu'):
            with self.subTest(question=question):
                self.assertEqual(clean_question(question), question)


class LifeRuleTest(RuleCase):
    def test_paying(self):
        self.check('ký hợp đồng thử việc 2 tháng thì có đóng bảo hiểm xã hội không', 'khoản 5 Điều 3 Nghị định số 158', 'Như vậy, không')
        self.check('công ty muốn đóng bảo hiểm xã hội theo quý được không', 'khoản 1 Điều 33', 'nông nghiệp', 'hằng tháng')
        self.check('nghỉ ốm nguyên tháng thì tháng đó có phải đóng bảo hiểm xã hội không', 'khoản 5 Điều 33', '14 ngày')
        self.check('lương 15 triệu trong đó 4 triệu là tiền ăn ca thì đóng bảo hiểm trên mức nào', 'khoản 1 Điều 7 Nghị định số 158', '11.000.000 đồng', '15.000.000 đồng')
        self.check('đóng bảo hiểm 14 năm 11 tháng có được coi là đủ 15 năm không', 'khoản 6 Điều 5', '1 tháng', 'Như vậy, không')
        self.check('công ty đóng dư tiền bảo hiểm cho người đã nghỉ thì có lấy lại được không', 'Quyết định số 366', 'hoàn trả')
        self.check('chuyên gia nước ngoài sang theo diện di chuyển nội bộ doanh nghiệp có đóng bảo hiểm xã hội không', 'khoản 2 Điều 2', 'Như vậy, không')

    def test_book(self):
        self.check('tôi có hai sổ bảo hiểm xã hội thì phải làm gì', 'Quyết định số 366', 'gộp')
        self.check('sổ bảo hiểm xã hội điện tử có giá trị như sổ giấy không', 'khoản 2 Điều 25', 'như nhau')

    def test_withdraw_once(self):
        self.check('bị ung thư xin rút bảo hiểm một lần có phải chờ đủ 12 tháng không', 'điểm c khoản 1 Điều 70', 'Như vậy, không')
        self.check('từ tháng 7 năm 2025 thì không ai được rút bảo hiểm xã hội một lần nữa đúng không', 'điểm đ khoản 1 Điều 70', 'không đúng')
        self.check('nghỉ việc 12 tháng nhưng đang đóng tự nguyện thì rút một lần được không', 'điểm đ khoản 1 Điều 70', 'Như vậy, không')
        self.check('rút bảo hiểm một lần có mất lương hưu không', 'khoản 3 Điều 5', 'không được tính')
        self.check('người nước ngoài hết hợp đồng về nước có rút bảo hiểm một lần được không', 'khoản 2 Điều 70', 'Như vậy, được')

    def test_birth(self):
        self.check('có bầu 6 tháng thì nghỉ việc, sinh con vẫn được tiền thai sản chứ', 'khoản 4 Điều 50', '06 tháng')
        self.check('đặt vòng tránh thai thì được nghỉ mấy ngày', 'khoản 1 Điều 57', '07 ngày')
        self.check('đi triệt sản được nghỉ bao nhiêu ngày', 'khoản 1 Điều 57', '15 ngày')
        self.check('thai 25 tuần chết lưu thì vợ chồng được nghỉ thế nào', 'khoản 2 Điều 52', '06 tháng')
        self.check('chị tôi mất sau khi sinh con, anh rể đang đi làm có bảo hiểm thì được nghỉ chăm con bao lâu', 'khoản 5 Điều 53')
        self.check('em mới sinh bé được 2 tháng, lương đóng bảo hiểm 7 triệu thì mỗi tháng nhận bao nhiêu', 'khoản 1 Điều 59', '7.000.000 đồng')
        self.check('điều trị vô sinh rồi có con thì cần đóng mấy tháng để hưởng thai sản', 'khoản 5 Điều 50', '24 tháng', '06 tháng')
        self.check('đang nghỉ phép năm mà đi khám thai có được bảo hiểm trả tiền ngày đó không', 'khoản 3 Điều 9 Thông tư số 12', 'Như vậy, không')
        self.check('dưỡng sức sau sinh thì nộp hồ sơ trong mấy ngày', 'khoản 1 Điều 63', '07 ngày làm việc')
        self.check('dưỡng sức sau mổ được nghỉ mấy ngày', 'khoản 2 Điều 46', '07 ngày')

    def test_months_paid_before_birth(self):
        self.check('em chỉ có 5 tháng đóng bảo hiểm xã hội trong 12 tháng trước sinh, không thuộc diện dưỡng thai hay điều trị vô sinh, có đủ điều kiện thai sản không',
                   'khoản 2 Điều 50', 'Như vậy, chưa đủ', '1 tháng', absent=['khoản 5 Điều 50'])
        self.check('em đóng được 7 tháng trong 12 tháng trước khi sinh thì có được hưởng thai sản không', 'khoản 2 Điều 50', 'Như vậy, đủ điều kiện')

    def test_retirement(self):
        self.check('đủ tuổi nghỉ hưu ngày 10 tháng 3 thì khi nào bắt đầu được nhận lương hưu', 'khoản 2 Điều 3 Nghị định số 135', 'tháng liền kề', absent=['Trong năm 2026'])
        self.check('hồ sơ chỉ có năm sinh thì tính tuổi nghỉ hưu ra sao', 'khoản 2 Điều 12 Nghị định số 158', 'ngày 01 tháng 01')
        self.check('giấy khai sinh chỉ ghi tháng 5 năm 1966 không có ngày thì tính tuổi hưu từ ngày nào', 'khoản 2 Điều 12 Nghị định số 158', 'ngày 01 của tháng')
        self.check('đủ tuổi về hưu rồi vẫn muốn làm tiếp có được không', 'khoản 1 Điều 6 Nghị định số 135', 'thỏa thuận')
        self.check('làm thêm 2 năm sau tuổi nghỉ hưu thì lương hưu tính từ lúc nào', 'khoản 1 Điều 3 Nghị định số 135', 'chấm dứt hợp đồng')
        self.check('đóng bao nhiêu năm thì được lương hưu 75%', 'khoản 1 Điều 66', '35 năm', '30 năm')
        self.check('nghỉ hưu sớm 3 năm do suy giảm 65% thì bị trừ mấy phần trăm', 'khoản 3 Điều 66', '6%')
        self.check('đang có lương hưu mà đi làm thêm ở công ty thì lương hưu có bị cắt không', 'Điều 75', 'Như vậy, không')
        self.check('chưa đủ 75 tuổi, đóng được 9 năm, không có lương hưu thì có được trợ cấp hằng tháng không', 'Điều 23', absent=['đang có lương hưu'])

    def test_death(self):
        self.check('chồng tôi mất, đóng bảo hiểm 16 năm, con 8 tuổi được trợ cấp gì', 'khoản 1 Điều 86', '1.265.000 đồng', '25.300.000 đồng')
        self.check('bố em mất rồi, hồi trước bố đóng bảo hiểm 18 năm thì giờ mẹ em được gì', 'khoản 1 Điều 86', 'đủ tuổi nghỉ hưu')
        self.check('anh tôi đóng bảo hiểm 6 năm rồi mất thì vợ con được gì', 'một lần', '25.300.000 đồng')
        self.check('chồng mất trước khi vợ sinh con thì đứa bé có được tiền tuất không', 'khoản 2 Điều 86', '18 tuổi', absent=['05 ngày làm việc'])

    def test_jobless(self):
        self.check('tôi nghỉ việc được 2 tháng chưa nộp hồ sơ thất nghiệp, còn kịp không', 'điểm c khoản 1 Điều 38', '03 tháng', 'Như vậy, còn kịp')
        self.check('nghỉ việc 5 tháng rồi giờ mới nộp hồ sơ thất nghiệp được không', 'điểm c khoản 1 Điều 38', 'đã quá 03 tháng', 'cộng')
        self.check('đi làm được 7 tháng rồi nghỉ có được hưởng bảo hiểm thất nghiệp không', 'điểm b khoản 1 Điều 38', 'Như vậy, chưa')
        self.check('quá 3 tháng không nộp hồ sơ là mất luôn thời gian đóng thất nghiệp đúng không', 'khoản 1 Điều 35', 'không mất')
        self.check('trợ cấp thất nghiệp bằng 75% lương đúng không', 'khoản 1 Điều 39', '60%', 'không đúng')
        self.check('tự ý bỏ việc thì có được trợ cấp thất nghiệp không', 'điểm a khoản 1 Điều 38', 'không được hưởng')
        self.check('đang hưởng thất nghiệp ở Hà Nội muốn chuyển vào Đà Nẵng thì làm thế nào', 'khoản 1 Điều 20 Nghị định số 374', 'đề nghị chuyển')
        self.check('đi bộ đội về muốn đi xuất khẩu lao động có được hỗ trợ gì không', 'Điều 14', 'ngoại ngữ')

    def test_health(self):
        self.check('bé 5 tuổi đi khám phải trả 20% đúng không', 'điểm a khoản 1 Điều 22', '100%', 'không đúng')
        self.check('mua bảo hiểm y tế lần đầu thì phải chờ bao lâu thẻ mới dùng được', 'điểm c khoản 3 Điều 16', '30 ngày')
        self.check('người 78 tuổi không lương hưu có được cấp thẻ bảo hiểm y tế miễn phí không', 'khoản 3 Điều 12', 'Như vậy, có')
        self.check('bảo hiểm y tế hết hạn 2 tháng rồi mua lại có mất 5 năm liên tục không', 'điểm a khoản 1 Điều 18 Nghị định số 188', '90 ngày', 'Như vậy, không mất')
        self.check('bảo hiểm y tế đứt 5 tháng mua lại có được tính 5 năm liên tục không', '90 ngày', 'tính lại từ đầu')

    def test_accident(self):
        self.check('bị điếc do làm ở xưởng ồn thì có được hưởng chế độ gì không', 'Điều 46', 'bệnh nghề nghiệp')
        self.check('đang chữa tai nạn lao động có được trả lương không', 'khoản 3 Điều 38', 'đủ tiền lương')
        self.check('trên đường từ công ty về nhà bị xe đụng thì có được hưởng tai nạn lao động không', 'điểm c khoản 1 Điều 45', 'thời gian và tuyến đường hợp lý')

    def test_steps_and_offices(self):
        self.check('bị tạm dừng lương hưu, nộp hồ sơ xin lĩnh lại thì bao lâu được giải quyết', 'khoản 2 Điều 81', '10 ngày làm việc')
        self.check('bị tạm dừng trợ cấp thất nghiệp vì quên khai báo, tháng sau đi khai thì có được nhận tiếp không', 'Điều 18 Nghị định số 374', '02 ngày làm việc')
        self.check('đang nhận trợ cấp thất nghiệp mà bị tạm giam thì sao', 'điểm m khoản 4 Điều 41', 'chấm dứt', 'bảo lưu')
        self.check('số ngày trốn đóng bảo hiểm tính từ khi nào', 'khoản 2 Điều 6 Nghị định số 274', '60 ngày')
        self.check('khiếu nại quyết định của bảo hiểm xã hội thì gửi ai trước', 'khoản 1 Điều 8 Nghị định số 274', 'lần đầu', 'cấp trên trực tiếp')
        self.check('khiếu nại lần đầu về bảo hiểm xã hội không được giải quyết thì gửi tiếp đi đâu', 'khoản 1 Điều 8 Nghị định số 274', 'cấp trên trực tiếp', 'Tòa án')
        self.check('hồ sơ giám định tai nạn lao động lần đầu gồm những gì', 'khoản 1 Điều 16 Thông tư số 25', 'giấy giới thiệu')
        self.check('nghỉ ở nhà vì bị cách ly dịch thì nộp giấy gì để hưởng ốm đau', 'khoản 2 Điều 6 Thông tư số 25', 'cách ly')
        self.check('đóng bảo hiểm từ thời luật cũ thì có phải làm lại sổ theo luật mới không', 'khoản 1 Điều 29', '01/7/2025', 'Như vậy, không')

    def test_voluntary(self):
        self.check('người bình thường không thuộc hộ nghèo đóng tự nguyện thì được hỗ trợ mấy phần trăm', 'khoản 1 Điều 5 Nghị định số 159', '20%', absent=['Như vậy, mức hỗ trợ'])
        self.check('đóng bảo hiểm xã hội tự nguyện trễ thì có bị phạt không', 'Điều 103', 'Như vậy, không bị phạt', 'bảo lưu')
        self.check('tôi bán vé số muốn đóng bảo hiểm xã hội thì đóng ở đâu', 'khoản 3 Điều 28', 'cơ quan bảo hiểm xã hội')

    def test_old_debt(self):
        self.check('chủ doanh nghiệp nước ngoài bỏ về nước, công ty nợ bảo hiểm trước 2024 thì tôi có được tính những tháng đó không', 'khoản 1 Điều 27 Nghị định số 158', '01/7/2024', 'Như vậy, có')
        self.check('người đang hưởng cả lương hưu và trợ cấp tai nạn lao động hằng tháng mà mất thì tính tử tuất theo diện nào', 'khoản 2 Điều 19 Nghị định số 158', 'người đang hưởng lương hưu')

    def test_health_cards(self):
        self.check('tôi vừa thuộc hộ nghèo vừa là học sinh thì hưởng bảo hiểm y tế theo mức nào', 'khoản 2 Điều 22', 'cao nhất', '100%')
        self.check('mới thoát nghèo, thẻ bảo hiểm y tế đổi mức hưởng thì tính từ lúc nào', 'khoản 2 Điều 21 Nghị định số 188', 'thẻ mới có giá trị')
        self.check('bệnh viện hết thuốc bắt mua ngoài, bảo hiểm y tế có trả lại tiền không', 'Điều 58 và Điều 59 Nghị định số 188', 'thuốc hiếm', 'phiếu xác nhận')
        self.check('cấp cứu không kịp trình thẻ, tự trả tiền rồi thì xin lại ở đâu', 'khoản 1 Điều 54', 'cơ quan bảo hiểm xã hội')
        self.check('tiền xét nghiệm gửi sang bệnh viện khác thì bảo hiểm y tế có trả không', 'Điều 44 Nghị định số 188', 'Như vậy, có')
        self.check('chụp MRI có được bảo hiểm y tế trả không', 'điểm c khoản 1 Điều 21', 'chỉ định')
        self.check('tiêm vắc xin dịch vụ có được bảo hiểm y tế trả không', 'Điều 21', 'Như vậy, không')
        self.check('học sinh lớp 12 đóng bảo hiểm y tế một năm bao nhiêu tiền', 'khoản 4 và khoản 6 Điều 6 Nghị định số 188', '56.925 đồng', '512.325 đồng')
        self.check('học sinh lớp 6 đóng bảo hiểm y tế một năm bao nhiêu', 'khoản 4 và khoản 6 Điều 6 Nghị định số 188', '683.100 đồng')
        self.check('con tôi học lớp 1 thì mua bảo hiểm y tế ở trường hay ở nhà', 'học sinh', 'ở trường')
        self.check('chuyển từ bệnh viện này sang bệnh viện khác có cần giấy chuyển không', 'Điều 27', 'phiếu chuyển')

    def test_part_time_pay(self):
        self.check('làm thêm buổi tối lương 3 triệu một tháng có phải đóng bảo hiểm bắt buộc không', '2.530.000 đồng', 'thì phải đóng bảo hiểm xã hội bắt buộc')
        self.check('công ty giảm lương từ 10 triệu xuống 6 triệu thì mức đóng bảo hiểm thay đổi từ khi nào', 'khoản 1 Điều 31', '6.000.000 đồng')
        self.check('người khuyết tật đang nhận trợ cấp xã hội 750 nghìn, nay 75 tuổi thì nhận cái nào', 'khoản 1 Điều 3 Nghị định số 176', 'cao hơn')

    def test_rules_stay_out_of_neighbouring_questions(self):
        self.check('không đồng ý với quyết định của bảo hiểm xã hội thì khiếu nại ở đâu', 'khoản 1 Điều 8', 'khiếu nại lần đầu gửi')
        self.check('tự lên bệnh viện trung ương nằm điều trị không có giấy chuyển thì được trả bao nhiêu phần trăm', '40%', absent=['phiếu chuyển của'])
        self.check('ông nội hưởng lương hưu 10 năm rồi mất thì tuất một lần mấy tháng', 'khoản 2 Điều 89', '3 tháng lương hưu', absent=['rút một lần rồi'])
        self.check('nghỉ việc trước khi sinh thì hồ sơ thai sản nộp ở đâu', 'Điều 62', 'nộp cho cơ quan bảo hiểm xã hội')
        self.check('từ khi nào thì cấp sổ bảo hiểm xã hội điện tử thay sổ giấy', 'khoản 2 Điều 25', '01/01/2026')
        self.check('công ty đóng bảo hiểm theo quý thì hạn chót là khi nào', 'điểm b khoản 4 Điều 34', 'ngày cuối cùng của tháng tiếp theo', absent=['không được đóng theo quý'])
        self.check('tôi tự nghỉ ngang không báo trước thì có được lãnh thất nghiệp không', 'khoản 2 Điều 35')
        for question in ('tôi đã rút bảo hiểm xã hội một lần, nay ký hợp đồng đi làm lại 1 năm thì có phải đóng lại bảo hiểm xã hội không',
                         'em mất sổ, đi xin cấp lại thì báo có hai mã bảo hiểm xã hội, giờ dữ liệu của em đã gộp xong chưa',
                         'em nghỉ ốm đủ 30 ngày trong năm, đợt cuối là bệnh thông thường, trước đó có mổ, dưỡng sức tối đa được mấy ngày'):
            with self.subTest(question=question):
                self.assertIsNone(next((rule(question) for rule in LIFE_RULES if rule(question)), None))


if __name__ == '__main__':
    unittest.main()
