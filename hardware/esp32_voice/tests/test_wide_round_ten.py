"""Vòng 10 của đợt hỏi rộng (23/12): câu gần giống các câu vừa sai ở vòng 9 và các chuyện hằng ngày chưa có kết quả tính sẵn."""
import unittest

from tests.test_wide_round_two import RuleCase, facts


class PayTest(RuleCase):
    def test_late_pay(self):
        self.check('công ty chuyển lương trễ 20 ngày thì có phải đền thêm tiền không', 'khoản 4 Điều 97', 'Như vậy, có', '15 ngày')
        self.check('lương bị chậm 10 ngày thì công ty có phải trả thêm lãi không', 'khoản 4 Điều 97', 'Như vậy, chưa')

    def test_below_the_minimum(self):
        self.check('công ty trả lương thấp hơn lương tối thiểu vùng thì làm gì được', 'khoản 2 Điều 90', '20.000.000 đồng')
        self.check('em làm ở Hà Nội lương 4 triệu 8 có thấp hơn mức tối thiểu không', 'khoản 1 Điều 3 Nghị định số 293', '5.310.000 đồng')

    def test_book_after_leaving(self):
        for question in ('nghỉ việc công ty hẹn 2 tháng mới trả sổ bảo hiểm có đúng không', 'công ty không chịu trả sổ bảo hiểm khi nghỉ thì làm sao'):
            self.check(question, 'khoản 3 Điều 48', 'chốt')

    def test_pushed_to_resign(self):
        self.check('sếp kêu viết đơn tự nguyện nghỉ thì có nên viết không', 'Điều 47', 'không nên')

    def test_contract_ends_while_pregnant(self):
        self.check('đang có bầu mà hết hạn hợp đồng công ty không ký tiếp có được không', 'khoản 3 Điều 137', 'ưu tiên')


class PaidTimeTest(RuleCase):
    def test_sick_most_of_the_month(self):
        self.check('nghỉ ốm 16 ngày trong tháng thì tháng đó có phải đóng bảo hiểm xã hội không', 'khoản 5 Điều 33', 'Như vậy, không')
        self.check('nghỉ ốm 5 ngày trong tháng thì tháng đó có phải đóng bảo hiểm xã hội không', 'khoản 5 Điều 33', 'Như vậy, có')

    def test_companies_add_up(self):
        self.check('đóng bảo hiểm ở công ty A 3 năm, công ty B 5 năm thì có cộng lại không', 'khoản 6 Điều 3', 'Như vậy, có', '8 năm')

    def test_book_is_not_a_pledge(self):
        for question in ('vay tiền bằng sổ bảo hiểm xã hội có được không', 'có người rủ bán sổ bảo hiểm thì có bị sao không', 'cầm sổ bảo hiểm ở tiệm cầm đồ được không'):
            self.check(question, 'khoản 9 Điều 9', 'cấm')

    def test_selling_online(self):
        self.check('bán hàng online ở nhà muốn có lương hưu thì đóng kiểu gì', 'khoản 4 Điều 2', 'tự nguyện')

    def test_commune_helper_has_no_unemployment(self):
        self.check('cán bộ xã không chuyên trách nghỉ việc được bảo hiểm thất nghiệp không', 'khoản 1 Điều 31', 'không chuyên trách', absent=('công chức không đóng',))


class SickTest(RuleCase):
    def test_amount_for_a_hospital_stay(self):
        self.check('nằm viện 10 ngày lương đóng 9 triệu thì bảo hiểm trả bao nhiêu', '2.812.500 đồng')

    def test_common_illness(self):
        self.check('bị covid nghỉ 7 ngày thì có tiền không', 'Điều 42', 'Như vậy, có', '75%')

    def test_father_may_stay(self):
        self.check('con 5 tuổi bị tay chân miệng, bố nghỉ chăm được không hay chỉ mẹ', 'Điều 44', '15 ngày', 'cha')

    def test_note_from_a_private_clinic(self):
        self.assertIn('nghỉ 2 ngày là được 2 ngày', ' '.join(facts('hai đứa nhỏ cùng sốt, mẹ nghỉ 2 ngày thì có được tính 4 ngày không')))


class CardTest(RuleCase):
    def test_eyes(self):
        self.check('cắt mắt cận thị có được bảo hiểm y tế thanh toán không', 'khoản 7 Điều 23', '18 tuổi')

    def test_study_and_work(self):
        self.check('vừa đi học đại học vừa đi làm công ty thì đóng bảo hiểm y tế ở đâu', 'khoản 5 Điều 13', 'công ty')

    def test_wife_of_a_sick_soldier(self):
        self.check('ông em là bệnh binh, bà có được cấp thẻ bảo hiểm y tế miễn phí không', 'điểm k khoản 3 Điều 12', '61%')


