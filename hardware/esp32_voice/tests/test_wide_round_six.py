"""Vòng 6 hỏi rộng 23/12: câu na ná câu sai ở vòng 5 và các chuyện thường ngày về thẻ, viện phí, thất nghiệp, tự nguyện, lao động."""
import re

from adaptive_rag import _FACT_LAW
from tests.test_wide_round_two import RuleCase
from query_router import glossary_suffix


class LumpSumTest(RuleCase):
    def test_who_may_take_it_at_once(self):
        self.check('tôi bị lao phổi nặng thì có được rút bảo hiểm một lần luôn không', 'điểm c khoản 1 Điều 70', 'Như vậy, có')
        self.check('bị tiểu đường cắt chân, giám định mất sức 85% thì rút một lần được không', 'điểm d khoản 1 Điều 70', 'Như vậy, có', '81%')
        self.check('giám định suy giảm 70% thì rút một lần ngay được không', 'điểm d khoản 1 Điều 70', 'chưa đủ 81%')
        self.check('sang Hàn Quốc làm 3 năm theo hợp đồng thì có rút hết bảo hiểm được không', 'điểm b khoản 1 Điều 70', 'Như vậy, không', 'định cư')
        self.check('đi theo chồng sang Mỹ ở luôn thì bảo hiểm xã hội của tôi giải quyết sao', 'điểm b khoản 1 Điều 70', 'định cư', 'một lần')


class SurvivorTest(RuleCase):
    def test_child(self):
        self.check('con đang học đại học 19 tuổi thì có được hưởng tuất hằng tháng của bố không', 'điểm a khoản 2 Điều 86', 'Như vậy, không', '18 tuổi')
        self.check('mẹ tôi mất, tôi 16 tuổi, bố còn sống thì tôi được tuất hằng tháng không', 'điểm a khoản 2 Điều 86', 'Như vậy, có', '18 tuổi')
        self.check('con 30 tuổi bị khuyết tật suy giảm 85% thì bố mất có được tuất hằng tháng không', 'điểm b khoản 2 Điều 86', 'Như vậy, có', '81%')

    def test_parents_and_number(self):
        self.check('mẹ già 70 tuổi không lương hưu, con trai mất thì mẹ có được tuất hằng tháng không', 'điểm d khoản 2 Điều 86', 'Như vậy, có', 'nuôi dưỡng')
        self.check('nhà có 5 người đủ điều kiện hưởng tuất hằng tháng thì được mấy suất', 'khoản 2 Điều 87', 'tối đa 4')


class SocialPensionTest(RuleCase):
    def test_died_before_asking(self):
        self.check('bà 78 tuổi chưa làm hồ sơ trợ cấp hưu trí xã hội thì mất, có tiền mai táng không', 'khoản 1 Điều 5 Nghị định số 176/2025/NĐ-CP', 'Như vậy, không', 'văn bản đề nghị')

    def test_back_pay_and_moving(self):
        self.check('đủ 75 tuổi từ năm ngoái mà giờ mới làm đơn thì có được truy lĩnh trợ cấp hưu trí xã hội không', 'khoản 1 Điều 4 Nghị định số 176/2025/NĐ-CP', 'Như vậy, không', 'ký quyết định')
        self.check('chuyển sang xã khác ở thì trợ cấp hưu trí xã hội nhận ở đâu', 'khoản 2 Điều 4 Nghị định số 176/2025/NĐ-CP', 'nơi ở mới')


