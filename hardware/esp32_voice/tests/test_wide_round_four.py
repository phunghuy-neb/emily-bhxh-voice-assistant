"""Vòng 4 hỏi rộng 23/12: câu gần giống câu từng sai ở vòng 3 và các chủ đề chưa hỏi (nghỉ phép, học nghề, ủy quyền, tiền phạt)."""
import re
import unittest

from question_text import clean_question
from tests.test_wide_round_two import RuleCase, facts


class TwoPeopleSpokenTest(RuleCase):


    def test_husband_and_wife_pay(self):
        self.check('vợ lương 9 triệu, chồng lương 12 triệu, vợ sinh thường một bé thì mỗi người được bao nhiêu tiền thai sản',
                   'khoản 1 Điều 59', '54.000.000 đồng', '5.060.000 đồng', '2.500.000 đồng')
        self.check('chồng tôi lương 9 triệu, tôi lương 6 triệu, tôi sinh mổ thì hai vợ chồng được bao nhiêu tiền thai sản', '36.000.000 đồng', '2.625.000 đồng')


class JoblessTest(RuleCase):
    def test_training(self):
        self.check('đi học nghề lúc thất nghiệp thì được hỗ trợ tiền học phí tối đa bao nhiêu', 'Điều 11 Nghị định số 374', '4.500.000 đồng', '1.500.000 đồng', '50.000 đồng')
        self.check('học nghề thất nghiệp có được hỗ trợ tiền ăn không', '50.000 đồng', 'Như vậy, có')

    def test_too_late(self):
        self.check('nghỉ việc ngày 1/8 mà giờ là cuối tháng 12 mới đi làm hồ sơ thất nghiệp thì còn kịp không', 'điểm c khoản 1 Điều 38', 'Như vậy, không kịp', '1/11')
        self.check('nghỉ việc ngày 1/10, giờ là đầu tháng 12 mới nộp hồ sơ thất nghiệp thì còn kịp không', 'còn kịp', '1/1')

    def test_unclaimed_money(self):
        self.check('hết hạn lãnh trợ cấp thất nghiệp mà quên không tới nhận tiền thì có mất không', 'khoản 4 Điều 16 Nghị định số 374', '03 tháng', 'bảo lưu')

    def test_shop_and_pregnancy(self):
        self.check('đang hưởng trợ cấp thất nghiệp mà mở quán bán cà phê nhỏ thì có bị cắt không', 'khoản 1 Điều 19 Nghị định số 374', 'đăng ký hộ kinh doanh')
        self.check('đang lãnh thất nghiệp mà có bầu thì có bị dừng không', 'khoản 4 Điều 41', 'Như vậy, không')

    def test_laid_off(self):
        self.check('công ty cho nghỉ việc vì thu hẹp sản xuất thì tôi được những khoản gì', 'Điều 47 Bộ luật Lao động', 'trợ cấp mất việc làm', 'trợ cấp thất nghiệp')


class WithdrawTest(RuleCase):


    def test_not_the_jobless_fund(self):
        self.check('rút bảo hiểm xã hội một lần có rút luôn tiền bảo hiểm thất nghiệp không', 'Như vậy, không', 'Luật Việc làm')


class PensionTest(RuleCase):
    def test_extra_grant(self):
        self.check('nữ đóng 34 năm về hưu ngoài lương hưu còn được thêm khoản nào', 'khoản 1 và khoản 2 Điều 68', '2 tháng bình quân')

    def test_short_years(self):
        self.check('đủ tuổi hưu mà mới đóng 12 năm thì có mua thêm cho đủ được không', 'còn thiếu 3 năm', 'đóng một lần', absent=['Trong năm 2026, tuổi này là'])
        self.check('đã đủ tuổi hưu mà còn thiếu 5 tháng đóng thì làm sao', 'khoản 7 Điều 33', 'đóng tiếp một lần', '5 tháng')
        self.check('đủ tuổi nghỉ hưu mà còn thiếu 5 tháng thì đóng một lần được không', 'khoản 7 Điều 33', 'Như vậy, có')

    def test_raise(self):
        self.check('lương hưu 5 triệu thì năm nay được tăng bao nhiêu', 'khoản 1 Điều 2 Nghị định số 162', '8%', '400.000 đồng', '5.400.000 đồng')
        self.check('lương hưu 5 triệu thì từ tháng 7 năm 2026 tăng lên bao nhiêu', '5.400.000 đồng')

    def test_someone_else_collects(self):
        self.check('người ủy quyền lĩnh lương hưu thay cần giấy gì', 'điểm d khoản 2 Điều 10', '12 tháng', 'chứng thực')
        self.check('bà yếu quá, con đi lãnh lương hưu thay được không', 'điểm d khoản 2 Điều 10', 'Như vậy, có')

    def test_hamlet_head(self):
        self.check('trưởng thôn đóng bảo hiểm 6 năm giờ nghỉ, 62 tuổi thì có quyền lợi gì', 'Điều 23', 'một lần', 'trợ cấp hằng tháng', absent=['Như vậy, có, trưởng thôn'])


