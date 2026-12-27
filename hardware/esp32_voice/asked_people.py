"""Quy định trả lời theo người hỏi, phần thêm sau vòng 8 của đợt hỏi rộng (23/12): chủ quán, chủ hộ kinh doanh, công ty, sinh viên, trẻ em,
người nước ngoài, thân nhân bộ đội, người bị tai nạn lao động, và các câu kể chuyện dài. Dạng hàng của _SAID giống asked_life."""
import re

from asked_labour import _DIED, _OFF, HEALTH_DECREE, LABOUR, VOLUNTARY
from asked_life import _JOBLESS, _ONCE, HEALTH, HOW_MANY, JOBS, LAW, SAFETY, _has, _said
from money import REFERENCE_LEVEL, vnd

WHERE = 'Thông tư số 01/2025/TT-BYT'
_SHOP = r'\bquán\b|\btiệm\b|cửa hàng|\bshop\b|hộ kinh doanh|\bxưởng\b'
_LEVEL = vnd(REFERENCE_LEVEL)
_LOW_LEVEL = re.compile(r'(?:khuyết tật|suy giảm|mất|giám định|\bdown\b|bại|tâm thần|tàn tật)[^.?!]{0,40}?(\d{2,3}) ?(?:%|phần trăm)|(\d{2,3}) ?(?:%|phần trăm)[^.?!]{0,20}(?:sức|khả năng)', re.I)

