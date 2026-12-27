"""Vòng 8 hỏi rộng 23/12: đổi cách nói của các câu đã sửa ở vòng 7, thêm chủ quán, sinh viên, trẻ em, bộ đội, tai nạn lao động, câu kể chuyện dài."""
import re

import asked_people
from adaptive_rag import _FACT_LAW
from tests.test_wide_round_two import RuleCase, facts


class LumpSumWordsTest(RuleCase):
    def test_taking_the_book_out(self):
        self.check('con tôi bị ung thư máu, tôi nghỉ việc theo con đi viện, rút luôn sổ bảo hiểm được chứ', 'điểm c khoản 1 Điều 70', 'Như vậy, không', '12 tháng')

    def test_long_enough(self):
        self.check('tôi nghỉ 14 tháng, đóng 8 năm từ 2015, giờ rút một lần được chưa', 'điểm đ khoản 1 Điều 70', 'Như vậy, có', '14 tháng')
        self.check('em mới vào làm từ tháng 9/2025, giờ nghỉ hẳn, sang năm rút một lần có được không', 'điểm đ khoản 1 Điều 70', 'Như vậy, không', '01/7/2025')
        self.check('nghỉ 13 tháng rồi, đóng được 21 năm, rút một lần được chưa', '20 năm', absent=('Như vậy, có, bạn đã nghỉ',))


class SurvivorWordsTest(RuleCase):
    def test_disabled_child(self):
        self.check('mẹ tôi mất, em gái tôi 22 tuổi bị down giám định mất 85% thì có được tiền tuất tháng không', 'điểm b khoản 2 Điều 86', 'Như vậy, có', '85%', '1.265.000')
        self.check('cháu 19 tuổi khuyết tật nặng 82%, bố đang hưởng lương hưu thì mất, cháu có được trợ cấp hằng tháng không', 'điểm b khoản 2 Điều 86', 'Như vậy, có', absent=('Điều 169',))
        self.check('bố mất, em trai tôi 24 tuổi khuyết tật mất sức 60% có được tuất hằng tháng không', 'điểm b khoản 2 Điều 86', 'Như vậy, không', '81%')

    def test_family_pays_the_rest(self):
        self.check('bố đóng 14 năm 7 tháng thì mất, anh em tôi nộp thêm cho đủ 15 năm được không', 'khoản 7 Điều 33', 'Như vậy, có', '5 tháng')

    def test_short_payer_gets_funeral_money_too(self):
        self.check('em trai tôi mất, đóng được 6 năm, bố mẹ tôi được nhận khoản gì', 'điểm a khoản 2 Điều 88', 'tuất một lần', '25.300.000')


class SickWordsTest(RuleCase):
    def test_days_a_year(self):
        self.check('làm công ty được 31 năm thì mỗi năm nghỉ ốm mấy ngày có tiền', 'khoản 1 Điều 43', '60 ngày')

    def test_late_papers(self):
        self.check('đi làm lại đã 2 tháng mà quên nộp giấy ra viện, giờ nộp còn được không', 'khoản 1 Điều 92', 'vẫn nộp được', 'giải trình', '45 ngày')

    def test_hurt_outside_work(self):
        self.check('leo núi cuối tuần bị trật chân, nghỉ làm 5 ngày có được bảo hiểm trả không', 'khoản 1 Điều 42', 'Như vậy, có')
        self.check('đá cầu ở nhà bị bong gân, nghỉ việc 3 ngày có được hưởng ốm đau không', 'khoản 1 Điều 42', 'Như vậy, có')

    def test_two_children_at_once(self):
        self.check('bé 2 tuổi và bé 5 tuổi cùng bị cúm, mẹ nghỉ 4 ngày thì tính mấy ngày', 'khoản 3 Điều 5', '4 ngày')

    def test_private_clinic(self):
        self.check('bác sĩ phòng khám tư cho nghỉ 3 ngày, công ty bảo giấy đó không dùng được, đúng không', 'giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội', absent=('Điều 37 Nghị định',))


