"""Vòng 5 hỏi rộng 23/12: câu na ná câu sai ở vòng 4 và các chủ đề mới (tử tuất, tai nạn, bộ đội, thẻ khi nghỉ việc)."""
import unittest

from adaptive_rag import _FACT_LAW
from question_text import clean_question
from tests.test_wide_round_two import RuleCase, facts


class JoblessTest(RuleCase):
    def test_still_in_time(self):
        self.check('nghỉ việc từ 10/9, giờ đầu tháng 12 thì còn làm hồ sơ thất nghiệp được không', 'còn kịp', '10/12')
        self.check('nghỉ làm ngày 5/7 mà nay đã tháng 11 rồi thì xin trợ cấp thất nghiệp được nữa không', 'Như vậy, không kịp', '5/10')

    def test_cut_staff(self):
        self.check('công ty cắt giảm nhân sự vì khó khăn thì phải bồi thường cho tôi mấy tháng lương', 'khoản 1 Điều 47', 'mỗi năm', '2 tháng')
        self.check('công ty chuyển đi tỉnh khác, tôi không đi theo nên nghỉ thì có được thất nghiệp không', 'Điều 38 Luật Việc làm', 'Như vậy, có', '12 tháng')

    def test_refused_and_unpaid(self):
        self.check('tôi bị công ty nợ lương 3 tháng nên nghỉ luôn không báo thì có được trợ cấp thất nghiệp không', 'điểm b khoản 2 Điều 35', 'Như vậy, có')
        self.check('đủ điều kiện về hưu mà nghỉ việc thì có được lãnh thất nghiệp không', 'hồ sơ hưởng lương hưu', absent=['khiếu nại'])
        self.check('bị từ chối hồ sơ thất nghiệp thì khiếu nại ở đâu', 'khoản 2 Điều 51', 'khiếu nại lần đầu')
        self.check('tháng trước khi nghỉ công ty nợ bảo hiểm thì tôi có được thất nghiệp không', 'khoản 7 Điều 33', 'công ty phải')


class WithdrawTest(RuleCase):
    def test_reasons(self):
        self.check('con tôi bị ung thư máu, tôi có được rút bảo hiểm một lần để lo cho con không', 'điểm c khoản 1 Điều 70', 'Như vậy, không')
        self.check('bị suy thận chạy thận thì có rút một lần được ngay không', '81%', 'khoản 1 Điều 70')
        self.check('đi xuất khẩu lao động Nhật có được rút một lần vì ra nước ngoài không', 'định cư', 'Như vậy, không')
        self.check('tôi bị ung thư, có được rút bảo hiểm một lần để lo cho con không', 'Như vậy, có')

    def test_after(self):
        self.check('rút một lần thì mất thẻ bảo hiểm y tế không', 'Như vậy, không')
        self.check('rút một lần có phải ra tận nơi đăng ký thường trú không', 'khoản 2 Điều 79', 'cơ quan bảo hiểm xã hội')


class HealthTest(RuleCase):

    def test_eyes(self):
        self.check('cận thị mổ mắt laser có được bảo hiểm y tế trả không', 'khoản 7 Điều 23', 'Như vậy, không', '18 tuổi')

    def test_card(self):
        self.check('nghỉ việc rồi thẻ bảo hiểm y tế còn dùng được tới khi nào', 'khoản 4 Điều 16', '90 ngày')
        self.check('mất điện thoại không mở được VssID thì đi khám bằng gì', 'khoản 1 Điều 37 Nghị định số 188', 'căn cước')
        self.check('sinh viên năm cuối ra trường thì thẻ bảo hiểm y tế còn hạn tới bao giờ', 'khoản 8 Điều 13 Nghị định số 188', '31/12')
        self.check('hết tiền không đóng tiếp bảo hiểm y tế hộ gia đình 2 tháng thì mất 5 năm liên tục không', '90 ngày', 'Như vậy, không mất')


class BirthTest(RuleCase):
    def test_father_later(self):
        self.check('sinh con xong được 1 tháng thì chồng mới nghỉ thai sản có được không', 'khoản 3 Điều 53', '60 ngày', 'Như vậy, có')
        self.check('vợ sinh được 3 tháng rồi chồng mới xin nghỉ thai sản có được không', '60 ngày', 'Như vậy, không')

    def test_before_birth(self):
        self.check('tôi xin nghỉ trước sinh 2 tháng được không', 'khoản 1 Điều 139', '2 tháng', 'Như vậy, có')
        self.check('xin nghỉ trước sinh 3 tháng có được không', 'Như vậy, không')