_SAID = (
    # ---- Chủ quán, chủ hộ kinh doanh, công ty ----
    ((r'thuê|tuyển|có \d+ (?:người|nhân viên)', _SHOP, r'đóng bảo hiểm|tham gia bảo hiểm', r'có phải|có cần|phải đóng|bắt buộc'), r'triệu|bán thời gian|part|theo giờ|\bca\b|thử việc|y tế|bhyt|thất nghiệp|giúp việc|\d tuổi|bao nhiêu',
     f'Theo điểm a khoản 1 và khoản 3 Điều 2 {LAW}, hộ kinh doanh thuê người làm theo hợp đồng lao động từ đủ 01 tháng thì phải đóng bảo hiểm xã hội bắt buộc cho họ. '
     f'Như vậy, có, chủ quán phải đóng bảo hiểm xã hội cho người làm từ đủ 1 tháng trở lên. Người đang thử việc, hoặc làm bán thời gian lương tháng dưới {_LEVEL} thì không bắt buộc.'),
    ((r'chủ hộ|hộ kinh doanh', r'(?:bao nhiêu|mấy) (?:phần trăm|%)|tỷ lệ', r'đóng|nộp', r'bảo hiểm xã hội|bhxh|bảo hiểm'), r'triệu|y tế|bhyt|\bthuê\b|nhân viên|\bphạt\b|lương hưu',
     f'Theo điểm a khoản 4 Điều 33 {LAW}, chủ hộ kinh doanh đóng 3% vào quỹ ốm đau và thai sản, 22% vào quỹ hưu trí và tử tuất, tính trên mức lương tự chọn. '
     f'Như vậy, chủ hộ kinh doanh đóng 25% mức lương mình chọn. Mức chọn thấp nhất là {_LEVEL}, tức mỗi tháng đóng {vnd(0.25 * REFERENCE_LEVEL)}.'),
    ((r'chủ hộ|hộ kinh doanh', rf'{HOW_MANY}|thấp nhất|mức đóng', r'đóng|nộp', r'bảo hiểm xã hội|bhxh|bảo hiểm'), r'triệu|y tế|bhyt|\bthuê\b|nhân viên|\bphạt\b|thai sản|lương hưu',
     f'Theo điểm a khoản 4 Điều 33 {LAW}, chủ hộ kinh doanh đóng 25% mức lương tự chọn, gồm 3% vào quỹ ốm đau và thai sản, 22% vào quỹ hưu trí và tử tuất. Mức chọn thấp nhất bằng mức tham chiếu {_LEVEL}. '
     f'Như vậy, chủ hộ kinh doanh đóng thấp nhất {vnd(0.25 * REFERENCE_LEVEL)} một tháng. Cao nhất là {vnd(0.25 * 20 * REFERENCE_LEVEL)} một tháng, sau 12 tháng thì được chọn lại mức khác.'),
    ((r'tuyển|mới (?:mở|thành lập)|nhận (?:người|nhân viên)|người mới|nhân viên mới', r'bao lâu|mấy ngày|bao nhiêu ngày|thời hạn|chậm nhất', r'bảo hiểm', r'hồ sơ|đăng ký|\bnộp\b|làm|báo'), r'triệu|thất nghiệp|thai sản|\bốm\b|trả sổ|chốt sổ|nghỉ việc',
     f'Theo khoản 1 Điều 28 {LAW}, công ty phải nộp hồ sơ tham gia bảo hiểm xã hội trong 30 ngày kể từ ngày người lao động thuộc diện đóng bắt buộc. '
     'Như vậy, công ty có 30 ngày để nộp hồ sơ cho người mới tuyển. Quá thêm 60 ngày nữa mà vẫn chưa đăng ký thì bị coi là trốn đóng.'),
    ((r'chậm (?:đóng|nộp)|đóng (?:chậm|trễ|muộn)|nợ', r'bảo hiểm', rf'(?:phạt|nộp thêm|trả thêm|lãi|đóng thêm|chịu)[^.?!]{{0,15}}(?:{HOW_MANY}|thế nào|gì)|{HOW_MANY}[^.?!]{{0,8}}lãi'), r'triệu|tự nguyện|y tế|thai sản|thất nghiệp|\btôi (?:có|bị|được)\b|\bem (?:có|bị|được)\b|lương hưu',
     f'Theo khoản 1 Điều 40 {LAW}, công ty chậm đóng phải đóng đủ số tiền còn thiếu và nộp thêm 0,03% mỗi ngày tính trên số tiền chậm đóng. '
     'Như vậy, công ty phải đóng đủ và nộp thêm 0,03% cho mỗi ngày chậm, chậm 30 ngày là 0,9% số tiền chậm đóng. Ngoài ra còn có thể bị xử phạt hành chính.'),
    ((r'tạm (?:dừng|ngừng|hoãn) (?:đóng|nộp)', r'hưu trí|bảo hiểm|quỹ', rf'{HOW_MANY} tháng|bao lâu|tối đa|được không|có được'), r'triệu|tự nguyện|y tế|bhyt|\btôi\b[^.?!]*nghỉ',
     f'Theo khoản 1 Điều 37 {LAW}, công ty khó khăn phải tạm dừng sản xuất, kinh doanh thì được tạm dừng đóng vào quỹ hưu trí và tử tuất tối đa 12 tháng. '
     'Như vậy, được tạm dừng tối đa 12 tháng, sau đó phải đóng bù đủ các tháng đã dừng. Hạn đóng bù là ngày cuối của tháng liền sau tháng hết tạm dừng.'),
    ((r'cắt giảm|cho nghỉ bớt|giảm (?:người|nhân sự|biên chế)|hết đơn hàng|thu hẹp', r'trợ cấp|bồi thường|trả (?:gì|khoản)|phải trả|được gì'), r'triệu|(?<!công ty )\btôi (?:bị|có|được)\b|(?<!công ty )\bem (?:bị|có|được)\b|\bthai\b|thất nghiệp',
     f'Theo khoản 5 Điều 42 và khoản 1 Điều 47 {LABOUR}, cho nghỉ vì lý do kinh tế thì công ty phải trả trợ cấp mất việc làm cho người đã làm từ đủ 12 tháng. '
     'Như vậy, có, mỗi năm làm việc trả 1 tháng lương, thấp nhất 2 tháng lương, trừ thời gian đã đóng bảo hiểm thất nghiệp. Trước khi cho nghỉ, công ty phải lập phương án sử dụng lao động và trao đổi với công đoàn.'),
    ((r'về hưu|nghỉ hưu|(?:có|nhận|hưởng|đang) lương hưu', r'đi làm|làm (?:bảo vệ|thêm|tiếp|lại)|nhận vào làm|thuê', r'công ty|chủ|đơn vị|nơi làm', r'đóng bảo hiểm|phải đóng', r'có phải|không'), r'tháng tuổi|chưa (?:có |nhận |hưởng )?(?:về hưu|lương hưu)|thai sản|y tế|bhyt|phạt',
     f'Theo điểm a khoản 7 Điều 2 {LAW}, người đang hưởng lương hưu không thuộc diện đóng bảo hiểm xã hội bắt buộc. Theo khoản 3 Điều 168 {LABOUR}, công ty trả thêm cho họ khoản tiền tương đương phần đóng bảo hiểm. '
     'Như vậy, không, công ty không phải đóng bảo hiểm xã hội cho người đã có lương hưu mà trả thêm tiền vào lương. Lương hưu vẫn nhận đủ, không bị cắt vì đi làm.'),
    # ---- Làm tự do ----
    ((r'bán hàng|buôn bán|làm tự do|freelance|chạy (?:xe|grab)|xe ôm|shipper|làm ruộng|nông dân|nội trợ|thợ (?:hồ|xây)|thu mua', r'lương hưu', r'loại (?:nào|gì)|thế nào|ở đâu|đóng gì|làm sao|bằng cách nào'), _OFF + r'|\d{2} tuổi|đóng (?:được|đủ) \d|công ty|y tế|bhyt',
     f'Theo khoản 4 Điều 2 {LAW}, người từ đủ 15 tuổi không thuộc diện bắt buộc thì được đóng bảo hiểm xã hội tự nguyện. Theo Điều 98 Luật này, đủ tuổi và đóng từ đủ 15 năm thì có lương hưu. '
     'Như vậy, bạn đóng bảo hiểm xã hội tự nguyện, mỗi tháng 22% mức thu nhập mình chọn, đủ 15 năm và đủ tuổi thì có lương hưu. Bạn đăng ký ở cơ quan bảo hiểm xã hội hoặc trên Cổng Dịch vụ công.'),
    # ---- Sinh viên, trẻ em ----
    ((r'sinh viên|học sinh', r'khám|chữa', r'ở đâu|chỗ nào|nơi nào|viện nào|đúng tuyến'), _OFF + r'|phần trăm|%|cấp cứu|đổi|nghỉ hè|nghỉ tết|về quê',
     f'Theo khoản 3 Điều 22 {HEALTH}, người thay đổi nơi tạm trú, lưu trú được khám ở cơ sở cấp cơ bản nơi mình đang ở và được trả như đúng nơi đăng ký. '
     'Như vậy, sinh viên khám ở nơi ghi trên thẻ, hoặc ở cơ sở cấp cơ bản gần nơi đang tạm trú để đi học. Khám ở trạm y tế thì được trả 100%. Bạn nhớ đăng ký tạm trú để có căn cứ khi đi khám.'),
    ((r'sinh viên|học sinh|\bem học\b', r'\bquê\b|về nhà|nghỉ hè|nghỉ tết|tỉnh khác', r'khám|chữa|\bviện\b'), _OFF + r'|phần trăm|%|cấp cứu',
     f'Theo khoản 3 Điều 22 {HEALTH}, người thay đổi nơi lưu trú được khám tại cơ sở cấp cơ bản nơi đang ở. Theo khoản 1 Điều 4 {WHERE}, sinh viên học tỉnh khác nghỉ hè, nghỉ lễ, tết về nhà thuộc trường hợp này. '
     'Như vậy, có, sinh viên về quê vẫn được khám và hưởng như đúng nơi đăng ký. Bạn mang thẻ sinh viên, căn cước và cập nhật nơi lưu trú trên VNeID. Khám ở trạm y tế xã thì luôn được trả 100%.'),
    ((r'(?:\bcon\b|\bbé\b|\bcháu\b|\btrẻ\b)', r'(?:5|6|năm|sáu) tuổi|72 tháng|dưới 6 tuổi', r'thẻ', r'(?:tới|đến) (?:khi nào|bao giờ|lúc nào|tháng nào|ngày nào)|khi nào (?:thì )?hết|dùng được (?:tới|đến)'), _OFF + r'|phần trăm|%',
     f'Theo điểm a khoản 2 Điều 13 {HEALTH_DECREE}, trẻ sinh từ ngày 30 tháng 9 trở về trước thì thẻ dùng đến hết ngày 30 tháng 9 của năm trẻ đủ 6 tuổi. Theo điểm b khoản này, trẻ sinh sau ngày đó thì thẻ dùng đến hết tháng trẻ đủ 6 tuổi. '
     'Như vậy, thẻ của bé dùng đến hết ngày 30 tháng 9 của năm bé tròn 6 tuổi, sinh sau ngày 30 tháng 9 thì đến cuối tháng tròn 6 tuổi. Sau đó bé vào lớp 1 thì đóng tiếp theo diện học sinh ở trường.'),
    ((r'kính|máy trợ thính|chân giả|tay giả|răng giả|mắt giả|xe lăn|nạng', r'bảo hiểm y tế|bhyt|\bthẻ\b|bảo hiểm', r'có (?:trả|được)|được (?:trả|không)|chi trả|thanh toán'), _OFF + r'|tai nạn lao động|thủy tinh thể',
     f'Theo khoản 8 Điều 23 {HEALTH}, quỹ không trả cho chân giả, tay giả, mắt giả, răng giả, kính mắt, máy trợ thính và phương tiện trợ giúp vận động. '
     'Như vậy, không, bảo hiểm y tế không trả tiền mua kính, răng giả, máy trợ thính. Tiền khám và điều trị theo chỉ định của bác sĩ thì vẫn được trả theo mức hưởng của thẻ.'),
    ((r'học sinh|sinh viên|\bcon\b|\bbé\b|\bcháu\b', r'\bgãy\b|\bngã\b|\bté\b|trật|chấn thương|bị thương', r'ở trường|đá (?:bóng|banh|cầu)|giờ học|thể dục|sân trường|chơi', r'bảo hiểm y tế|bhyt|\bthẻ\b', r'có (?:được|trả)|được không|được trả|chi trả'), _OFF + r'|tai nạn giao thông|dưới 6|(?<!\d)[1-5] tuổi',
     f'Theo điểm a khoản 1 Điều 21 {HEALTH}, quỹ bảo hiểm y tế trả chi phí khám bệnh, chữa bệnh, kể cả khi bị tai nạn sinh hoạt. Theo khoản 1 Điều 22 Luật này, học sinh được trả 80%. '
     'Như vậy, có, học sinh bị tai nạn được bảo hiểm y tế trả 80% chi phí khi khám đúng quy định, ở trạm y tế xã thì được 100%. Gia đình mang thẻ bảo hiểm y tế hoặc giấy tờ tùy thân của con khi vào viện.'),
    # ---- Người nước ngoài, bộ đội, thân nhân ----
    ((r'người nước ngoài|chuyên gia|(?:người|kỹ sư|lao động) (?:hàn|nhật|trung quốc|mỹ|đài loan|ấn độ|philippines)|quốc tịch', _JOBLESS), _OFF,
     f'Theo khoản 1 Điều 2 và khoản 1 Điều 31 {JOBS}, bảo hiểm thất nghiệp dành cho người lao động là công dân Việt Nam. '
     'Như vậy, không, người nước ngoài làm việc ở Việt Nam không đóng và không hưởng bảo hiểm thất nghiệp. Hợp đồng từ đủ 12 tháng thì họ vẫn phải đóng bảo hiểm xã hội bắt buộc.'),
    ((r'\b(?:vợ|chồng|con|bố|mẹ|thân nhân|người nhà|gia đình)\b[^.?!]{0,12}(?:bộ đội|sĩ quan|quân nhân|lính|công an)|(?:chồng|con|vợ|bố)[^.?!]{0,10}(?:là|làm|đi) (?:bộ đội|sĩ quan|quân nhân|công an|lính)', r'thẻ|bảo hiểm y tế|bhyt'), _OFF + r'|xuất ngũ|phần trăm|%|bao nhiêu',
     f'Theo điểm l khoản 3 Điều 12 {HEALTH}, thân nhân của sĩ quan, quân nhân chuyên nghiệp, binh sĩ đang tại ngũ và của công an được nhà nước đóng bảo hiểm y tế. '
     'Như vậy, có, thân nhân của người đang tại ngũ được cấp thẻ miễn phí nếu không đi làm công ty đóng bảo hiểm. Bạn hỏi đơn vị của người đó để làm thủ tục.'),
    ((r'xuất ngũ|hết nghĩa vụ|đi (?:bộ đội|nghĩa vụ|lính)[^.?!]{0,10}(?:về|xong)|ra quân', _JOBLESS), _OFF + r'|trước khi (?:đi|nhập)|công ty|đã đóng|đóng \d|bảo lưu',
     f'Theo khoản 1 Điều 31 {JOBS}, người đi nghĩa vụ quân sự không thuộc diện đóng bảo hiểm thất nghiệp. Theo khoản 1 Điều 12 Luật này, thanh niên hoàn thành nghĩa vụ quân sự được hỗ trợ đào tạo nghề. '
     'Như vậy, không, thời gian đi nghĩa vụ không có trợ cấp thất nghiệp, nhưng xuất ngũ thì được hỗ trợ học nghề. Trước khi nhập ngũ đã đi làm và đóng bảo hiểm thất nghiệp thì thời gian đó vẫn được giữ để cộng tiếp.'),
    # ---- Tai nạn lao động, bệnh nghề nghiệp ----
    ((r'bụi phổi|điếc nghề|nhiễm (?:độc|chì|hóa chất)|bệnh nghề nghiệp', r'được (?:hưởng |nhận )?(?:chế độ |những )?gì|chế độ gì|quyền lợi|được hưởng'), _OFF + r'|\d ?%|phần trăm|nghỉ việc \d|đã nghỉ',
     f'Theo khoản 1 Điều 46 {SAFETY}, mắc bệnh thuộc danh mục bệnh nghề nghiệp và suy giảm khả năng lao động từ 5% trở lên thì được hưởng chế độ bệnh nghề nghiệp. '
     'Như vậy, được trợ cấp một lần nếu suy giảm từ 5% đến 30%, trợ cấp hằng tháng nếu từ 31% trở lên, công ty còn bồi thường thêm. Bạn yêu cầu công ty cho đi khám bệnh nghề nghiệp rồi giám định mức suy giảm.'),
    ((r'đường (?:đi|về)|đi làm|tan (?:làm|ca)', r'\bghé\b|rẽ|đón con|đưa con|đi chợ|mua đồ', r'tai nạn|tông|va|đâm|\bngã\b|\bté\b'), _OFF + r'|bảo hiểm y tế|viện phí',
     f'Theo điểm c khoản 1 Điều 45 {SAFETY}, tai nạn trên đường từ nhà đến chỗ làm hoặc từ chỗ làm về nhà chỉ được tính khi đi đúng tuyến đường và thời gian hợp lý. '
     'Như vậy, ghé một chút ngay trên tuyến đường đi làm, về đúng giờ thì vẫn được xét là tai nạn lao động. Rẽ sang đường khác hoặc đi lâu quá thì không được tính, khi đó bạn hưởng chế độ ốm đau. Bạn giữ biên bản của công an và giấy ra viện.'),
    ((r'không (?:đội|mang|đeo|mặc|thắt)[^.?!]{0,15}(?:mũ|nón|bảo hộ|dây|găng|kính)|(?:do|vì|lỗi)[^.?!]{0,12}(?:mình|tôi|em|bản thân)', r'tai nạn lao động|\bngã\b|tai nạn', r'công ty', r'trả|bồi thường|trợ cấp|được gì'), _OFF + r'|\d ?%|phần trăm|đường (?:đi|về)|chết|\bmất\b',
     f'Theo khoản 5 Điều 38 {SAFETY}, tai nạn lao động do lỗi của chính người lao động thì công ty vẫn trợ cấp ít nhất bằng 40% mức bồi thường. '
     'Như vậy, có, dù do lỗi của mình thì công ty vẫn phải trợ cấp, ít nhất bằng 40% mức bồi thường thông thường, và trả viện phí, tiền lương lúc điều trị. Quỹ bảo hiểm vẫn trả trợ cấp nếu suy giảm từ 5% trở lên.'),
    ((r'thử việc|học việc|học nghề|tập nghề', r'tai nạn|\bngã\b|bị thương|\bđứt\b|\bgãy\b', r'được (?:hưởng |trả )?gì|có được|ai (?:trả|chịu)|được không|bồi thường|chế độ'), _OFF + r'|\d ?%|phần trăm|đường (?:đi|về)',
     f'Theo khoản 2 Điều 70 {SAFETY}, công ty có trách nhiệm với người học nghề, tập nghề, thử việc bị tai nạn lao động như với người lao động chính thức. '
     'Như vậy, có, công ty vẫn phải trả viện phí, trả đủ lương lúc điều trị và bồi thường hoặc trợ cấp khi suy giảm từ 5% trở lên. Quỹ bảo hiểm thì chưa trả vì thời gian thử việc chưa đóng.'),
    # ---- Trễ hạn nộp hồ sơ ----
    ((r'quên|\btrễ\b|muộn|chậm|quá hạn|giờ mới|bây giờ mới|hơn \d+ tháng', r'nộp', r'giấy ra viện|giấy nghỉ|hồ sơ|giấy khai sinh|giấy ốm|giấy chứng nhận', r'còn (?:được|kịp|nộp)|có được|được không|có sao|thì sao|làm sao'),
     _OFF + r'|thất nghiệp|viện phí|\btuất\b|tự nguyện|công ty (?:nộp|không|chậm|quên)',
     f'Theo khoản 1 Điều 92 {LAW}, nộp hồ sơ ốm đau, thai sản, lương hưu quá thời hạn thì phải giải trình bằng văn bản và gửi kèm khi nộp hồ sơ. '
     'Như vậy, vẫn nộp được, bạn viết thêm một bản giải trình lý do nộp trễ. Hạn đúng là 45 ngày kể từ ngày đi làm lại sau khi nghỉ ốm hoặc nghỉ thai sản, nên bạn nộp càng sớm càng tốt.'),
    # ---- Giấy chuyển viện khi sáp nhập ----
    ((r'(?:giấy|phiếu) chuyển', r'sáp nhập|đổi tên (?:xã|phường|tỉnh)|bỏ (?:huyện|cấp huyện)|nhập (?:xã|tỉnh)'), _OFF,
     f'Theo khoản 2 Điều 12 {WHERE}, bệnh thuộc Phụ lục III, trong đó có đái tháo đường có biến chứng, thì phiếu chuyển cơ sở khám bệnh, chữa bệnh dùng được 01 năm kể từ ngày ký. Bệnh khác thì chỉ 10 ngày làm việc. '
     'Như vậy, giấy chuyển viện còn trong hạn 1 năm thì vẫn dùng được, quy định không bắt làm lại giấy vì sáp nhập xã. Hết 1 năm thì bạn xin giấy mới ở nơi đăng ký khám ban đầu.'),
)

