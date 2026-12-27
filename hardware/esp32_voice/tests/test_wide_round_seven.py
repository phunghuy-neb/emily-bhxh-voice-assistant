"""Vòng 7 hỏi rộng 23/12: câu na ná câu sai ở vòng 6 và các chuyện giờ làm, nghỉ lễ, hợp đồng, tuất, viện phí, tự nguyện, thất nghiệp."""
import re

import asked_labour
from adaptive_rag import _FACT_LAW
from tests.test_wide_round_two import RuleCase, facts


class LumpSumTest(RuleCase):
    def test_the_sick_person_is_a_relative(self):
        for question in ('bố bị ung thư, tôi nghỉ việc nuôi bố thì tôi rút bảo hiểm một lần luôn được không', 'mẹ em mắc bệnh ung thư, em muốn rút bảo hiểm một lần để chữa cho mẹ được không'):
            self.check(question, 'điểm c khoản 1 Điều 70', 'Như vậy, không', '12 tháng')
        self.check('tôi bị ung thư thì rút bảo hiểm một lần ngay được không', 'điểm c khoản 1 Điều 70', 'Như vậy, có')

    def test_not_long_enough(self):
        self.check('nghỉ việc 10 tháng rồi rút bảo hiểm một lần được chưa', 'điểm đ khoản 1 Điều 70', 'chưa được', 'thêm 2 tháng')
        self.check('em bắt đầu đóng từ tháng 8/2025, nghỉ việc đủ năm thì có được rút một lần không', 'điểm đ khoản 1 Điều 70', 'Như vậy, không', '01/7/2025')

        self.check('nghỉ việc được 6 tháng rồi, đóng 7 năm từ 2018, muốn rút 1 lần được không, được bao nhiêu tiền', 'điểm đ khoản 1 Điều 70', 'thêm 6 tháng', '14 tháng')

    def test_years_already_taken_out(self):
        self.check('đã rút một lần năm 2019, giờ đi làm lại thì có được tính cả thời gian cũ không', 'khoản 3 Điều 70', 'Như vậy, không')


class SurvivorTest(RuleCase):
    def test_who_gets_it(self):
        self.check('con 25 tuổi bị bại não mất 90% sức lao động, bố mất thì được tuất tới khi nào', 'điểm b khoản 2 Điều 86', 'được hưởng tuất hằng tháng', 'không giới hạn tuổi')
        self.check('vợ 45 tuổi thất nghiệp, chồng mất thì vợ có được tuất hằng tháng không', 'điểm c khoản 2 Điều 86', 'Như vậy, không', '45 tuổi')
        self.check('bố mẹ vợ sống chung với tôi, tôi mất thì ông bà có được tiền tuất tháng không', 'điểm d khoản 2 Điều 86', 'Như vậy, có', 'nuôi dưỡng')

    def test_lump_instead_of_monthly(self):
        self.check('không lấy tuất hằng tháng mà lấy một cục được không', 'điểm c khoản 2 Điều 88', 'quyền chọn', absent=('Điều 70',))
        self.check('đóng 8 năm thì mất, gia đình được nhận gì', 'điểm a khoản 2 Điều 88', 'tuất một lần', '16 tháng')


class PensionTest(RuleCase):
    def test_early_by_loss(self):
        self.check('giám định 72% thì được về hưu trước mấy tuổi', 'khoản 1 Điều 65', 'tối đa 5 tuổi', '2%')
        self.check('suy giảm 85% thì được nghỉ hưu sớm bao nhiêu tuổi', 'khoản 1 Điều 65', 'tối đa 10 tuổi')

    def test_whose_account(self):
        self.check('lương hưu của mẹ gửi vào thẻ của con được không', 'Điều 93', 'Như vậy, không', 'ủy quyền')

    def test_filling_the_gap(self):
        self.check('56 tuổi mới đóng được 9 năm tự nguyện thì có đóng một lần cho đủ được không', 'khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP', 'chưa được', 'thiếu 6 năm')
        self.check('62 tuổi đóng 11 năm rồi thì đóng một lần cho đủ 15 năm được không', 'khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP', 'Như vậy, có', 'thiếu 4 năm')