class PensionTest(RuleCase):
    def test_moving_and_travelling(self):
        self.check('chuyển từ Nghệ An vào Bình Dương ở với con thì lương hưu có phải làm lại hồ sơ không', 'Điều 82', 'văn bản')
        self.check('đang lĩnh lương hưu đi du lịch nước ngoài 3 tháng có bị cắt không', 'khoản 1 Điều 75', 'Như vậy, không bị cắt', absent=('thăm con',))
        self.check('ông tôi có lương hưu, sang Úc thăm cháu nửa năm thì có được nhận tiếp không', 'khoản 1 Điều 75', 'Như vậy, có')

    def test_not_old_enough(self):
        self.check('tôi là nữ 55 tuổi đóng 32 năm rồi, muốn nghỉ hưu ngay có được không', 'Như vậy, chưa được', '57 tuổi')
        self.check('nam 58 tuổi đóng đủ 36 năm có được nghỉ hưu hưởng đủ 75% không', 'Như vậy, chưa được', '61 tuổi 6 tháng')

    def test_extra_years(self):
        self.check('nam đóng 38 năm, bình quân 10 triệu thì được thêm khoản một lần bao nhiêu', 'khoản 2 Điều 68', '15.000.000 đồng')

    def test_fifteen_years_is_not_the_top_rate(self):
        self.check('nghe nói từ nay đóng 15 năm là được hưởng 75% lương phải không', 'khoản 1 Điều 66', 'Như vậy, không', '40%', '45%')

    def test_army_years_missing(self):
        self.check('đi bộ đội 2 năm từ 2018 rồi đi làm, sổ bảo hiểm không thấy 2 năm đó thì làm sao', 'điểm đ khoản 1 Điều 2', 'quyết định xuất ngũ')


class InjuryTest(RuleCase):
    def test_lunch_outside(self):
        self.check('ngã xe lúc đi ăn trưa ngoài quán cách công ty 2 cây số thì có phải tai nạn lao động không', 'khoản 1 Điều 45', 'chưa chắc')

    def test_death_at_work(self):
        self.check('công nhân xây dựng chết do sập giàn giáo, chủ thầu trả gia đình ít nhất bao nhiêu', 'khoản 4 Điều 38', '30 tháng')


class BirthTest(RuleCase):
    def test_father_too_late(self):
        self.check('chồng xin nghỉ thai sản khi con đã được 2 tháng rưỡi có được không', 'khoản 3 Điều 53', 'Như vậy, không', '60 ngày')
        self.check('vợ sinh ngày 1/10 mà ngày 5/12 chồng mới xin nghỉ thai sản thì có được trả tiền không', 'khoản 3 Điều 53', 'Như vậy, không', '65 ngày')
        self.check('vợ sinh ngày 1/10 mà ngày 20/11 chồng mới xin nghỉ thai sản thì có được không', 'khoản 3 Điều 53', 'Như vậy, có')

    def test_months_left_after_birth(self):
        self.check('tôi muốn nghỉ trước sinh 1 tháng, vậy sau sinh còn được nghỉ mấy tháng', 'khoản 1 Điều 139', 'còn 5 tháng')

    def test_money_still_missing(self):
        self.check('nộp giấy khai sinh cho công ty hai tháng rồi chưa có tiền thai sản thì hỏi ai', 'Điều 62', '7 ngày làm việc', 'cơ quan bảo hiểm xã hội')

    def test_job_kept(self):
        self.check('nghỉ thai sản xong quay lại công ty bảo hết việc rồi cho nghỉ có được không', 'Điều 140 Bộ luật Lao động', 'Như vậy, không', 'việc khác')
        self.check('tôi vừa kết hôn, công ty cho nghỉ việc vì sợ tôi sinh con thì đúng không', 'khoản 3 Điều 137', 'Như vậy, không')

    def test_popular_beliefs(self):
        self.check('người ta bảo sinh mổ được nghỉ 7 tháng đúng không', 'khoản 1 Điều 139', 'Như vậy, không', '6 tháng', 'con thứ hai')
        self.check('sinh con thứ ba có được hưởng thai sản không', 'Điều 50', 'Như vậy, vẫn được', 'không giới hạn')
        self.check('nuôi con 8 tháng tuổi thì mỗi ngày mẹ được về sớm mấy phút', 'khoản 4 Điều 137', '60 phút')

    def test_drunk(self):
        self.check('nhậu say ngã phải nằm viện thì có được hưởng chế độ ốm đau không', 'khoản 2 Điều 42', 'không nằm trong')

    def test_fourteen_days(self):
        self.check('nghỉ ốm quá 14 ngày trong tháng thì tháng đó có phải đóng bảo hiểm không', 'khoản 5 Điều 33', 'Như vậy, không')