# Dữ kiện cũ chỉ kể chung các nhóm nên hàng này đứng trước.
_FIRST = (
    ((r'liệt sĩ', rf'{HOW_MANY}|phần trăm|%|mức hưởng', r'bảo hiểm y tế|bhyt|khám|\bviện\b|\bthẻ\b'), _OFF + r'|lấy chồng khác|tái giá|đi bước nữa',
     f'Theo điểm a khoản 1 Điều 22 và điểm i khoản 3 Điều 12 {HEALTH}, thân nhân của liệt sĩ được trả 100% chi phí khám chữa bệnh trong phạm vi được hưởng. '
     'Như vậy, cha mẹ, vợ, chồng, con của liệt sĩ được bảo hiểm y tế trả 100% khi khám đúng quy định, thẻ do ngân sách nhà nước đóng.'),
)

_CHOOSE = (r'rút[^.?!]{0,60}(?:hay|hoặc)[^.?!]{0,30}(?:thất nghiệp|bhtn)|(?:thất nghiệp|bhtn)[^.?!]{0,60}(?:hay|hoặc)[^.?!]{0,30}(?:rút|một lần)|cả (?:hai|2)|'
           r'(?:rút|một lần)[^.?!]{0,60}(?:có )?(?:mất|còn)[^.?!]{0,15}thất nghiệp')