class BirthWordsTest(RuleCase):
    def test_baby_died(self):
        self.check('em sinh bé được 3 tuần thì bé mất, em có phải đi làm lại sớm không', 'khoản 1 Điều 53', 'Như vậy, không', '6 tháng')

    def test_husband_pays(self):
        self.check('chồng em vào công ty được 5 tháng, em ở nhà nội trợ, em sinh thì có được 5 triệu không', 'khoản 1 Điều 58', 'Như vậy, không', '6 tháng')
        self.check('chồng đóng bảo hiểm 3 năm, vợ buôn bán ở nhà sinh mổ thì được trợ cấp một lần bao nhiêu', 'khoản 1 Điều 58', '5.060.000')
        self.check('em gái em mới sinh hôm qua, mổ, chồng nó lái xe công ty đóng bảo hiểm 2 năm, nó thì không đi làm, vậy vợ chồng nó được những gì',
                   'Điều 53', '7 ngày', '5.060.000')

    def test_quit_before_birth(self):
        self.check('em đóng được 8 tháng thì nghỉ vì thai yếu, 3 tháng nữa sinh, có được thai sản không', 'khoản 2 và khoản 4 Điều 50', 'Như vậy, có', '3 tháng')

    def test_overtime_when_pregnant(self):
        self.check('đang bầu tháng thứ 8 mà sếp bắt tăng ca tới 9 giờ tối, em từ chối được không', 'Điều 137', 'Như vậy, có', 'từ chối')

    def test_an_hour_for_the_baby(self):
        self.check('con được 7 tháng, mỗi ngày em xin về sớm một tiếng để cho bú có bị trừ lương không', 'khoản 4 Điều 137', 'Như vậy, không', '60 phút')


class LabourWordsTest(RuleCase):
    def test_too_much_overtime(self):
        self.check('tháng này sếp bắt làm thêm 60 tiếng thì có quá luật không', 'Điều 107', 'Như vậy, có', '40 giờ')

    def test_lunch_break(self):
        self.check('làm ca 12 tiếng có được nghỉ ăn trưa không, bao lâu', 'khoản 1 Điều 109', '30 phút')

    def test_pay_taken_away(self):
        self.check('công ty trừ hết lương tháng vì em làm hỏng máy may, có được không', 'khoản 3 Điều 102', 'Như vậy, không', '30%')

    def test_third_contract(self):
        self.check('hết hợp đồng 1 năm lần thứ hai rồi, công ty bắt ký tiếp 1 năm nữa có đúng không', 'khoản 2 Điều 20', 'Như vậy, không', 'không xác định thời hạn')

    def test_deposit_with_an_amount(self):
        self.check('đi xin việc họ thu 3 triệu tiền cọc đồng phục, trả lại khi nghỉ, có đúng luật không', 'khoản 2 Điều 17', 'Như vậy, không')

    def test_young_worker(self):
        self.check('con 14 tuổi nghỉ hè muốn đi phụ quán ăn thì có được không', 'Điều 145', 'công việc nhẹ')


class CardWordsTest(RuleCase):
    def test_old_transfer_paper(self):
        self.check('giấy chuyển viện ký từ tháng trước giờ mới đi được không', 'khoản 1 Điều 12', 'Như vậy, không', '10 ngày làm việc')
        self.check('tôi bị tiểu đường 6 năm nay, tháng nào cũng lên bệnh viện tỉnh lấy thuốc, giờ sáp nhập xã thì giấy chuyển cũ còn dùng được không', 'khoản 2 Điều 12', '1 năm')

    def test_room_with_an_amount(self):
        self.check('nằm phòng dịch vụ 1 triệu một ngày thì bảo hiểm trả phần nào', 'chênh lệch')

    def test_pupils(self):
        self.check('học sinh bị gãy tay lúc đá bóng ở trường có được bảo hiểm y tế trả không', 'Điều 21', 'Như vậy, có', '80%', absent=('khám thai định kỳ được',))
        self.check('sinh viên trường ở Hà Nội khám ở quê được không', 'khoản 3 Điều 22', 'Như vậy, có')
        self.check('con em 5 tuổi 11 tháng thì thẻ bảo hiểm y tế trẻ em dùng tới khi nào', 'khoản 2 Điều 13', '30 tháng 9')
        self.check('con em cận thị 12 tuổi, bảo hiểm y tế có trả tiền cắt kính không', 'khoản 8 Điều 23', 'Như vậy, không')

    def test_soldiers_and_martyrs(self):
        self.check('vợ bộ đội không có việc làm thì có được cấp thẻ bảo hiểm y tế không', 'điểm l khoản 3 Điều 12', 'Như vậy, có')
        self.check('con liệt sĩ khám bệnh được bảo hiểm y tế trả bao nhiêu', 'điểm a khoản 1 Điều 22', '100%')
        self.check('bộ đội xuất ngũ có được trợ cấp thất nghiệp không', 'khoản 1 Điều 31', 'Như vậy, không', 'học nghề')