class WhoPaysTest(RuleCase):
    def test_owner_and_old_worker(self):
        self.check('chủ quán phở có đăng ký kinh doanh nộp thuế kê khai có phải đóng bảo hiểm xã hội không', 'khoản 2 Điều 3 Nghị định số 158', 'Như vậy, có')
        self.check('bác 62 tuổi chưa có lương hưu ký hợp đồng bảo vệ 1 năm thì công ty có phải đóng bảo hiểm không', 'Điều 2', 'vẫn phải đóng')

    def test_late_money(self):
        self.check('công ty nợ 100 triệu tiền bảo hiểm trễ 40 ngày thì phải nộp thêm bao nhiêu', 'khoản 1 Điều 40', '1.200.000 đồng')
        self.check('chậm đóng 250 triệu trong 60 ngày thì công ty bị tính thêm bao nhiêu tiền', 'khoản 1 Điều 40', '4.500.000 đồng')


class JoblessTest(RuleCase):
    def test_who_is_covered(self):
        self.check('công chức xin nghỉ việc có được trợ cấp thất nghiệp không', 'khoản 1 Điều 31', 'Như vậy, không')
        self.check('viên chức bệnh viện công nghỉ việc có được trợ cấp thất nghiệp không', 'khoản 1 Điều 31', 'Như vậy, có', 'hợp đồng làm việc')
        self.check('ký hợp đồng 2 tháng có phải đóng bảo hiểm thất nghiệp không', 'điểm a khoản 1 Điều 31', 'Như vậy, có', '1 tháng')
        self.check('người khuyết tật mất việc có được hưởng trợ cấp thất nghiệp như người khác không', 'Điều 38', 'Như vậy, có')
        self.check('nhà máy cháy nên tôi mất việc thì có được lãnh thất nghiệp không', 'Điều 38', 'Như vậy, có')

    def test_while_on_benefit(self):
        self.check('trung tâm giới thiệu việc mà tôi từ chối hai lần thì có bị cắt trợ cấp không', 'điểm d khoản 4 Điều 41', 'Như vậy, có')
        self.check('vừa lãnh thất nghiệp vừa chạy xe ôm công nghệ có bị thu hồi tiền không', 'điểm a khoản 4 Điều 41', 'hợp đồng lao động')
        self.check('bao lâu thì hết quyền lấy tiền trợ cấp thất nghiệp đã có quyết định', 'khoản 4 Điều 8 Nghị định số 374', '3 tháng')

    def test_two_lengths(self):
        self.check('đóng thất nghiệp 3 năm được mấy tháng, 10 năm được mấy tháng', 'khoản 2 Điều 39', '3 năm được 3 tháng', '10 năm được 10 tháng')

    def test_too_late_by_date(self):
        self.check('nghỉ việc hôm 20/8, nay là 25/11 thì nộp hồ sơ thất nghiệp còn kịp không', 'Như vậy, không kịp', '20/11')


class HealthCardTest(RuleCase):
    def test_which_card(self):
        self.check('đang có thẻ bảo hiểm y tế công ty thì có phải mua theo hộ gia đình nữa không', 'khoản 5 Điều 13', 'Như vậy, không')
        self.check('ở trọ có đăng ký tạm trú thì mua bảo hiểm y tế hộ gia đình ở chỗ trọ được không', 'khoản 7 Điều 2', 'Như vậy, có')
        self.check('đóng bảo hiểm xã hội rồi thì khỏi cần mua bảo hiểm y tế đúng không', 'Điều 12', 'tự nguyện')
        self.check('chồng tôi làm công ty, tôi ở nhà nuôi con thì tôi dùng chung thẻ bảo hiểm y tế của chồng được không', 'Điều 16', 'Như vậy, không')
        self.check('thẻ bảo hiểm y tế ghi sai năm sinh, bệnh viện không cho khám bảo hiểm thì làm thế nào', 'Điều 19', '7 ngày làm việc')
        self.check('cho người khác mượn thẻ bảo hiểm y tế đi khám thì bị gì', 'khoản 2 Điều 20', 'tạm giữ')
        self.check('đang nằm viện thì thẻ hết hạn, có được trả tiếp không', 'khoản 4 Điều 50 Nghị định số 188', 'Như vậy, có', '15 ngày')
        self.check('ngưng đóng bảo hiểm y tế 4 tháng thì mất 5 năm liên tục đúng không', '90 ngày', 'tính lại')

    def test_state_support(self):
        self.check('hộ cận nghèo mua bảo hiểm y tế được nhà nước hỗ trợ bao nhiêu', 'khoản 6 Điều 6 Nghị định số 188', '70%')
        self.check('học sinh được nhà nước hỗ trợ bao nhiêu phần trăm tiền bảo hiểm y tế', 'khoản 6 Điều 6 Nghị định số 188', '50%')
        self.check('hiến thận cho em ruột thì tôi có được cấp thẻ bảo hiểm y tế không, hưởng bao nhiêu phần trăm', 'điểm m khoản 3 Điều 12', '80%')