def _lump_or_joblessness(text: str) -> str | None:
    """Nghỉ việc nên lấy trợ cấp thất nghiệp hay rút một lần trước: hai khoản tách nhau, nhưng thời điểm khác nhau."""
    if not (_has(_JOBLESS, text) and _has(_ONCE + r'|rút (?:bảo hiểm|bhxh)', text) and _has(_CHOOSE, text)) or _has(_OFF + r'|\bmất\b[^.?!]{0,10}(?:thẻ|sổ)', text):
        return None
    paid = re.search(r'(?:làm|đóng)[^.?!\d]{0,15}(\d{1,2}) năm', text, re.I)
    years = int(paid[1]) if paid else 0
    keep = (f'Bạn đã có {years} năm, đủ 15 năm rồi thì nên giữ để có lương hưu khi đủ tuổi.' if 15 <= years < 20 else
            f'Bạn đã có {years} năm nên không được rút theo diện chờ 12 tháng, cứ giữ để nhận lương hưu.' if years >= 20 else 'Để lại thì sau này đóng tiếp cho đủ 15 năm để có lương hưu.')
    return (f'Theo điểm c khoản 1 Điều 38 {JOBS}, hồ sơ trợ cấp thất nghiệp phải nộp trong 03 tháng kể từ ngày nghỉ việc. Theo điểm đ khoản 1 Điều 70 {LAW}, rút một lần thì phải nghỉ đủ 12 tháng. '
            f'Như vậy, bạn làm trợ cấp thất nghiệp trước, vì chỉ có 3 tháng để nộp hồ sơ, và nhận khoản này không ảnh hưởng tới bảo hiểm xã hội. {keep}')