class ShopAndCompanyTest(RuleCase):
    def test_shop_owner(self):
        self.check('tôi mở quán phở, thuê 3 người làm theo tháng, có phải đóng bảo hiểm cho họ không', 'điểm a khoản 1 và khoản 3 Điều 2', 'Như vậy, có')
        self.check('chủ hộ kinh doanh đóng bảo hiểm xã hội mỗi tháng thấp nhất bao nhiêu tiền', 'khoản 4 Điều 33', '632.500')

    def test_company(self):
        self.check('công ty tôi mới mở, tuyển người xong thì mấy ngày phải làm hồ sơ bảo hiểm', 'khoản 1 Điều 28', '30 ngày')
        self.check('công ty chậm đóng bảo hiểm 1 tháng thì phải nộp thêm bao nhiêu', 'khoản 1 Điều 40', '0,03%')
        self.check('công ty đang khó khăn muốn tạm dừng đóng vào quỹ hưu trí được mấy tháng', 'khoản 1 Điều 37', '12 tháng')
        self.check('công ty tôi có 200 người thì cho nghỉ bớt vì hết đơn hàng có phải trả trợ cấp gì không', 'khoản 1 Điều 47', 'Như vậy, có', '2 tháng lương')

    def test_pensioner_works_again(self):
        self.check('bố tôi về hưu năm 2020 lương hưu 4 triệu, giờ ông đi làm bảo vệ lương 6 triệu, công ty có phải đóng bảo hiểm cho ông không, lương hưu có bị cắt không',
                   'khoản 7 Điều 2', 'Như vậy, không', 'không bị cắt')


class VoluntaryTest(RuleCase):
    def test_which_one(self):
        self.check('em bán hàng online ở nhà, muốn sau này có lương hưu thì đóng loại nào', 'khoản 4 Điều 2', 'tự nguyện', '15 năm')

    def test_highest(self):
        self.check('làm freelancer thu nhập 20 triệu một tháng thì đóng bảo hiểm tự nguyện cao nhất bao nhiêu', 'khoản 2 Điều 31', '11.132.000')

    def test_every_three_months(self):
        self.check('đóng tự nguyện 3 tháng một lần có được không', 'khoản 2 Điều 36', 'Như vậy, có, bạn được chọn đóng 3 tháng một lần')
        self.check('đóng bảo hiểm tự nguyện cả năm một lần có được không', 'khoản 2 Điều 36', 'Như vậy, có, bạn được chọn đóng 12 tháng một lần')

    def test_starting_late(self):
        self.check('nông dân 48 tuổi giờ mới bắt đầu đóng tự nguyện thì có kịp có lương hưu không', 'khoản 1 Điều 98', 'Như vậy, có', '63 tuổi')
        self.check('mẹ em 57 tuổi, đóng bảo hiểm được 13 năm rồi nghỉ ở nhà trông cháu, giờ muốn có lương hưu thì làm sao', 'khoản 1 Điều 7', 'một lần', '2 năm')


class HurtAtWorkTest(RuleCase):
    def test_lung_disease(self):
        self.check('công nhân đá bị bụi phổi thì được hưởng chế độ gì', 'khoản 1 Điều 46', 'bệnh nghề nghiệp', '31%')

    def test_once_or_monthly(self):
        self.check('ngã giàn giáo suy giảm 35% thì được trợ cấp một lần hay hằng tháng', 'khoản 1 Điều 49', 'hằng tháng', '961.400')
        self.check('tai nạn lao động mất 20% thì nhận một lần hay hằng tháng', 'khoản 1 Điều 48', 'một lần', '31.625.000')

    def test_stop_on_the_way(self):
        self.check('trên đường đi làm ghé đón con rồi bị tông xe thì có phải tai nạn lao động không', 'khoản 1 Điều 45', 'tuyến đường', 'hợp lý')

    def test_own_fault(self):
        self.check('tai nạn lao động do mình không đội mũ bảo hộ thì công ty có trả gì không', 'khoản 5 Điều 38', 'Như vậy, có', '40%')

    def test_on_probation(self):
        self.check('đang thử việc mà bị tai nạn lao động có được hưởng gì không', 'khoản 2 Điều 70', 'Như vậy, có')