class OldAgeTest(RuleCase):
    def test_small_pension_and_the_social_allowance(self):
        self.check('mẹ tôi có lương hưu 400 nghìn một tháng thì có được thêm trợ cấp hưu trí xã hội không', 'điểm b khoản 1 Điều 2 Nghị định số 176', 'Như vậy, có', '500.000 đồng')
        self.check('lương hưu 3 triệu rồi thì có được nhận thêm 500 nghìn trợ cấp người già không', 'điểm b khoản 1 Điều 2 Nghị định số 176', 'Như vậy, không')
        self.check('trợ cấp hưu trí xã hội 500 nghìn có cộng thêm với lương hưu được không', 'điểm b khoản 1 Điều 2 Nghị định số 176', 'Như vậy, không')

    def test_funeral_of_a_voluntary_payer(self):
        self.check('người đang đóng tự nguyện mất thì gia đình được mai táng phí bao nhiêu', 'Điều 109', '25.300.000 đồng', '60 tháng')


class HurtAndJoblessTest(RuleCase):
    def test_learner_hurt(self):
        self.check('đang học việc bị máy ép dập tay thì chủ có phải đền không', 'khoản 2 Điều 70', 'Như vậy, có')

    def test_found_out_too_late(self):
        self.check('nghỉ việc 4 tháng mới biết có trợ cấp thất nghiệp thì còn làm được không', 'điểm c khoản 1 Điều 38', 'Như vậy, không được', '3 tháng')


class ConditionTest(RuleCase):
    def test_how_long_before_the_lump_sum(self):
        # T010 đo 23/12: Gemini nói 12 tháng và ngày 01/7/2025 nhưng bỏ điều kiện chưa đủ 20 năm.
        for question in ('Nghỉ việc bao lâu thì được rút bảo hiểm xã hội một lần?', 'nghỉ làm mấy tháng thì rút được bảo hiểm xã hội một lần'):
            self.check(question, 'điểm đ khoản 1 Điều 70', '12 tháng', 'chưa đủ 20 năm', 'trước ngày 01/7/2025')

    def test_which_pay_counts(self):
        # S001 đo 23/12: thiếu chữ ổn định.
        for question in ('Mức lương làm căn cứ đóng bảo hiểm xã hội, bảo hiểm y tế?', 'tiền lương đóng bảo hiểm xã hội gồm những khoản nào', 'phụ cấp có tính vào lương đóng bảo hiểm không'):
            self.check(question, 'khoản 1 Điều 7 Nghị định số 158', 'phụ cấp lương', 'thường xuyên, ổn định')