def _own_letter(text: str) -> str | None:
    """Tự viết đơn nghỉ việc thì còn trợ cấp thất nghiệp không (điểm a khoản 1 Điều 38)."""
    if not (_has(_JOBLESS, text) and _has(r'(?:tự |viết |làm |ký |nộp )[^.?!]{0,10}đơn (?:xin )?(?:nghỉ|thôi)|đơn xin nghỉ', text) and _has(r'có (?:mất|được|còn|bị)|được không|\bmất\b', text)) or \
            _has(r'không báo trước|ngang|tự ý|bỏ việc|công chức', text):
        return None
    return (f'Theo điểm a khoản 1 Điều 38 {JOBS}, chỉ mất trợ cấp thất nghiệp khi tự nghỉ trái pháp luật hoặc đang hưởng lương hưu. Đã đóng từ đủ 12 tháng trong 24 tháng trước khi nghỉ là đủ điều kiện. '
            'Như vậy, không mất, viết đơn xin nghỉ và báo trước đủ ngày vẫn được trợ cấp thất nghiệp. Nhưng nếu công ty cho bạn nghỉ thì đừng tự viết đơn, vì công ty cho nghỉ có thể phải trả thêm trợ cấp mất việc. '
            'Bạn nộp hồ sơ trong 3 tháng kể từ ngày nghỉ.')