class PensionTest(RuleCase):
    def test_raise(self):
        self.check('mẹ tôi nghỉ hưu từ 1993 lương hưu 3 triệu 1 thì có được tăng thêm nữa không', 'khoản 2 Điều 2 Nghị định số 162', '300.000 đồng', '3.648.000 đồng')

    def test_raise_already_counted(self):
        self.check('Tôi thuộc nhóm được tăng thêm lương hưu do nghỉ trước năm 1995. Sau tăng 8%, tôi đang hưởng 3.600.000 đồng/tháng. Mức hưởng cuối cùng là bao nhiêu?', '3.800.000 đồng một tháng')

    def test_moving(self):
        self.check('đang nhận lương hưu mà chuyển sang tỉnh khác ở thì nhận tiền thế nào', 'Điều 82', '5 ngày làm việc')
        self.check('người hưởng lương hưu ra nước ngoài thăm con 1 năm thì có được nhận tiếp không', 'Điều 75', 'Như vậy, có')

    def test_when_and_how_much(self):
        self.check('chưa đủ tuổi mà đóng đủ 30 năm thì có được về hưu luôn không', 'khoản 1 Điều 64', 'Như vậy, không')
        self.check('đủ tuổi hưu mà công ty vẫn muốn giữ lại làm thì có được vừa lương vừa lương hưu không', 'khoản 2 Điều 149', 'Như vậy, có')
        self.check('nữ đóng 30 năm rồi thì có nên đóng thêm nữa không', '75%', '0,5 tháng')
        self.check('lương hưu tính theo lương những năm cuối hay cả quá trình', 'Điều 72', 'toàn bộ')
        self.check('chủ tịch công đoàn công ty nói lương hưu tối thiểu bằng lương cơ sở, có đúng không', 'khoản 11 Điều 141', '20 năm', '2.530.000 đồng')

    def test_soldier_and_teacher(self):
        self.check('đi bộ đội 3 năm rồi về làm công nhân, thời gian bộ đội có được tính hưu không', 'điểm đ khoản 1 Điều 2', 'Như vậy, có')
        self.check('giáo viên nghỉ hưu có phụ cấp thâm niên thì tính lương hưu có gồm không', 'điểm a khoản 1 Điều 31', 'Như vậy, có')


class SurvivorTest(RuleCase):
    def test_children(self):
        self.check('chồng mất khi đang đi làm, con 10 tuổi được hưởng tuất đến năm bao nhiêu tuổi', 'điểm a khoản 2 Điều 86', '18 tuổi', '1.265.000 đồng')
        self.check('hai con dưới 18 tuổi và vợ cùng hưởng tuất được không', 'Điều 87', '4 người', 'Như vậy, có')

    def test_no_family_and_suicide(self):
        self.check('người chết không có thân nhân thì tiền bảo hiểm ai nhận', 'điểm d khoản 2 Điều 88', 'thừa kế')
        self.check('mất do tự tử thì gia đình có được tiền tuất không', 'Như vậy, có', '12 tháng')

    def test_social_pension(self):
        self.check('đang hưởng trợ cấp hưu trí xã hội mà mất thì có tiền mai táng không', 'khoản 3 Điều 22', 'Như vậy, có', absent=['25.300.000 đồng'])


class AccidentTest(RuleCase):

    def test_after_leaving_is_not_a_break(self):
        self.assertNotIn('giờ nghỉ tại công ty', ' '.join(facts('tôi bị tai nạn lao động ở công ty, giờ nghỉ việc rồi thì tự nộp hồ sơ lấy tiền thương tật được không')))

    def test_when_it_counts(self):
        self.check('đang nghỉ trưa trong công ty bị ngã cầu thang thì có phải tai nạn lao động không', 'khoản 1 Điều 45', 'Như vậy, có')
        self.check('bệnh nghề nghiệp phát hiện sau khi đã nghỉ việc 1 năm thì có được hưởng không', 'khoản 2 Điều 46', 'Như vậy, có')
        self.check('giám định lại tỷ lệ thương tật khi vết thương tái phát được không', 'Điều 47', '24 tháng', 'Như vậy, có')


class LabourTest(RuleCase):
    def test_pay(self):
        self.check('đi trễ bị sếp trừ 200 nghìn có đúng luật không', 'khoản 2 Điều 127', 'Như vậy, không')
        self.check('làm tăng ca ngày tết được trả lương mấy lần', 'khoản 1 Điều 98', '300%')
        self.check('làm thêm giờ ngày chủ nhật được trả bao nhiêu phần trăm', 'được trả ít nhất 200%', 'ngày lễ, tết ít nhất 300%')
        self.check('mang thai có bị cho nghỉ việc không', 'khoản 3 Điều 137', 'Như vậy, không')


class JoiningTest(RuleCase):
    def test_who(self):
        self.check('người 65 tuổi đi làm bảo vệ có phải đóng bảo hiểm xã hội không', 'Điều 2', 'lương hưu')
        self.check('giám đốc không hưởng lương có phải đóng bảo hiểm xã hội không', 'điểm n khoản 1 Điều 2', 'Như vậy, có')
        self.check('chủ hộ kinh doanh nộp thuế khoán có phải đóng bảo hiểm xã hội không', 'khoản 2 Điều 3 Nghị định số 158', '01/7/2029')

    def test_other_questions_keep_their_answer(self):
        self.check('đóng bảo hiểm xã hội tối thiểu bao nhiêu năm để được hưởng lương hưu', '15 năm', absent=['khoản 11 Điều 141'])
        self.check('chậm đóng bảo hiểm xã hội bị phạt bao nhiêu phần trăm', '12% đến 15%')
        self.check('đang hưởng lương hưu đi làm thêm công ty có bị cắt lương hưu không', 'Như vậy, không')
        self.check('người nước ngoài đã 63 tuổi sang Việt Nam làm việc có phải đóng bảo hiểm xã hội bắt buộc không', 'điểm b khoản 2 Điều 2', 'Như vậy, không')


if __name__ == '__main__':
    unittest.main()