class ExactQuestionTest(RuleCase):
    def test_percent_not_amount(self):
        self.check('chủ hộ kinh doanh phải đóng bảo hiểm xã hội bao nhiêu phần trăm', 'khoản 4 Điều 33', 'Như vậy, chủ hộ kinh doanh đóng 25%')

    def test_where_a_student_goes(self):
        self.check('sinh viên quê Nghệ An học Hà Nội khám bệnh ở đâu thì đúng tuyến', 'khoản 3 Điều 22', 'nơi đang tạm trú', absent=('Như vậy, có',))

    def test_any_stop_on_the_way(self):
        self.check('đi làm về ghé chợ mua đồ bị xe tông thì có tính tai nạn lao động không', 'khoản 1 Điều 45', 'tuyến đường', absent=('đón con',))


class LongStoryTest(RuleCase):
    def test_lump_or_joblessness(self):
        self.check('tôi 47 tuổi, làm may 19 năm, tháng trước xưởng đóng cửa, chồng thì chạy xe ôm, hai đứa con còn đi học, giờ tôi nên rút một lần hay lãnh thất nghiệp trước',
                   'khoản 1 Điều 38', 'thất nghiệp trước', '3 tháng', absent=('Đi học trên 12 tháng',))

    def test_own_letter(self):
        self.check('em làm ở siêu thị được 2 năm 3 tháng, lương đóng bảo hiểm 6 triệu, vừa bị cho nghỉ, sếp bảo tự viết đơn nghỉ việc, viết vậy có mất thất nghiệp không',
                   'điểm a khoản 1 Điều 38', 'Như vậy, không mất')

    def test_foreigner(self):
        self.check('người nước ngoài làm ở Việt Nam có đóng bảo hiểm thất nghiệp không', 'khoản 1 Điều 2', 'Như vậy, không')


class NotThisQuestionTest(RuleCase):
    def test_close_but_different(self):
        for question, wrong in (
            ('quán cà phê bị phạt bao nhiêu vì không đóng bảo hiểm cho nhân viên', 'chủ quán phải đóng'),
            ('em làm phụ quán lương 4 triệu thì đóng bảo hiểm bao nhiêu', 'chủ quán phải đóng'),
            ('chủ hộ kinh doanh đóng bảo hiểm được hưởng những chế độ gì', '632.500'),
            ('công ty chậm đóng bảo hiểm thì tôi có được hưởng thai sản không', '0,03%'),
            ('tôi nghỉ không lương 2 tháng thì có tạm dừng đóng bảo hiểm được không', 'tạm dừng tối đa 12 tháng'),
            ('chồng tôi là công nhân, tôi có được cấp thẻ bảo hiểm y tế không', 'đang tại ngũ'),
            ('trước khi đi bộ đội tôi đã đóng thất nghiệp 2 năm, xuất ngũ về có được hưởng không', 'không có trợ cấp thất nghiệp'),
            ('bị tai nạn lao động ở công ty, suy giảm 20% được bao nhiêu tiền', 'nhận trợ cấp một lần hay'),
            ('học sinh sinh con thì có được bảo hiểm y tế trả không', 'học sinh bị tai nạn'),
            ('mẹ em mất, em 20 tuổi còn đi học, có được tuất hằng tháng không', 'suy giảm khả năng lao động từ 81% trở lên được hưởng'),
            ('viết đơn xin nghỉ trước mấy ngày', 'không mất'),
            ('nữ 50 tuổi mới đóng bảo hiểm 10 năm thì sau này có lương hưu không', 'bắt đầu đóng từ 50 tuổi'),
            ('chồng làm công ty 1 năm, vợ không đóng bảo hiểm sinh con thì được trợ cấp một lần bao nhiêu', 'Như vậy, có,'),
            ('con tôi 6 tuổi bị sốt, thẻ hết hạn thì khám thế nào', 'dùng đến hết ngày 30 tháng 9 của năm bé'),
        ):
            with self.subTest(question=question):
                self.assertNotIn(wrong, ' '.join(facts(question)))


class SentenceTest(RuleCase):
    def test_every_row_can_be_read(self):
        for row in (*asked_people._SAID, *asked_people._FIRST):
            with self.subTest(row=row[2][:60]):
                self.assertRegex(row[2], _FACT_LAW)
                self.assertIn('Như vậy, ', row[2])
                for sentence in re.split(r'(?<=[.?!])\s+', row[2]):
                    self.assertLessEqual(len(sentence.split()), 45, sentence)