def _disabled_child(text: str) -> str | None:
    """Con khuyết tật của người mất: từ 81% thì được tuất hằng tháng không giới hạn tuổi (điểm b khoản 2 Điều 86)."""
    loss = _LOW_LEVEL.search(text)
    if not (loss and _has(rf'\b(?:bố|mẹ|cha|ba|má)\b[^.?!]{{0,45}}(?:{_DIED})', text) and _has(r'\btuất\b|(?:hằng|hàng|mỗi) tháng|trợ cấp', text) and _has(r'\bcon\b|\bcháu\b|\b(?:em|anh|chị) (?:trai|gái)\b|\btôi\b|\bem\b', text)) or \
            _has(r'triệu|tai nạn lao động|(?:bố|mẹ|cha|ba|má) (?:tôi |em )?(?:bị )?suy giảm|tự nguyện', text):
        return None
    rate = int(loss[1] or loss[2])
    said = (f'có, suy giảm {rate}% là từ 81% trở lên nên được hưởng tuất hằng tháng, không giới hạn tuổi, mỗi tháng {vnd(0.5 * REFERENCE_LEVEL)}. Người mất phải đang hưởng lương hưu, hoặc đã đóng bắt buộc từ đủ 15 năm' if rate >= 81
            else f'không, suy giảm {rate}% là chưa đủ 81%, nên con từ đủ 18 tuổi không được tuất hằng tháng. Con chưa đủ 18 tuổi thì vẫn được')
    return f'Theo điểm b khoản 2 Điều 86 {LAW}, con của người mất bị suy giảm khả năng lao động từ 81% trở lên được hưởng trợ cấp tuất hằng tháng. Như vậy, {said}.'