class HealthPayTest(RuleCase):
    def test_where(self):
        self.check('đi du lịch Đà Nẵng bị ốm thì dùng thẻ bảo hiểm y tế đăng ký ở Hà Nội được không', 'khoản 4 Điều 22', 'cấp cứu', 'nội trú')
        self.check('cấp cứu ở bệnh viện tư không ký hợp đồng bảo hiểm thì có đòi lại tiền được không', 'điểm a khoản 2 Điều 31', 'Như vậy, có')
        self.check('nộp hồ sơ đòi lại tiền viện phí thì bảo hiểm trả lời trong bao nhiêu ngày', 'khoản 3 Điều 56 Nghị định số 188', '25 ngày')
        self.check('tự lên Chợ Rẫy nằm viện không có giấy chuyển thì được trả mấy phần trăm', 'điểm g khoản 4 Điều 22', '40%', '32%')
        self.check('bệnh ung thư lên thẳng tuyến trung ương không cần giấy chuyển có đúng không', 'điểm a khoản 4 Điều 22', 'Như vậy, không cần giấy chuyển')
        self.check('giấy chuyển viện dùng được mấy ngày', 'khoản 1 Điều 12 Thông tư số 01/2025/TT-BYT', '10 ngày làm việc')
        self.check('đi khám ngày chủ nhật có được hưởng bảo hiểm y tế không', 'Điều 46 Nghị định số 188', 'Như vậy, có')

    def test_what(self):
        self.check('bảo hiểm y tế có trả tiền giường dịch vụ không', 'khoản 1 Điều 20 Nghị định số 188', 'chênh lệch')
        self.check('chạy thận nhân tạo mỗi tuần 3 lần có được bảo hiểm y tế trả không', 'khoản 1 Điều 21', 'Như vậy, có')
        self.check('mổ đục thủy tinh thể cho mẹ 70 tuổi bảo hiểm y tế có trả không', 'khoản 1 Điều 21', 'Như vậy, có')
        self.check('nhổ răng khôn có được bảo hiểm y tế trả không', 'Điều 23', 'răng giả')
        self.check('người nuôi bệnh trong viện có được bảo hiểm y tế trả tiền ăn không', 'khoản 1 Điều 21', 'Như vậy, không')
        self.check('tự đi xét nghiệm máu tổng quát dù không bệnh gì thì bảo hiểm y tế có trả không', 'khoản 3 Điều 23', 'Như vậy, không')
        self.check('đóng 5 năm liên tục rồi, năm nay trả quá 6 tháng lương cơ sở thì được gì', 'điểm d khoản 1 Điều 22', '100%', '15.180.000 đồng')
        self.check('nghe nói bảo hiểm y tế trả 100% khi nằm viện tuyến tỉnh đúng tuyến phải không', 'khoản 1 Điều 22', 'Như vậy, không', '80%')


class VoluntaryTest(RuleCase):
    def test_paying(self):
        self.check('bác nông dân hộ nghèo đóng bảo hiểm xã hội tự nguyện được nhà nước hỗ trợ bao nhiêu', 'Điều 5 Nghị định số 159', '50%')
        self.check('người dân tộc thiểu số tham gia tự nguyện được hỗ trợ mấy phần trăm', 'Điều 5 Nghị định số 159', 'Như vậy, người dân tộc thiểu số được hỗ trợ 30%')
        self.check('đóng tự nguyện mỗi năm một lần được không', 'khoản 2 Điều 36', 'Như vậy, có')
        self.check('đang đóng tự nguyện mà đi làm công ty thì đóng loại nào', 'Điều 2', 'bắt buộc', 'cộng')
        self.check('đóng tự nguyện bao lâu thì được lương hưu', 'Điều 98', '15 năm')
        self.check('quên đóng tự nguyện 2 tháng thì có đóng bù được không', 'khoản 3 Điều 36', 'Như vậy, không')