class MoreEverydayTest(RuleCase):
    def test_probation(self):
        self.check('thử việc 2 tháng lương 10 triệu mà công ty chỉ trả 7 triệu có đúng không', 'Điều 26', 'Như vậy, không', '8.500.000 đồng')
        self.check('lương chính thức 10 triệu, thử việc trả 9 triệu có đúng luật không', 'Điều 26', 'Như vậy, có', '8.500.000 đồng')
        self.check('thử việc tối đa mấy tháng', 'Điều 25', '60 ngày', '30 ngày')

    def test_holidays(self):
        self.check('tết được nghỉ mấy ngày', 'khoản 1 Điều 112', '5 ngày')

    def test_place_of_treatment(self):
        self.check('muốn đổi nơi khám chữa bệnh ban đầu thì đổi lúc nào', 'khoản 1 Điều 26', '15 ngày đầu của mỗi quý')
        self.check('cấp cứu ở bệnh viện khác tỉnh có được bảo hiểm trả đủ không', 'khoản 5 Điều 22', 'Như vậy, có')
        self.check('về quê ăn tết bị đau bụng đi khám ở huyện thì bảo hiểm trả không', 'khoản 3 Điều 22', 'Như vậy, có')

    def test_working_abroad_still_pays(self):
        self.check('đi xuất khẩu lao động Nhật thì có phải đóng bảo hiểm ở Việt Nam không', 'điểm g khoản 1 Điều 2', 'Như vậy, có')

    def test_pay_five_years_at_once(self):
        self.check('đóng tự nguyện cho cả 5 năm một lần có được không', 'điểm đ khoản 2 Điều 36', 'Như vậy, có')

    def test_after_retiring(self):
        self.check('nữ đóng 32 năm thì có được thêm tiền một lần không', 'Điều 68', 'Như vậy, có', '2 năm', '1 tháng')
        self.check('nam đóng 33 năm thì có được thêm tiền một lần khi nghỉ hưu không', 'Điều 68', 'Như vậy, không', '35 năm')
        self.check('vừa nhận lương hưu vừa đi làm có được không', 'khoản 2 Điều 149', 'Như vậy, có')
        self.check('đang nhận lương hưu có phải đóng bảo hiểm y tế không', 'điểm a khoản 2 Điều 12', 'Như vậy, không')

    def test_most_unemployment_pay(self):
        self.check('bảo hiểm thất nghiệp mỗi tháng tối đa được bao nhiêu', 'khoản 1 Điều 39', '26.550.000 đồng')

    def test_other_ceilings(self):
        for question in ('trần đóng bảo hiểm thất nghiệp ở vùng 1 là bao nhiêu', 'công ty trốn đóng bảo hiểm thất nghiệp thì bị phạt tối đa bao nhiêu'):
            self.assertNotIn('mức cao nhất một tháng', ' '.join(facts(question)))
        self.assertNotIn('Như vậy, có, đi làm', ' '.join(facts('đi làm ở nước ngoài theo hợp đồng thì đóng bảo hiểm xã hội bao nhiêu phần trăm')))

    def test_twins_and_checkups(self):
        self.check('mang thai đôi đi khám có được nghỉ nhiều hơn không', 'khoản 1 Điều 51', 'Như vậy, không', '5 lần')

    def test_sick_child_cap(self):
        self.check('con ốm nghỉ 25 ngày trong năm thì được trả hết không', 'khoản 1 Điều 44', 'Như vậy, không', '20 ngày')

    def test_when_sick_pay_comes(self):
        self.check('tiền ốm đau bao lâu có', 'Điều 48', '7 ngày làm việc')


class VerdictFitsQuestionTest(RuleCase):
    def test_is_it_forbidden(self):
        for question in ('bán sổ bảo hiểm xã hội cho người khác có bị cấm không', 'bán lại sổ bảo hiểm xã hội cho người khác có vi phạm không', 'có người rủ bán sổ bảo hiểm thì có bị sao không'):
            self.check(question, 'khoản 9 Điều 9', 'Như vậy, có, ', absent=('Như vậy, không',))
        self.check('cầm cố sổ bảo hiểm xã hội vay tiền có được không', 'khoản 9 Điều 9', 'Như vậy, không, ')

    def test_allowance_counts(self):
        self.check('phụ cấp chức vụ cố định hàng tháng có tính đóng bảo hiểm xã hội không', 'khoản 1 Điều 7', 'Như vậy, có, ')

    def test_what_to_do_about_the_book(self):
        for question in ('làm 5 năm nghỉ việc mà công ty không chốt sổ, giờ sao đây', 'công ty không chịu trả sổ bảo hiểm khi nghỉ thì làm sao'):
            self.check(question, 'khoản 3 Điều 48', 'phải chốt và trả sổ', absent=('Như vậy, không đúng',))
        for question in ('công ty cũ phá sản không chốt sổ cho em được thì làm thế nào', 'nghỉ việc rồi thì sổ bảo hiểm công ty giữ hay mình giữ',
                         'Tôi đang làm ở công ty mới và phát hiện mình có hai sổ BHXH với các thời gian đóng không trùng nhau. Có được giữ cả hai không?'):
            self.assertNotIn('không đúng, bạn nghỉ việc', ' '.join(facts(question)))


class NotThisQuestionTest(RuleCase):
    def test_other_questions_are_left_alone(self):
        for question, wrong in (('sổ bảo hiểm bị mất thì làm lại ở đâu', 'cầm cố'), ('bán hàng online có 2 nhân viên thì có phải đóng bảo hiểm cho họ không', 'tự nguyện mỗi tháng'),
                                ('hết hạn hợp đồng thì có được trợ cấp thất nghiệp không', 'ưu tiên'), ('lương hưu 3 triệu thì từ tháng 7 được tăng bao nhiêu', 'hưu trí xã hội'),
                                ('đi viện không mang thẻ thì sao', '18 tuổi')):
            with self.subTest(question=question):
                self.assertNotIn(wrong, ' '.join(facts(question)))


if __name__ == '__main__':
    unittest.main()