def _begin_late(text: str) -> str | None:
    """Bắt đầu đóng tự nguyện khi đã lớn tuổi có kịp có lương hưu không: cần 15 năm, đủ tuổi thì được đóng một lần tối đa 5 năm còn thiếu."""
    age = re.search(r'\b([3-7]\d) tuổi', text)
    if not (age and _has(r'(?:giờ|nay|bây giờ|mới) (?:mới )?(?:bắt đầu |đi )?(?:đóng|tham gia|mua)|bắt đầu (?:đóng|tham gia)|chưa (?:từng |bao giờ )?đóng', text) and _has(r'lương hưu', text) and _has(r'kịp|có được|được không|có (?:lương hưu )?không|muộn', text)) or \
            _has(r'triệu|(?:đóng|nộp|tham gia)[^.?!\d]{0,20}\d{1,2} (?:năm|tháng)', text):
        return None
    years = int(age[1])
    return (f'Theo khoản 1 Điều 98 {LAW}, đóng từ đủ 15 năm và đủ tuổi nghỉ hưu thì có lương hưu. Theo khoản 1 Điều 7 {VOLUNTARY}, đủ tuổi mà còn thiếu không quá 5 năm thì được đóng một lần cho đủ. '
            f'Như vậy, có, bắt đầu đóng từ {years} tuổi thì {years + 15} tuổi là đủ 15 năm. Muốn nhanh hơn thì đóng đủ 10 năm, đến {years + 10} tuổi, nếu đã đủ tuổi nghỉ hưu thì đóng một lần cho 5 năm còn thiếu.')


def _pension_for_short_payer(text: str) -> str | None:
    """Đã tới tuổi nghỉ hưu, đóng 10 đến dưới 15 năm, hỏi làm sao có lương hưu (khoản 1 Điều 7 Nghị định 159)."""
    age, paid = re.search(r'\b(5[6-9]|6\d) tuổi', text), re.search(r'đóng[^.?!\d]{0,20}(\d{1,2}) năm(?: (\d{1,2}) tháng)?', text, re.I)
    if not (age and paid and _has(r'lương hưu', text) and _has(r'làm (?:sao|gì|thế nào)|cách nào|thế nào|muốn (?:có|được|nhận)', text)) or _has(r'triệu|\bmất\b|chết|\brút\b|trợ cấp hằng tháng', text):
        return None
    lack = 180 - 12 * int(paid[1]) - int(paid[2] or 0)
    woman = _has(r'\bmẹ\b|\bbà\b|\bcô\b|\bdì\b|\bvợ\b|\bnữ\b|\bchị\b', text)
    man = _has(r'\bbố\b|\bông\b|\bcha\b|\bchú\b|\bchồng\b|\bnam\b|\banh\b', text)
    if not (0 < lack <= 60) or woman == man or int(age[1]) < (57 if woman else 62):
        return None
    lacks = ' '.join(part for part in (f'{lack // 12} năm' if lack >= 12 else '', f'{lack % 12} tháng' if lack % 12 else '') if part)
    return (f'Theo khoản 1 Điều 7 {VOLUNTARY}, người đã đủ tuổi nghỉ hưu mà thời gian đóng còn thiếu không quá 5 năm thì được đóng tự nguyện một lần cho đủ 15 năm để hưởng lương hưu. '
            f'Như vậy, còn thiếu {lacks}, đăng ký đóng tự nguyện một lần cho phần thiếu là đủ 15 năm và có lương hưu ngay. Bạn mang sổ bảo hiểm và căn cước đến cơ quan bảo hiểm xã hội.')


