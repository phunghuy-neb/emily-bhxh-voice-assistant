"""Vòng 9 hỏi rộng 23/12: đổi cách nói lần nữa cho câu sai ở vòng 8, chú trọng quy tắc cũ chen nhầm vào câu hỏi chuyện khác."""
from tests.test_wide_round_two import RuleCase, facts


class ShopTest(RuleCase):
    def test_owner_of_any_shop(self):
        self.check('em mở tiệm nail có 2 thợ làm quanh năm thì có phải đóng bảo hiểm xã hội cho thợ không', 'khoản 3 Điều 2', 'Như vậy, có')
        self.check('chủ tiệm tạp hóa kê khai thuế chọn đóng mức thấp nhất thì mỗi tháng mất bao nhiêu', 'khoản 4 Điều 33', '632.500')
        self.check('chủ hộ kinh doanh đóng bảo hiểm thì được hưởng thai sản với ốm đau không', 'Điều 4', 'Như vậy, có')

    def test_company_duties(self):
        self.check('xưởng tôi nợ tiền bảo hiểm 45 ngày thì bị tính thêm bao nhiêu phần trăm', 'khoản 1 Điều 40', '0,03%', '1,35%')
        self.check('công ty tạm ngưng sản xuất 6 tháng thì có được khất đóng bảo hiểm không', 'khoản 1 Điều 37', '12 tháng')
        self.check('nhân viên mới vào ngày 5 thì trễ nhất ngày nào phải báo tăng bảo hiểm', 'khoản 1 Điều 28', '30 ngày')
        self.check('nhà máy cắt giảm 50 công nhân vì ít đơn thì công nhân được đền bù những gì', 'khoản 1 Điều 47', 'mất việc', '2 tháng lương')


class SurvivorTest(RuleCase):
    def test_grandchild(self):
        self.check('cháu ngoại 10 tuổi bà nuôi từ nhỏ, bà đang lương hưu thì mất, cháu có được tuất không', 'khoản 2 Điều 86', absent=('62 tuổi', '60 tuổi'))

    def test_a_childs_age_is_not_a_worker(self):
        for question in ('con 8 tuổi, bố đang hưởng lương hưu thì mất, con được gì', 'cháu 12 tuổi mồ côi, ông đang lĩnh lương hưu nuôi cháu'):
            with self.subTest(question=question):
                self.assertNotIn('Điều 169', ' '.join(facts(question)))


class BirthTest(RuleCase):
    def test_husband_speaks(self):
        self.check('vợ em chưa đi làm bao giờ, em đóng bảo hiểm 5 năm, vợ sinh đôi thì em lãnh bao nhiêu một lần', 'khoản 1 Điều 58', '10.120.000')
        self.check('chồng em mới đi làm 4 tháng, em bán rau ngoài chợ, sinh thường thì vợ chồng em được gì', 'Điều 53', '5 ngày', 'chưa đủ 6 tháng')

    def test_left_before_birth(self):
        self.check('em đóng 7 tháng rồi nghỉ hẳn, 4 tháng nữa em sinh thì có tiền thai sản không', 'khoản 2 và khoản 4 Điều 50', 'Như vậy, có')
        self.check('em đóng 6 tháng rồi nghỉ, 8 tháng sau mới sinh thì có được hưởng không', 'khoản 2 và khoản 4 Điều 50', 'chưa đủ')

    def test_baby_died(self):
        self.check('bé sinh ra được 10 ngày thì mất, công ty bảo em đi làm lại luôn có đúng không', 'khoản 1 Điều 53', 'Như vậy, không', '6 tháng', absent=('04 tháng',))

    def test_night_work_before_the_seventh_month(self):
        self.check('bầu 5 tháng mà công ty bắt làm ca đêm thì em có quyền từ chối không', 'khoản 1 Điều 137', 'chưa', 'tháng thứ 7')
        self.check('bầu 4 tháng công ty bắt tăng ca thì có từ chối được không', 'Điều 107', 'Như vậy, có', 'đồng ý')

    def test_an_hour_a_day_until_twelve_months(self):
        self.check('con em 10 tháng rồi thì còn được về sớm một tiếng không', 'khoản 4 Điều 137', 'Như vậy, có')
        self.check('con em 13 tháng thì còn được nghỉ 60 phút cho bú không', 'khoản 4 Điều 137', 'Như vậy, không', '12 tháng')


class SickTest(RuleCase):
    def test_words(self):
        self.check('đi đá banh bị đứt dây chằng phải mổ, nghỉ 2 tháng thì có tiền ốm đau không', 'khoản 1 Điều 42', 'Như vậy, có')
        self.check('con sinh đôi 1 tuổi cùng ốm, mẹ nghỉ 3 ngày thì được tính 6 ngày phải không', 'khoản 3 Điều 5', 'Như vậy, không', '3 ngày')
        self.check('bệnh viện tư cấp giấy nghỉ ốm có đóng dấu thì công ty có được từ chối không', 'khoản 3 Điều 10', 'Như vậy, không', absent=('Như vậy, có',))