class LabourTest(RuleCase):
    def test_leaving(self):
        self.check('nghỉ việc rồi công ty phải trả hết lương trong bao nhiêu ngày', 'khoản 1 Điều 48', '14 ngày làm việc')
        self.check('trợ cấp thôi việc tính thế nào', 'khoản 1 Điều 46', 'nửa tháng', 'bảo hiểm thất nghiệp')
        self.check('công ty không trả sổ bảo hiểm khi tôi nghỉ thì bị phạt thế nào', 'khoản 3 Điều 48 Nghị định số 283', '2.000.000 đồng', '4.000.000 đồng')
        self.check('tôi bị sa thải vì ăn cắp thì mất hết tiền bảo hiểm đã đóng đúng không', 'Điều 71', 'Như vậy, không')
        self.check('công ty phá sản thì tiền bảo hiểm tôi đóng 10 năm có mất không', 'Điều 71', 'Như vậy, không')

    def test_working(self):
        self.check('bị chuyển sang làm việc khác lương thấp hơn thì công ty làm vậy được không', 'Điều 29', '60 ngày', '85%')
        self.check('đi nghĩa vụ quân sự về công ty có phải nhận lại tôi không', 'Điều 31', 'Như vậy, có', '15 ngày')
        self.check('làm 10 tiếng một ngày có đúng luật không', 'Điều 105', '8 giờ', '48 giờ')
        self.check('làm ca đêm từ 10 giờ tối thì được cộng thêm bao nhiêu phần trăm', 'Điều 98', '30%')


class SearchTest(RuleCase):
    def test_hints(self):
        for question, term in (('công chức có được đóng bảo hiểm thất nghiệp không', 'đối tượng tham gia bảo hiểm thất nghiệp'),
                               ('mổ ruột thừa bảo hiểm y tế có trả không', 'phạm vi được hưởng của người tham gia bảo hiểm y tế'),
                               ('đi nghĩa vụ quân sự về thì công ty có nhận lại không', 'nhận lại người lao động hết thời hạn tạm hoãn'),
                               ('công ty giải thể thì số năm đã đóng bảo hiểm có mất không', 'bảo lưu thời gian đóng bảo hiểm xã hội'),
                               ('bố chuyển vào Nam ở thì lương hưu nhận sao', 'thay đổi nơi nhận lương hưu')):
            with self.subTest(question=question):
                self.assertIn(term, glossary_suffix(question))


class NotThisQuestionTest(RuleCase):
    def test_look_alikes(self):
        self.check('khám sức khỏe định kỳ có được bảo hiểm y tế thanh toán không', absent=('tự đi xét nghiệm',))
        self.check('bố tôi đang lĩnh lương hưu mà trốn đi nước ngoài không khai báo thì lương hưu có bị dừng không', absent=('không bị cắt',))
        self.check('xin xác nhận thời gian đóng bảo hiểm khi công ty phá sản mất bao nhiêu ngày', absent=('không mất, tiền bảo hiểm',))
        self.check('đóng thêm 1 năm tự nguyện thì được không', absent=('12 tháng một lần',))
        self.check('trợ cấp hưu trí xã hội tính từ tháng đủ tuổi hay tháng có quyết định', 'tính từ tháng có quyết định')


class SentenceTest(RuleCase):
    def test_each_sentence_can_be_heard(self):
        import asked_daily
        for rows in (asked_daily._BELIEFS, asked_daily._SAID, asked_daily._SOCIAL_ROWS):
            for _, _, fact in rows:
                self.assertRegex(fact, _FACT_LAW)
                for sentence in re.split(r'(?<=[.?!])\s+', fact):
                    with self.subTest(sentence=sentence[:60]):
                        self.assertLessEqual(len(sentence.split()), 45, sentence)