class AccidentTest(RuleCase):


    def test_artificial_leg(self):
        self.check('bị tai nạn lao động phải lắp chân giả thì ai trả tiền', 'Điều 51 Luật An toàn', 'quỹ bảo hiểm tai nạn lao động')


class HealthTest(RuleCase):
    def test_small_bill(self):
        self.check('khám ở bệnh viện huyện hết 300 nghìn thì có phải trả 20% không', 'Điều 17 Nghị định số 188', '379.500 đồng', 'Như vậy, không')

    def test_plain_bill(self):
        self.check('chồng tôi đi khám đúng tuyến hết 5 triệu thì tự trả bao nhiêu', 'khoản 1 Điều 22', '1.000.000 đồng', '80%')

    def test_fight(self):
        self.check('bị thương do đánh nhau vào viện có được bảo hiểm y tế trả không', 'Điều 23', 'Như vậy, có')


class BirthTest(RuleCase):
    def test_jobless_husband(self):
        self.check('chồng không đi làm, vợ đóng bảo hiểm 5 tháng trước khi sinh thì có được tiền thai sản không', 'khoản 2 Điều 50', 'chưa đủ điều kiện', absent=['người chồng được nghỉ'])

    def test_still_tired(self):
        self.check('nghỉ sinh xong còn mệt thì có được nghỉ thêm không, mỗi ngày bao nhiêu tiền', 'khoản 1 Điều 60', '759.000 đồng')


class SickTest(RuleCase):
    def test_long_illness(self):
        self.check('bệnh lao phải nghỉ 4 tháng thì mỗi tháng được bao nhiêu phần trăm lương', '75%', '50%', '55%', '65%')


class LabourTest(RuleCase):
    def test_leave(self):
        self.check('làm đủ 5 năm thì được mấy ngày phép năm', 'Điều 114 Bộ luật Lao động', '13 ngày')
        self.check('làm được 11 năm thì mỗi năm nghỉ phép mấy ngày', '14 ngày')

    def test_fines(self):
        self.check('công ty có được phạt tiền người lao động đi trễ không', 'khoản 2 Điều 127', 'Như vậy, không')


    def test_foreign_company(self):
        self.check('làm ở công ty 100% vốn nước ngoài thì đóng bảo hiểm có khác không', 'khoản 1 Điều 2', 'Như vậy, không')

    def test_raise_in_payment(self):
        self.check('được tăng lương từ 8 lên 10 triệu giữa năm thì tiền đóng bảo hiểm của tôi mỗi tháng thêm bao nhiêu', 'khoản 1 Điều 33', '210.000 đồng')


class OfficeTest(RuleCase):
    def test_reception(self):
        self.check('bảo hiểm xã hội có tiếp dân vào thứ bảy không', 'Điều 8', 'ngày làm việc trong tuần', 'Như vậy, không')


class VoluntaryTest(RuleCase):
    def test_death(self):
        self.check('đóng tự nguyện 16 năm rồi mất thì vợ con được gì', 'Điều 109', '25.300.000 đồng', 'một lần')

    def test_near_poor(self):
        self.check('hộ cận nghèo đóng tự nguyện mức thấp nhất thì tự trả bao nhiêu một tháng', '40%')


if __name__ == '__main__':
    unittest.main()