class LabourTest(RuleCase):
    def test_get_the_money_back(self):
        self.check('em làm vỡ 2 cái ly, chủ trừ nguyên tháng lương 5 triệu, đòi lại được không', 'khoản 3 Điều 102', 'Như vậy, có', '30%', absent=('Như vậy, không',))

    def test_third_contract(self):
        self.check('ký hợp đồng 1 năm hai lần rồi, lần này công ty đưa hợp đồng 6 tháng thì có hợp lệ không', 'khoản 2 Điều 20', 'Như vậy, không')

    def test_keeping_papers(self):
        self.check('xin vào nhà hàng họ giữ căn cước bản gốc và bắt cọc 2 triệu, vậy có được không', 'Điều 17', 'Như vậy, không', 'giấy tờ')

    def test_young(self):
        self.check('con gái 13 tuổi muốn đi bưng bê quán chè phụ mẹ, có được không', 'Điều 145', 'công việc nhẹ')
        self.check('em 16 tuổi được làm tối đa mấy tiếng một ngày', 'khoản 2 Điều 146', '8 giờ', '40 giờ')

    def test_leave_for_part_of_a_year(self):
        self.check('làm được 7 tháng thì có mấy ngày phép', 'khoản 2 Điều 113', '7 ngày')


class CardTest(RuleCase):
    def test_transfer_paper_by_illness(self):
        self.check('giấy chuyển viện ung thư ký tháng 3 giờ là tháng 12 thì còn dùng được không', 'khoản 2 Điều 12', 'Như vậy, có', '1 năm')

    def test_child_born_late_in_the_year(self):
        self.check('bé nhà em sinh tháng 11 năm 2020 thì thẻ trẻ em hết hạn lúc nào', 'điểm b khoản 2 Điều 13', '30/11/2026')
        self.check('con tôi sinh tháng 4 năm 2021 thì thẻ trẻ em dùng tới khi nào', 'điểm a khoản 2 Điều 13', '30/9/2027')

    def test_relatives(self):
        self.check('bố em là thương binh thì con có được cấp thẻ bảo hiểm y tế không', 'điểm k khoản 3 Điều 12')
        self.check('mẹ liệt sĩ đi viện thì có phải trả đồng nào không', 'điểm a khoản 1 Điều 22', '100%')
        self.check('con trai đi nghĩa vụ quân sự thì bố mẹ ở nhà có được thẻ bảo hiểm y tế không', 'điểm l khoản 3 Điều 12', 'Như vậy, có')

    def test_surgery_on_request(self):
        self.check('sinh mổ dịch vụ thì bảo hiểm y tế có trả không', 'khoản 1 Điều 20', 'chênh lệch')


class HurtTest(RuleCase):
    def test_words(self):
        self.check('đi làm bằng xe đạp, tạt vào đổ xăng cho vợ rồi bị xe đụng, có được coi là tai nạn lao động không', 'khoản 1 Điều 45', 'hợp lý')
        self.check('thợ hồ thử việc ngày thứ 3 rơi giàn giáo gãy chân, chủ có phải lo không', 'khoản 2 Điều 70', 'Như vậy, có')
        self.check('em bị máy cắt đứt ngón tay do em không đeo găng, công ty nói lỗi em nên không đền, đúng không', 'khoản 5 Điều 38', 'Như vậy, không', '40%')
        self.check('giám định 30% do tai nạn lao động thì nhận một cục hay lãnh hằng tháng', 'khoản 1 Điều 48', 'một lần', absent=('Điều 70',))


class PensionTest(RuleCase):
    def test_voluntary_rate_has_its_own_article(self):
        self.check('đóng 15 năm tự nguyện thì nam được bao nhiêu phần trăm', 'Điều 99', '40%', absent=('Điều 66',))

    def test_keep_paying(self):
        self.check('tôi năm nay 60 tuổi, đã đóng bảo hiểm xã hội được 14 năm, vậy tôi có thể đóng tiếp để đủ chế độ hưởng lương hưu không',
                   'Như vậy, có', 'bảo hiểm xã hội tự nguyện', '1 năm')


class NotThisQuestionTest(RuleCase):
    def test_close_but_different(self):
        for question, wrong in (
            ('bầu 8 tháng công ty bắt làm ca đêm có được không', 'chưa'),
            ('làm được 7 năm thì có mấy ngày phép', '7 ngày phép'),
            ('em 16 tuổi đi làm có phải đóng bảo hiểm không', '40 giờ'),
            ('con em 10 tháng bị sốt, em nghỉ được mấy ngày', '60 phút'),
            ('chồng em là công nhân, thẻ bảo hiểm y tế của em hết hạn thì sao', 'đang tại ngũ'),
            ('tiệm vàng bán bảo hiểm nhân thọ có đáng tin không', 'chủ quán phải đóng'),
            ('đóng tự nguyện 14 năm thì mất, gia đình được gì', 'Như vậy, có, đóng tiếp'),
        ):
            with self.subTest(question=question):
                self.assertNotIn(wrong, ' '.join(facts(question)))


class WhoIsSpeakingTest(RuleCase):
    def test_months_of_the_wife_are_not_the_husbands(self):
        self.assertNotIn('chồng được nghỉ', ' '.join(facts('chồng thất nghiệp, tôi đóng được 4 tháng thì sinh, có được gì không')))
        self.check('vợ tôi không đi làm, tôi đóng tự nguyện 3 năm, vợ sinh con thì tôi có được tiền không', 'Điều 94', '2.000.000 đồng', absent=('5.060.000',))

    def test_job_that_may_be_heavy_for_women(self):
        self.check('nữ công nhân may 53 tuổi đóng 25 năm muốn nghỉ hưu sớm mà không giảm lương thì cần gì', 'điểm b khoản 1 Điều 64', '52 tuổi', 'có trong danh mục')

    def test_back_to_work_early(self):
        self.check('em sinh bé được 3 tuần thì bé mất, em có phải đi làm lại sớm không', 'Như vậy, không, bạn không phải đi làm lại sớm')