def _which_payment(text: str) -> str | None:
    """Suy giảm bao nhiêu phần trăm vì tai nạn lao động thì nhận một lần hay hằng tháng (Điều 48, Điều 49 Luật ATVSLĐ)."""
    loss = re.search(r'(?:suy giảm|mất|giám định|thương tật)[^.?!\d]{0,30}(\d{1,3}) ?(?:%|phần trăm)', text, re.I)
    if not (loss and _has(r'một lần hay|hay (?:hằng|hàng|mỗi) tháng|hay (?:một|1) lần', text)) or _has(_OFF + r'|lương hưu|nghỉ hưu|\btuất\b|\brút\b', text):
        return None
    rate = int(loss[1])
    if rate < 5:
        said = f'suy giảm {rate}% thì chưa được trợ cấp từ quỹ, vì phải từ 5% trở lên'
    elif rate < 31:
        said = f'suy giảm {rate}% thì nhận trợ cấp một lần, phần tính theo mức suy giảm là {vnd((5 + 0.5 * (rate - 5)) * REFERENCE_LEVEL)}, cộng thêm khoản tính theo số năm đóng'
    else:
        said = f'suy giảm {rate}% thì nhận trợ cấp hằng tháng, phần tính theo mức suy giảm là {vnd((0.3 + 0.02 * (rate - 31)) * REFERENCE_LEVEL)} một tháng, cộng thêm khoản tính theo số năm đóng'
    return f'Theo khoản 1 Điều 48 và khoản 1 Điều 49 {SAFETY}, tai nạn lao động suy giảm từ 5% đến 30% được trợ cấp một lần, từ 31% trở lên được trợ cấp hằng tháng. Như vậy, {said}.'


def _pay_every(text: str) -> str | None:
    """Đóng tự nguyện mấy tháng một lần: nói đúng kỳ người ta hỏi (khoản 2 Điều 36)."""
    asked = re.search(r'\b(3|6|12|ba|sáu|mười hai) tháng (?:một|1) lần|(?:theo|mỗi|cả|một|1) (quý|năm)(?: (?:một|1) lần)?', text, re.I)
    if not (asked and _has(r'tự nguyện', text) and _has(r'đóng|nộp', text) and _has(r'được không|có được|có cho', text)) or \
            _has(_OFF + r'|y tế|bhyt|\brút\b|thiếu|lương hưu|đóng thêm|\d{2} năm|(?:nhiều|mấy) năm|trước \d', text):
        return None
    word = (asked[1] or asked[2]).lower()
    months = {'3': 3, 'ba': 3, 'quý': 3, '6': 6, 'sáu': 6}.get(word, 12)
    rest = ', '.join(f'{n} tháng' for n in (3, 6, 12) if n != months)
    return (f'Theo khoản 2 Điều 36 {LAW}, người đóng tự nguyện được chọn đóng hằng tháng, 03 tháng, 06 tháng hoặc 12 tháng một lần, hoặc đóng một lần cho nhiều năm về sau. '
            f'Như vậy, có, bạn được chọn đóng {months} tháng một lần. Cũng có thể đóng hằng tháng, {rest} một lần, hoặc đóng luôn cho nhiều năm về sau với số tiền thấp hơn.')


def _hour_for_the_baby(text: str) -> str | None:
    """Con dưới 12 tháng: mỗi ngày nghỉ 60 phút, hưởng đủ lương (khoản 4 Điều 137)."""
    if not (_has(r'cho (?:con |bé )?bú|vắt sữa|nuôi con (?:nhỏ|dưới)|con (?:được |mới |em |tôi )*(?:\d|1[01]) tháng', text) and _has(r'về sớm|đi muộn|đến muộn|đi trễ|(?:một|1) tiếng|60 phút|(?:một|1) giờ', text) and _has(r'trừ lương|mất lương|có lương|có được|được không', text)) or \
            _has(_OFF + r'|thai sản|bảo hiểm|\bốm\b|tăng ca|làm đêm', text):
        return None
    docked = _has(r'trừ lương|mất lương', text)
    return (f'Theo khoản 4 Điều 137 {LABOUR}, lao động nữ nuôi con dưới 12 tháng tuổi được nghỉ mỗi ngày 60 phút trong thời gian làm việc và vẫn hưởng đủ tiền lương. '
            f'Như vậy, {"không, công ty không được trừ lương" if docked else "có, bạn được nghỉ"}, mỗi ngày bạn có 60 phút để cho con bú, vắt sữa đến khi con đủ 12 tháng tuổi. Muốn dồn vào cuối giờ để về sớm thì thỏa thuận với công ty.')


def _rows(text: str) -> str | None:
    return _said(text, _SAID)


def _more_exact(text: str) -> str | None:
    return _said(text, _FIRST)


PEOPLE_FIRST = (_more_exact, _pay_every, _hour_for_the_baby, _which_payment, _disabled_child, _lump_or_joblessness, _own_letter, _begin_late, _pension_for_short_payer)
PEOPLE_RULES = (_rows,)