class SickTest(RuleCase):
    def test_days_and_papers(self):
        self.check('làm 16 năm rồi thì một năm nghỉ ốm được tối đa bao nhiêu ngày', 'khoản 1 Điều 43', '40 ngày')
        self.check('nghỉ ốm xong bao lâu phải nộp giấy cho công ty', 'khoản 1 Điều 48', '45 ngày')
        self.check('đi khám bác sĩ tư có giấy nghỉ ốm thì bảo hiểm có chấp nhận không', 'Thông tư số 25/2025/TT-BYT', 'Như vậy, có')

    def test_two_children_at_once(self):
        self.check('hai con cùng ốm một lúc thì có được tính gấp đôi ngày nghỉ không', 'khoản 3 Điều 5 Thông tư số 12/2025/TT-BNV', 'không tính gấp đôi')

    def test_injury_off_duty(self):
        self.check('đi đá bóng cuối tuần gãy chân thì nghỉ làm có được hưởng ốm đau không', 'điểm b khoản 1 Điều 42', 'Như vậy, có', '75%')


class MaternityTest(RuleCase):
    def test_the_baby_dies(self):
        # Luật 2024 đã bỏ mức 4 tháng và 2 tháng của luật cũ.
        self.check('đẻ con ra bị chết lúc 10 ngày tuổi thì mẹ được nghỉ mấy tháng', 'khoản 1 Điều 53', '6 tháng', absent=('4 tháng', 'việc tang'))

    def test_the_mother_dies(self):
        self.check('mẹ mất sau khi sinh thì ai được hưởng tiếp phần thai sản', 'khoản 5 Điều 53', 'cha của bé')

    def test_husband_pays_too_few_months(self):
        self.check('chồng mới đi làm 4 tháng, vợ không có bảo hiểm sinh con thì có được 5.060.000 không', 'khoản 1 Điều 58', 'Như vậy, không', 'chưa đủ 6 tháng')
        self.check('chồng đóng được 8 tháng, vợ sinh con không có bảo hiểm thì có được trợ cấp một lần không', 'khoản 1 Điều 58', 'Như vậy, có', '5.060.000')


class LabourTest(RuleCase):
    def test_hours_and_holidays(self):
        self.check('làm 8 tiếng thì được nghỉ giữa giờ bao lâu', 'khoản 1 Điều 109 Bộ luật Lao động', '30 phút')
        self.check('một tháng được tăng ca tối đa bao nhiêu giờ', 'Điều 107 Bộ luật Lao động', '40 giờ')
        self.check('quốc khánh được nghỉ mấy ngày', 'khoản 1 Điều 112 Bộ luật Lao động', '2 ngày')
        self.check('tết âm lịch công nhân được nghỉ bao nhiêu ngày', 'khoản 1 Điều 112 Bộ luật Lao động', '5 ngày')

    def test_family_leave(self):
        self.check('con gái cưới thì bố mẹ được nghỉ mấy ngày', 'khoản 1 Điều 115 Bộ luật Lao động', '1 ngày có lương')
        self.check('ông nội mất thì được nghỉ mấy ngày, có lương không', 'khoản 2 Điều 115 Bộ luật Lao động', 'không hưởng lương')
        self.check('bố vợ mất thì tôi được nghỉ mấy ngày', 'khoản 1 Điều 115 Bộ luật Lao động', '3 ngày có lương')

    def test_contract(self):
        self.check('hợp đồng miệng có giá trị không', 'Điều 14 Bộ luật Lao động', 'dưới 1 tháng')
        self.check('ký hợp đồng 1 năm được mấy lần thì phải ký dài hạn', 'điểm c khoản 2 Điều 20 Bộ luật Lao động', 'tối đa 2 lần')
        self.check('công ty bắt đặt cọc 2 tháng lương khi nhận việc có đúng không', 'khoản 2 Điều 17 Bộ luật Lao động', 'Như vậy, không')

    def test_young_worker(self):
        self.check('15 tuổi có được đi làm phục vụ quán cà phê không', 'khoản 2 Điều 143 Bộ luật Lao động', 'Như vậy, có', '40 giờ một tuần')
        self.check('con 12 tuổi có được đi làm thêm không', 'Điều 145 Bộ luật Lao động', 'Như vậy, không')


class InsuranceTest(RuleCase):
    def test_card(self):
        self.check('hiến máu nhiều lần có được cấp thẻ bảo hiểm y tế miễn phí không', 'điểm m khoản 3 Điều 12', 'Như vậy, không')
        self.check('đã hiến thận thì đi khám được bảo hiểm y tế trả bao nhiêu phần trăm', 'điểm m khoản 3 Điều 12', '80%')
        self.check('giấy chuyển viện để 3 tuần rồi còn dùng được không', 'khoản 1 Điều 12 Thông tư số 01/2025/TT-BYT', 'Như vậy, không', '10 ngày làm việc')
        self.check('khám ở trạm y tế xã thì được trả bao nhiêu phần trăm', 'Điều 22', '100%')

    def test_unemployment(self):
        self.check('đang nhận trợ cấp thất nghiệp mà giấu đi làm thì bị gì', 'Nghị định số 283/2026/NĐ-CP', '1.000.000 đồng', '2.000.000 đồng')
        self.check('giúp việc gia đình có được trợ cấp thất nghiệp không', 'khoản 2 Điều 31', 'Như vậy, không')
        self.check('đang ăn trợ cấp thất nghiệp mà đi du học thì có bị cắt không', 'điểm g khoản 4', '12 tháng')

    def test_who_pays(self):
        self.check('công ty phải đóng bao nhiêu phần trăm cho tôi', '21,5%')
        self.check('thuê người giúp việc nhà thì ai đóng bảo hiểm cho họ', 'điểm b khoản 7 Điều 2', 'chủ nhà')
        self.check('14 tuổi có được đóng bảo hiểm xã hội tự nguyện không', 'điểm a khoản 4 Điều 2', 'Như vậy, không', '15 tuổi')
        self.check('mức đóng tự nguyện cao nhất là bao nhiêu một tháng', 'khoản 2 Điều 31', '11.132.000 đồng')


class NotThisQuestionTest(RuleCase):
    """Câu có chữ na ná nhưng hỏi chuyện khác: quy tắc mới không được chen vào."""

    def test_similar_words_other_matter(self):
        for question, wrong in (
                ('công ty không làm hồ sơ ốm đau cho tôi đúng hạn thì bị phạt không', 'bạn phải nộp giấy'),
                ('đi hiến thận cho em gái thì thời gian nghỉ có được trả tiền không', 'cấp thẻ miễn phí'),
                ('giấy bác sĩ cho nghỉ dưỡng thai gồm những loại giấy nào', 'cả thai kỳ 5 lần'),
                ('đã nhận tuất một lần rồi muốn trả lại để chuyển sang nhận hằng tháng được không', 'có quyền chọn nhận tuất một lần'),
                ('con đầu của tôi còn sống, con thứ hai mất lúc hơn một tuổi, giờ sinh tiếp một cháu thì được nghỉ 6 hay 7 tháng', 'không rút ngắn khi con mất'),
                ('tôi đủ điều kiện hưởng thai sản nhưng đã thôi việc trước lúc sinh con, tôi có mất quyền hưởng chế độ thai sản không', 'không rút ngắn khi con mất'),
                ('con tôi 2 tháng tuổi mổ tim nằm ở bệnh viện Nhi đồng 1 mà không có giấy chuyển viện thì được trả bao nhiêu phần trăm', 'xin lại giấy mới'),
                ('tôi bị điện giật ở công trường, hợp đồng miệng không có giấy thì có được bồi thường không', 'hợp đồng miệng chỉ có giá trị'),
                ('tôi đã rút bhxh một lần, chưa hưởng lương hưu, nay ký hợp đồng đi làm lại 1 năm thì có phải đóng lại bhxh không', 'Lương hưu vẫn nhận đủ'),
                ('sinh con rồi con mất, mẹ đủ điều kiện thai sản thì trợ cấp mỗi tháng tính theo tỷ lệ lương nào', 'không rút ngắn khi con mất'),
                ('bị tăng huyết áp mạn tính khám ở trạm y tế có được cấp thuốc không', 'đi công tác')):
            self.check(question, absent=(wrong,))

    def test_what_they_ask_instead(self):
        self.check('công ty nhận giấy ốm rồi thì bao lâu phải nộp cho cơ quan bảo hiểm', 'khoản 2 Điều 48', '7 ngày làm việc', absent=('45 ngày kể từ',))
        self.check('lao động nữ nuôi con dưới 12 tháng có được nghỉ giữa giờ không', 'khoản 4 Điều 137', '60 phút')
        self.check('bố tôi mất khi mới đóng 14 năm 8 tháng, gia đình đóng bù để được tuất hằng tháng được không', 'khoản 7 Điều 33', 'Như vậy, có', '4 tháng')
        self.check('mẹ mất khi đóng 13 năm, con đóng bù cho đủ để hưởng tuất hằng tháng được không', 'khoản 7 Điều 33', 'Như vậy, không', '06 tháng')


class VillageStaffTest(RuleCase):
    def test_names_who_was_asked(self):
        self.check('xã đội trưởng, người hoạt động không chuyên trách ở xã có được đóng bảo hiểm xã hội không', 'điểm k khoản 1 Điều 2', 'Như vậy, có, người hoạt động không chuyên trách')
        self.check('trưởng thôn có phải đóng bảo hiểm xã hội không', 'điểm k khoản 1 Điều 2', 'Như vậy, có, trưởng thôn')


