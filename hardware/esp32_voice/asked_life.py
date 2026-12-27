"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 3 của đợt hỏi rộng (23/12): các tình huống đời thường ít gặp.
Mỗi hàng của _SAID là một điều hỏi: mọi mẫu trong nhóm đầu phải có, mẫu thứ hai không được có."""
import re

from money import REFERENCE_LEVEL, money_mentions, normalize, salary_vnd, vnd

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
JOBS = 'Luật Việc làm số 74/2025/QH15'
HEALTH = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
SAFETY = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'
DECREE = 'Nghị định số 158/2025/NĐ-CP'
AGES = 'Nghị định số 135/2020/NĐ-CP'
BOOKS = 'Quyết định số 366/QĐ-BHXH'
HOW_MANY = r'(?:bao nhiêu|mấy)'
_WRONG = r'đúng (?:không|ko)|phải không|có đúng'
_JOIN = r'\b(?:đóng|tham gia)\b[^.?!]{0,30}(?:bảo hiểm|bhxh)|(?:bảo hiểm|bhxh)[^.?!]{0,20}\bđóng\b'
_JOBLESS = r'thất nghiệp|bhtn'
_ONCE = r'(?:rút|nhận|hưởng|lấy)[^.?!]{0,35}(?:một|1) lần|(?:một|1) lần[^.?!]{0,20}(?:rút|nhận)'
# Người nhà mắc bệnh chứ không phải người hỏi: "bố tôi bị ung thư, tôi nghỉ việc nuôi bố".
_SICK_KIN = (r'\b(?:bố|mẹ|cha|ba|má|vợ|chồng|con|cháu|ông|bà)\b(?: (?:tôi|em|mình|trai|gái|ruột|đẻ|vợ|chồng|nội|ngoại))* (?:đang |mới |vừa )*(?:bị|mắc|phát hiện)[^.?!]*'
             r'(?:(?:nuôi|chăm|chữa cho|lo cho)|\b(?:tôi|em|mình)\b[^.?!]*(?:rút|nhận|hưởng))')
_DEAD = r'\bmất\b(?! (?:sổ|thẻ|việc|tiền|quyền|bao|mấy|luôn|năm|hết|lương|trợ|thời|giá))|\bchết\b|qua đời'


def _has(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.I))


_SAID = (
    # ---- Đóng, sổ ----
    ((r'thử việc', _JOIN), r'trong hợp đồng|hợp đồng lao động|triệu|bị phạt|trốn|sau (?:khi )?thử việc|thất nghiệp|hết thử việc|tai nạn|tính vào',
     f'Theo khoản 5 Điều 3 {DECREE}, người làm việc theo hợp đồng thử việc không thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc. '
     f'Theo điểm a khoản 1 Điều 2 {LAW}, hợp đồng lao động từ đủ 01 tháng thì phải đóng. '
     'Như vậy, không, ký hợp đồng thử việc riêng thì không phải đóng bảo hiểm xã hội và bảo hiểm thất nghiệp trong thời gian thử việc. Thử việc ghi ngay trong hợp đồng lao động thì vẫn phải đóng.'),
    ((r'theo quý|(?:3|ba|03|6|sáu|06) tháng (?:một|1) lần', r'công ty|doanh nghiệp|đơn vị|hợp tác xã', r'\bđóng\b|\bnộp\b'), r'tự nguyện|bảo hiểm y tế|bhyt|hộ kinh doanh|nước ngoài|\bhạn\b|khi nào|chậm nhất|trước ngày',
     f'Theo khoản 1 Điều 33 {LAW}, chỉ lao động hưởng lương theo sản phẩm, theo khoán ở lĩnh vực nông nghiệp, lâm nghiệp, ngư nghiệp, diêm nghiệp mới được đóng 03 tháng hoặc 06 tháng một lần. '
     'Như vậy, công ty bình thường phải đóng hằng tháng, không được đóng theo quý. Chỉ công ty nông, lâm, ngư, diêm nghiệp trả lương theo sản phẩm, theo khoán mới được đóng theo quý.'),
    ((r'theo quý|(?:3|ba|03|6|sáu|06) tháng (?:một|1) lần', r'công ty|doanh nghiệp|đơn vị|hợp tác xã', r'\bđóng\b|\bnộp\b', r'\bhạn\b|khi nào|chậm nhất|trước ngày'), r'tự nguyện|bảo hiểm y tế|bhyt|hộ kinh doanh|nước ngoài',
     f'Theo điểm b khoản 4 Điều 34 {LAW}, đóng 03 tháng hoặc 06 tháng một lần thì hạn chậm nhất là ngày cuối cùng của tháng tiếp theo ngay sau chu kỳ đóng. '
     'Như vậy, đóng theo quý thì hạn chót là ngày cuối cùng của tháng ngay sau quý đó, chẳng hạn quý một thì đến hết ngày 30/4.'),
    ((r'nghỉ ốm|\bốm\b|nằm viện', r'(?:cả|nguyên|trọn|hết) tháng', r'\bđóng\b'), r'bảo hiểm y tế|bhyt|triệu',
     f'Theo khoản 5 Điều 33 {LAW}, không hưởng lương từ 14 ngày làm việc trở lên trong tháng thì không phải đóng bảo hiểm xã hội tháng đó. '
     'Như vậy, nghỉ ốm cả tháng, không có lương từ 14 ngày làm việc trở lên, thì tháng đó không phải đóng bảo hiểm xã hội. Riêng tháng đầu mới vào làm mà nghỉ ốm thì vẫn phải đóng.'),
    ((r'(?:đóng|nộp|thu)[^.?!]{0,15}(?:thừa|\bdư\b|trùng)', r'lấy lại|hoàn|trả lại|đòi|xin lại|làm sao|thế nào'), r'bảo hiểm y tế|bhyt|\d+ năm',
     f'Theo điểm e khoản 2 Điều 2 {BOOKS}, cơ quan bảo hiểm xã hội trả lại số tiền đóng thừa khi ngừng giao dịch và số tiền đóng trùng cho tổ chức, cá nhân đã nộp. '
     'Như vậy, có, số tiền đóng thừa hoặc đóng trùng được cơ quan bảo hiểm xã hội hoàn trả. Công ty làm hồ sơ điều chỉnh gửi cơ quan bảo hiểm xã hội nơi đang đóng.'),
    ((r'(?:hai|2|nhiều|ba|3) (?:cái |quyển |cuốn |mã )?(?:số |sổ)|(?:hai|2|nhiều) mã', r'\bsổ\b|mã số', r'bảo hiểm|bhxh', r'làm sao|làm gì|thế nào|gộp|được không|xử lý'), r'thẻ|y tế|bhyt|tháng|xong chưa|cấp lại',
     f'Theo điểm e khoản 2.2 Điều 5 {BOOKS}, người có nhiều sổ thì gộp sổ theo phiếu đề nghị gộp sổ bảo hiểm xã hội. Thời gian đóng trùng được hoàn trả. '
     'Như vậy, bạn làm phiếu đề nghị gộp sổ gửi cơ quan bảo hiểm xã hội, để thời gian đóng ở các sổ được cộng về một sổ. Tháng nào đóng trùng thì được trả lại tiền.'),
    ((r'điện tử', r'\bsổ\b', r'giá trị|thay|như (?:sổ|bản) giấy|còn cần|được không'), r'giao dịch|khi nào|bao giờ|ngày nào|tháng nào',
     f'Theo khoản 2 Điều 25 {LAW}, sổ bảo hiểm xã hội được cấp bằng bản điện tử, bản giấy và có giá trị pháp lý như nhau. '
     'Như vậy, có, sổ điện tử và sổ giấy có giá trị pháp lý như nhau. Cần bản giấy thì bạn yêu cầu cơ quan bảo hiểm xã hội cấp.'),
    ((r'điện tử', r'\bsổ\b', r'khi nào|bao giờ|ngày nào|tháng nào'), r'giao dịch',
     f'Theo khoản 2 Điều 25 {LAW}, sổ bảo hiểm xã hội bản điện tử được cấp chậm nhất là ngày 01/01/2026. '
     'Như vậy, chậm nhất từ ngày 01/01/2026 thì sổ bảo hiểm xã hội được cấp bằng bản điện tử. Bản giấy chỉ cấp khi bạn yêu cầu.'),
    ((r'người (?:nước ngoài|hàn|nhật|trung quốc|đài loan|mỹ|anh|pháp|ấn độ)|chuyên gia', r'nội bộ', _JOIN), r'y tế',
     f'Theo khoản 2 Điều 2 {LAW}, người nước ngoài có hợp đồng xác định thời hạn từ đủ 12 tháng phải đóng bắt buộc, trừ trường hợp di chuyển trong nội bộ doanh nghiệp. '
     'Như vậy, không, người nước ngoài sang Việt Nam theo diện di chuyển nội bộ doanh nghiệp thì không phải đóng bảo hiểm xã hội bắt buộc.'),
    # ---- Một lần ----
    ((_ONCE, r'nước ngoài|người (?:hàn|nhật|trung quốc|mỹ|anh)', r'về nước|hết hợp đồng|hết hạn|chấm dứt'), r'định cư|chồng|vợ',
     f'Theo điểm đ khoản 2 Điều 70 {LAW}, người nước ngoài chấm dứt hợp đồng lao động hoặc giấy phép lao động hết hiệu lực mà không được gia hạn thì được hưởng một lần. '
     'Như vậy, được, người nước ngoài chấm dứt hợp đồng lao động thì được rút bảo hiểm xã hội một lần, không phải chờ 12 tháng.'),
    ((_ONCE, r'ung thư|bại liệt|xơ gan|lao nặng|\baids\b|\bhiv\b', r'chờ|đợi|12 tháng'), rf'triệu|\bmất\b|chết|{_SICK_KIN}',
     f'Theo điểm c khoản 1 Điều 70 {LAW}, người đang mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS đã dừng đóng thì được hưởng một lần. '
     'Như vậy, không phải chờ đủ 12 tháng, mắc một trong các bệnh này là được rút ngay sau khi dừng đóng. Cần thêm giấy tờ chứng minh bệnh.'),
    ((_ONCE, r'ung thư|bại liệt|xơ gan|lao nặng|\baids\b|\bhiv\b', r'được không|có được|\bngay\b'), rf'triệu|\bmất\b|chết|{_SICK_KIN}',
     f'Theo điểm c khoản 1 Điều 70 {LAW}, người đang mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS đã dừng đóng thì được hưởng một lần. '
     'Như vậy, có, mắc một trong các bệnh này là được rút ngay sau khi dừng đóng, không phải chờ đủ 12 tháng. Cần thêm giấy tờ chứng minh bệnh.'),
    ((_ONCE, r'(?:đang|vẫn|còn) (?:đóng|tham gia)[^.?!]{0,20}tự nguyện'), r'triệu|\d+ năm',
     f'Theo điểm đ khoản 1 Điều 70 {LAW}, phải sau 12 tháng không đóng bắt buộc mà cũng không đóng tự nguyện thì mới được hưởng một lần. '
     'Như vậy, không được, đang đóng tự nguyện thì chưa rút một lần được. Phải dừng cả bắt buộc và tự nguyện đủ 12 tháng.'),
    ((r'\brút\b[^.?!]{0,35}(?:một|1) lần|(?:một|1) lần', r'(?:không ai|hết|không còn|cấm|bỏ)[^.?!]{0,20}(?:được )?(?:rút|nhận)|(?:rút|nhận)[^.?!]{0,30}nữa', _WRONG + r'|từ (?:năm|tháng)'), r'triệu|\d+ năm (?:đóng|bảo hiểm)|đi làm lại',
     f'Theo điểm đ khoản 1 Điều 70 {LAW}, người đã đóng trước ngày 01/7/2025, dừng đóng sau 12 tháng và đóng chưa đủ 20 năm vẫn được hưởng một lần. '
     'Như vậy, không đúng, ai đã đóng trước ngày 01/7/2025 thì vẫn rút được khi dừng đóng đủ 12 tháng và chưa đủ 20 năm. Người bắt đầu đóng từ ngày 01/7/2025 thì không còn được rút theo diện này.'),
    ((_ONCE, r'mất[^.?!]{0,12}lương hưu|(?:còn|vẫn)[^.?!]{0,25}lương hưu|(?:năm|thời gian)[^.?!]{0,15}cũ[^.?!]{0,20}cộng|(?:lãnh|lĩnh|nhận|hưởng) lương hưu'), r'triệu|\d{2} tuổi|đóng (?:được )?\d+|nên |hay (?:là )?(?:chờ|để)|có lợi|\btuất\b|' + _DEAD + r'|phải đóng',
     f'Theo khoản 3 Điều 5 {LAW}, thời gian đóng đã tính hưởng một lần thì không được tính vào thời gian làm cơ sở hưởng các chế độ bảo hiểm xã hội. '
     'Như vậy, rút một lần rồi thì những năm đó không được tính để hưởng lương hưu nữa. Muốn có lương hưu thì phải đóng lại từ đầu cho đủ 15 năm.'),
    # ---- Thai sản, ốm đau ----
    ((r'(?:có|mang) (?:bầu|thai)|\bbầu\b|trước khi sinh|sắp sinh', r'nghỉ việc|thôi việc|nghỉ làm|chấm dứt hợp đồng', r'thai sản|tiền sinh|tiền (?:khi )?(?:sinh|đẻ)'), r'dưỡng thai|đóng (?:được )?\d|\d+ tháng (?:bảo hiểm|đóng)|thất nghiệp|chồng|đuổi|sa thải|triệu|tháng \d+[/ ]|ở đâu|hồ sơ',
     f'Theo khoản 4 Điều 50 {LAW}, người đủ điều kiện mà chấm dứt hợp đồng trước khi sinh con thì vẫn được hưởng chế độ thai sản. '
     'Theo khoản 2 Điều này, điều kiện là đã đóng bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh. '
     'Như vậy, nghỉ việc rồi vẫn được tiền thai sản nếu đã đóng từ đủ 06 tháng trong 12 tháng trước khi sinh. Bạn tự nộp hồ sơ cho cơ quan bảo hiểm xã hội.'),
    ((r'đặt vòng|dụng cụ tránh thai|vòng tránh thai', rf'nghỉ|{HOW_MANY} ngày|chế độ'), r'bảo hiểm y tế|bhyt|thẻ',
     f'Theo khoản 1 Điều 57 {LAW}, lao động nữ đặt dụng cụ tránh thai trong tử cung được nghỉ hưởng thai sản tối đa 07 ngày theo chỉ định của bác sĩ. '
     'Như vậy, đặt vòng tránh thai được nghỉ tối đa 07 ngày, tính cả ngày lễ và ngày nghỉ hằng tuần, bảo hiểm xã hội trả tiền những ngày đó.'),
    ((r'triệt sản|thắt ống dẫn', rf'nghỉ|{HOW_MANY} ngày|chế độ'), r'bảo hiểm y tế|bhyt|thẻ',
     f'Theo khoản 1 Điều 57 {LAW}, người lao động triệt sản được nghỉ hưởng thai sản tối đa 15 ngày theo chỉ định của bác sĩ. '
     'Như vậy, triệt sản được nghỉ tối đa 15 ngày, tính cả ngày lễ và ngày nghỉ hằng tuần, áp dụng cho cả nam và nữ.'),
    ((r'vô sinh|hiếm muộn', r'(?:đóng|điều kiện|cần)[^.?!]{0,30}(?:tháng|bao lâu)|điều kiện', r'thai sản|sinh|có con'), r'bảo hiểm y tế|bhyt|viện phí|đóng (?:được )?\d|thanh toán|không[^.?!,;]{0,25}(?:vô sinh|hiếm muộn)',
     f'Theo khoản 5 Điều 50 {LAW}, người phải nghỉ việc để điều trị vô sinh chỉ cần đóng bắt buộc từ đủ 06 tháng trong 24 tháng liền kề trước khi sinh con. '
     'Như vậy, cần đóng từ đủ 06 tháng trong 24 tháng trước khi sinh, dài gấp đôi khoảng 12 tháng của trường hợp thông thường. Cần giấy tờ về việc nghỉ điều trị vô sinh.'),
    ((r'khám thai|sảy thai|vợ sinh|đặt vòng', r'(?:nghỉ|đang) (?:phép|hằng năm|hàng năm)|phép năm|nghỉ không lương|nghỉ việc riêng', r'\btiền\b|hưởng|tính|được (?:trả|không)'), r'triệu',
     'Theo khoản 3 Điều 9 Thông tư số 12/2025/TT-BNV, ngày khám thai trùng với ngày nghỉ hằng năm, nghỉ việc riêng, nghỉ không hưởng lương thì không được tính hưởng chế độ. '
     'Như vậy, không, ngày nào đang nghỉ phép năm thì bảo hiểm xã hội không trả tiền chế độ cho ngày đó. Những ngày nằm ngoài thời gian nghỉ phép thì vẫn được tính.'),
    ((r'dưỡng sức', r'sinh|thai sản|sảy', r'nộp|hồ sơ|giải quyết', rf'{HOW_MANY} ngày|bao lâu|hạn'), r'triệu|được nghỉ',
     f'Theo khoản 1 Điều 63 {LAW}, trong 07 ngày làm việc kể từ ngày người lao động nghỉ dưỡng sức, công ty lập danh sách nộp cho cơ quan bảo hiểm xã hội. '
     'Như vậy, công ty phải nộp danh sách trong 07 ngày làm việc kể từ ngày bạn nghỉ dưỡng sức. Cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc tiếp theo.'),
    ((r'dưỡng sức', r'\bmổ\b|phẫu thuật', rf'{HOW_MANY} ngày|bao lâu'), r'\bsinh\b|\bđẻ\b|thai|tai nạn|đợt cuối|trước đó',
     f'Theo điểm b khoản 2 Điều 46 {LAW}, sức khỏe chưa phục hồi sau khi phẫu thuật thì được nghỉ dưỡng sức tối đa 07 ngày. '
     'Theo khoản 1 Điều này, trong năm phải đã nghỉ ốm từ đủ 30 ngày. '
     f'Như vậy, ốm phải mổ thì được nghỉ dưỡng sức tối đa 07 ngày, mỗi ngày {vnd(REFERENCE_LEVEL * 0.3)}, nếu trong năm đã nghỉ ốm từ đủ 30 ngày.'),
    ((r'(?:mẹ|vợ|chị|em gái|sản phụ)[^.?!,]{0,20}(?:\bmất\b|\bchết\b|qua đời)[^.?!]{0,40}sinh|sinh[^.?!]{0,40}(?:mẹ|vợ)[^.?!,]{0,12}(?:\bmất\b|\bchết\b|qua đời)', r'nghỉ|chăm con'), r'tuất|triệu',
     f'Theo khoản 5 Điều 53 {LAW}, mẹ có đóng bảo hiểm xã hội mà chết sau khi sinh con thì người cha được nghỉ hưởng thai sản thời gian còn lại của người mẹ. '
     'Theo khoản 7 Điều này, chỉ có cha đóng bảo hiểm xã hội thì cha được nghỉ cho đến khi con đủ 06 tháng tuổi. '
     'Như vậy, người cha được nghỉ chăm con phần còn lại trong 06 tháng thai sản của người mẹ. Nếu chỉ cha đóng bảo hiểm thì nghỉ đến khi con đủ 06 tháng tuổi.'),
    # ---- Hưu trí ----
    ((r'chỉ (?:có|ghi) (?:mỗi )?năm sinh|không (?:có|ghi) (?:ngày,? tháng|ngày tháng)', r'tuổi|\bhưu\b'), r'tháng \d',
     f'Theo khoản 2 Điều 12 {DECREE}, hồ sơ chỉ có năm sinh thì lấy ngày 01 tháng 01 của năm sinh để xác định tuổi. '
     'Như vậy, hồ sơ chỉ có năm sinh thì tuổi nghỉ hưu được tính từ ngày 01 tháng 01 của năm đó.'),
    ((r'(?:chỉ|có) (?:có |ghi )?tháng \d{1,2}|không (?:có|ghi)(?: rõ)? ngày', r'không (?:có|ghi|rõ)(?: rõ)? ngày|chỉ (?:có|ghi) tháng', r'tuổi|\bhưu\b'), r'không (?:có|ghi) ngày,? tháng',
     f'Theo khoản 2 Điều 12 {DECREE}, hồ sơ chỉ có tháng, năm sinh thì lấy ngày 01 của tháng, năm sinh để xác định tuổi. '
     'Như vậy, giấy tờ chỉ có tháng và năm sinh thì tính tuổi từ ngày 01 của tháng sinh.'),
    ((r'đủ tuổi (?:nghỉ |về )?hưu|đến tuổi (?:nghỉ |về )?hưu', r'(?:khi nào|bao giờ|từ (?:khi|lúc|ngày|tháng) nào|lúc nào|tháng nào)[^.?!]*(?:nhận|hưởng|lĩnh|lãnh|có|trả)|(?:nhận|hưởng|lĩnh|lãnh)[^.?!]*(?:từ|khi|tháng) (?:nào|khi nào)'), r'sinh (?:năm|tháng|ngày)|\d{2} tuổi|làm (?:thêm|tiếp)|\d+ năm',
     f'Theo khoản 2 Điều 3 {AGES}, chế độ hưu trí được hưởng từ ngày đầu tiên của tháng liền kề sau thời điểm nghỉ hưu. '
     'Theo khoản 1 Điều này, nghỉ hưu vào ngày cuối cùng của tháng đủ tuổi. '
     'Như vậy, lương hưu được tính từ ngày đầu tiên của tháng liền kề sau tháng bạn đủ tuổi nghỉ hưu, chẳng hạn đủ tuổi trong tháng 3 thì hưởng từ tháng 4.'),
    ((r'làm (?:thêm|tiếp|việc tiếp)|tiếp tục làm', r'(?:sau|quá|hết|đủ|đến)[^.?!]{0,10}tuổi (?:nghỉ |về )?hưu', r'lương hưu[^.?!]*(?:khi nào|lúc nào|từ|bao giờ)'), r'có được không',
     f'Theo khoản 1 Điều 3 {AGES}, người làm tiếp sau khi đủ tuổi nghỉ hưu thì thời điểm nghỉ hưu là lúc chấm dứt hợp đồng lao động. '
     'Theo khoản 2 Điều này, lương hưu hưởng từ ngày đầu tháng liền kề sau đó. '
     'Như vậy, làm tiếp thì lương hưu tính từ tháng liền kề sau khi chấm dứt hợp đồng lao động. Những năm đóng thêm được cộng vào để tính mức lương hưu.'),
    ((r'(?:đủ|đến|hết|quá|sau) tuổi (?:nghỉ |về )?hưu', r'làm (?:tiếp|thêm|việc tiếp)|tiếp tục (?:làm|đi làm)|ở lại làm', r'được không|có được|cần gì|thế nào'), r'\d+ năm|bảo hiểm|triệu',
     f'Theo khoản 1 Điều 6 {AGES}, người lao động có thể nghỉ hưu ở tuổi cao hơn khi thỏa thuận với công ty tiếp tục làm việc sau tuổi nghỉ hưu. '
     'Như vậy, được, bạn thỏa thuận với công ty để làm tiếp sau khi đủ tuổi nghỉ hưu.'),
    ((r'75 ?(?:%|phần trăm)|tối đa|cao nhất', r'lương hưu', r'(?:mấy|bao nhiêu) năm'), r'thất nghiệp|tuổi|\bốm\b|triệu|đóng (?:được )?\d+ năm',
     f'Theo khoản 1 Điều 66 {LAW}, lương hưu tối đa bằng 75%. Nam đóng 20 năm được 45%, nữ đóng 15 năm được 45%, sau đó thêm mỗi năm được thêm 2%. '
     'Như vậy, nam phải đóng đủ 35 năm, nữ phải đóng đủ 30 năm thì được mức tối đa 75%.'),
    ((r'(?:đang |đã |có )(?:hưởng |nhận |lĩnh |lãnh |có )?lương hưu|về hưu rồi|nghỉ hưu rồi', r'đi làm|làm thêm|làm công ty', r'(?:cắt|dừng|ngưng|\bmất\b|giảm)'), r'triệu|\bđóng\b|thất nghiệp',
     f'Theo khoản 1 Điều 75 {LAW}, lương hưu chỉ bị tạm dừng khi xuất cảnh trái phép, bị Tòa án tuyên bố mất tích hoặc không xác minh được thông tin người hưởng. '
     'Như vậy, không, đi làm thêm không bị cắt lương hưu, bạn vẫn nhận đủ lương hưu cùng với tiền lương.'),
    ((r'hằng tháng|hàng tháng', r'(?:không|chưa) (?:có |được |đủ )*lương hưu|chưa đủ (?:15 năm|năm đóng)', r'chưa đủ 75|dưới 75|chưa tới 75|đủ tuổi (?:nghỉ )?hưu'), r'tuất|triệu|thất nghiệp',
     f'Theo khoản 1 Điều 23 {LAW}, người đủ tuổi nghỉ hưu, chưa đủ năm đóng để có lương hưu và chưa đủ tuổi hưởng trợ cấp hưu trí xã hội được chọn trợ cấp hằng tháng. '
     'Như vậy, có, nếu không rút một lần và không bảo lưu thì bạn được đề nghị nhận trợ cấp hằng tháng cho đến khi đủ tuổi hưởng trợ cấp hưu trí xã hội. Trong thời gian đó được cấp thẻ bảo hiểm y tế.'),
    # ---- Người đã mất ----
    ((rf'(?:chồng|bố|cha|ba)[^.?!]{{0,15}}(?:{_DEAD})|(?:{_DEAD})[^.?!]{{0,25}}(?:chồng|bố|cha)', r'(?:vợ|mẹ|tôi|em)?[^.?!]{0,15}\bsinh\b|mang (?:thai|bầu)|\bbầu\b', r'\btuất\b|trợ cấp'), r'triệu|nghỉ (?:mấy|bao)',
     f'Theo điểm a khoản 2 Điều 86 {LAW}, con được hưởng tuất hằng tháng, gồm cả con mà người mẹ đang mang thai khi người cha chết, cho đến khi đủ 18 tuổi. '
     'Như vậy, có, con sinh sau khi cha mất vẫn được trợ cấp tuất hằng tháng đến khi đủ 18 tuổi, tính từ tháng con được sinh ra. Người cha phải đã đóng bắt buộc từ đủ 15 năm.'),
    # ---- Thất nghiệp ----
    ((_JOBLESS, r'(?:mất (?:luôn|hết|trắng|cả)?|không (?:được )?cộng|bị hủy)', r'(?:quá|trên|sau|hết) (?:3|03|ba) tháng|không (?:nộp|kịp nộp|làm hồ sơ)|quên nộp|trễ hạn'), r'triệu|khai báo|thông báo|tìm việc|nhận tiền',
     f'Theo khoản 1 Điều 35 {JOBS}, thời gian đóng để xét hưởng là tổng thời gian đã đóng mà chưa hưởng trợ cấp thất nghiệp. '
     'Theo điểm c khoản 1 Điều 38 Luật này, hồ sơ phải nộp trong 03 tháng kể từ ngày nghỉ việc. '
     'Như vậy, không mất, quá 03 tháng thì lần này không được nhận trợ cấp, nhưng thời gian đã đóng vẫn được cộng vào lần sau.'),
    ((_JOBLESS, r'\d+ ?(?:%|phần trăm)', _WRONG), r'triệu|học nghề|đóng [\d,]+ ?(?:%|phần)|bảo hiểm y tế|công ty đóng',
     f'Theo khoản 1 Điều 39 {JOBS}, trợ cấp thất nghiệp mỗi tháng bằng 60% bình quân tiền lương đóng của 06 tháng gần nhất trước khi nghỉ việc. '
     'Như vậy, không đúng, mỗi tháng được 60% bình quân lương đóng 06 tháng gần nhất, tối đa 5 lần lương tối thiểu vùng.'),
    ((_JOBLESS, r'\bchuyển\b', r'(?:vào|ra|về|sang|đến|lên|tỉnh|nơi)', r'đang (?:hưởng|nhận|lãnh|lĩnh)|nơi hưởng|(?:nhận|lĩnh|lãnh) ở'), r'khoản|triệu|công ty',
     'Theo khoản 1 Điều 20 Nghị định số 374/2025/NĐ-CP, đã hưởng ít nhất 01 tháng mà muốn chuyển tỉnh thì nộp đề nghị chuyển nơi hưởng trợ cấp thất nghiệp. '
     'Như vậy, bạn nộp đề nghị chuyển nơi hưởng cho trung tâm dịch vụ việc làm nơi đang hưởng, trực tiếp hoặc qua Cổng Dịch vụ công quốc gia. Phải đã nhận ít nhất 01 tháng trợ cấp.'),
    ((r'bộ đội|nghĩa vụ|xuất ngũ', r'xuất khẩu lao động|(?:làm việc|đi làm) ở nước ngoài|đi (?:nhật|hàn|đài loan)[^.?!]{0,10}làm', r'hỗ trợ'), r'thất nghiệp',
     f'Theo khoản 1 và khoản 2 Điều 14 {JOBS}, người hoàn thành nghĩa vụ quân sự được hỗ trợ trước khi đi làm việc ở nước ngoài theo hợp đồng. '
     'Như vậy, có, bạn được hỗ trợ học giáo dục định hướng, đào tạo tay nghề, ngoại ngữ và một số chi phí khác trước khi đi.'),
    # ---- Bảo hiểm y tế ----
    ((r'(?:trẻ em|\btrẻ\b|\bbé\b|\bcon\b|\bcháu\b)[^.?!]{0,15}(?<!\d)[1-5] tuổi', r'\d+ ?(?:%|phần trăm)|trả tiền|miễn phí', r'khám|viện|chữa', _WRONG), r'trái tuyến|tự (?:đi|lên)|dịch vụ|răng|triệu',
     f'Theo điểm a khoản 1 Điều 22 {HEALTH}, trẻ em dưới 6 tuổi được quỹ trả 100% chi phí khi khám đúng quy định. '
     'Như vậy, không đúng, trẻ em dưới 6 tuổi khám đúng quy định thì được bảo hiểm y tế trả 100%, gia đình không phải trả phần 20%.'),
    ((r'bảo hiểm y tế|bhyt|\bthẻ\b', r'lần đầu|mới mua|mua mới', r'chờ|đợi|30 ngày|(?:khi nào|bao lâu|lúc nào)[^.?!]*(?:dùng|có (?:giá trị|hiệu lực)|sử dụng)'), r'công ty|sinh viên|học sinh|trẻ',
     f'Theo điểm c khoản 3 Điều 16 {HEALTH}, người tự mua lần đầu hoặc đã gián đoạn từ 90 ngày trở lên thì thẻ có giá trị sau 30 ngày kể từ ngày đóng đủ. '
     'Như vậy, mua bảo hiểm y tế lần đầu thì sau 30 ngày kể từ ngày đóng đủ tiền, thẻ mới dùng được.'),
    # ---- Thủ tục, nơi nộp, khiếu nại ----
    ((r'tạm dừng|bị dừng|bị cắt', r'lương hưu|trợ cấp (?:bảo hiểm|hằng tháng)', r'\blại\b|tiếp', rf'bao lâu|{HOW_MANY} ngày|khi nào'), r'thất nghiệp|triệu',
     f'Theo khoản 2 Điều 81 {LAW}, đề nghị tiếp tục hưởng lương hưu được giải quyết trong 10 ngày làm việc kể từ ngày nhận đủ hồ sơ. '
     'Như vậy, nộp đủ hồ sơ thì trong 10 ngày làm việc cơ quan bảo hiểm xã hội phải giải quyết cho hưởng tiếp, nếu từ chối phải trả lời bằng văn bản.'),
    ((_JOBLESS, r'quên|không (?:khai báo|thông báo|đi khai)|tạm dừng', r'\btiếp\b|nhận lại|hưởng lại', r'khai|thông báo'), r'(?:2|3|hai|ba) (?:tháng|lần)|chấm dứt|triệu',
     'Theo Điều 18 Nghị định số 374/2025/NĐ-CP, còn thời gian hưởng mà đi thông báo tìm việc trở lại thì trong 02 ngày làm việc được trình quyết định cho hưởng tiếp. '
     f'Theo khoản 2 Điều 41 {JOBS}, tháng không thông báo thì không có tiền. '
     'Như vậy, có, đi thông báo lại thì được nhận tiếp những tháng còn lại, nhưng tháng đã quên thì mất tiền.'),
    ((_JOBLESS, r'tạm giam|tạm giữ|đi tù|ngồi tù|phạt tù', r'đang (?:hưởng|nhận|lãnh|lĩnh)|bị (?:đi )?(?:trại )?tạm gi'), r'triệu|tù về',
     f'Theo điểm m khoản 4 Điều 41 {JOBS}, đang hưởng trợ cấp thất nghiệp mà bị tạm giam hoặc chấp hành hình phạt tù thì bị chấm dứt hưởng. '
     'Theo khoản 5 Điều này, trường hợp đó được bảo lưu thời gian đóng nếu có thông báo. '
     'Như vậy, bị tạm giam thì chấm dứt hưởng trợ cấp thất nghiệp. Những tháng chưa hưởng được bảo lưu cho lần sau nếu đã thông báo với trung tâm dịch vụ việc làm.'),
    ((r'trốn đóng', r'số ngày|ngày trốn', r'từ (?:khi|lúc|ngày|bao)|tính (?:thế nào|sao|từ)'), r'triệu',
     'Theo khoản 2 Điều 6 Nghị định số 274/2025/NĐ-CP, đã được đôn đốc mà vẫn không đóng thì số ngày trốn đóng tính từ sau 60 ngày kể từ hạn đóng chậm nhất. '
     'Như vậy, đăng ký rồi mà không đóng thì số ngày trốn đóng tính từ sau 60 ngày kể từ hạn đóng chậm nhất. Khai lương thấp để đóng ít thì tính ngay sau hạn đóng chậm nhất.'),
    ((r'khiếu nại', r'bảo hiểm|bhxh|lương hưu', r'lần (?:đầu|một|1)|đã khiếu nại|lần (?:hai|2)', r'không (?:được )?(?:giải quyết|trả lời|đồng ý)|quá hạn|tiếp|lần (?:hai|2)'), r'triệu|công ty (?:nợ|trốn|không)',
     'Theo khoản 1 Điều 8 Nghị định số 274/2025/NĐ-CP, khiếu nại lần đầu quá hạn mà không được giải quyết thì khiếu nại lần hai lên cơ quan bảo hiểm xã hội cấp trên trực tiếp. '
     'Như vậy, bạn gửi khiếu nại lần hai đến thủ trưởng cơ quan bảo hiểm xã hội cấp trên trực tiếp. Nếu vẫn không đồng ý thì khởi kiện tại Tòa án.'),
    ((r'khiếu nại', r'bảo hiểm|bhxh|lương hưu', r'ai|đâu|cơ quan nào|cấp nào'), r'triệu|công ty (?:nợ|trốn|không)|1995',
     'Theo khoản 1 Điều 8 Nghị định số 274/2025/NĐ-CP, thủ trưởng cơ quan bảo hiểm xã hội giải quyết khiếu nại lần đầu đối với quyết định của chính cơ quan mình. '
     'Như vậy, khiếu nại lần đầu gửi thủ trưởng cơ quan bảo hiểm xã hội đã ra quyết định. Không đồng ý thì khiếu nại lần hai lên cấp trên trực tiếp hoặc khởi kiện tại Tòa án.'),
    ((r'giám định', r'tai nạn lao động', r'lần đầu|hồ sơ (?:khám )?giám định|(?:khám|đi) giám định', r'\bgì\b|giấy tờ|hồ sơ|cần'), rf'ở đâu|{HOW_MANY} (?:ngày|tháng|lần)|triệu|\d+ ?(?:%|phần trăm)',
     'Theo khoản 1 Điều 16 Thông tư số 25/2025/TT-BYT, hồ sơ khám giám định lần đầu do tai nạn lao động gồm giấy giới thiệu của công ty và giấy tờ điều trị. '
     'Như vậy, hồ sơ gồm giấy giới thiệu giám định y khoa của công ty, và bản sao giấy ra viện hoặc giấy chứng nhận thương tích. Tự đi giám định thì thêm biên bản điều tra tai nạn lao động.'),
    ((r'cách ly|dịch bệnh|vùng dịch', r'\bgiấy\b|hồ sơ', r'ốm|nghỉ|hưởng'), r'triệu',
     'Theo khoản 2 Điều 6 Thông tư số 25/2025/TT-BYT, trường hợp bất khả kháng do dịch bệnh thì được dùng giấy tờ thay thế cho giấy ra viện. '
     'Như vậy, bạn nộp quyết định áp dụng biện pháp cách ly, hoặc giấy xác nhận chăm sóc, điều trị thay cho giấy ra viện.'),
    ((r'luật (?:mới|cũ)|luật 2024|trước (?:khi )?luật', r'làm lại|đổi lại|khai lại|nộp lại|đăng ký lại', r'\bsổ\b|hồ sơ|giấy tờ'), r'triệu|mất sổ|thất nghiệp',
     f'Theo khoản 1 Điều 29 {LAW}, chỉ khi thông tin đã đăng ký thay đổi thì mới phải nộp tờ khai điều chỉnh. Luật này có hiệu lực từ ngày 01/7/2025. '
     'Như vậy, không, đang đóng từ trước ngày 01/7/2025 thì không phải làm lại sổ hay hồ sơ, thời gian đã đóng vẫn được tính tiếp.'),
    # ---- Tự nguyện ----
    ((r'tự nguyện', r'hỗ trợ', r'bình thường|không (?:thuộc |phải )?(?:hộ |diện )?(?:nghèo|cận nghèo)|không thuộc diện|người khác'), r'y tế|bhyt|triệu',
     'Theo khoản 1 Điều 5 Nghị định số 159/2025/NĐ-CP, người không thuộc hộ nghèo, hộ cận nghèo, dân tộc thiểu số, xã đảo hay đặc khu được Nhà nước hỗ trợ bằng 20%. '
     'Như vậy, có, người bình thường đóng tự nguyện được hỗ trợ 20% mức đóng tính theo chuẩn hộ nghèo nông thôn, tối đa 10 năm.'),
    ((r'tự nguyện', r'trễ|chậm|quên|quá hạn|muộn|không đóng (?:nữa|tiếp)', r'\bphạt\b|sao|\bmất\b|được không|thế nào'), r'triệu|y tế|bhyt|rút|một lần|lương hưu',
     f'Theo Điều 103 {LAW}, dừng đóng bảo hiểm xã hội tự nguyện thì thời gian đã đóng được bảo lưu. '
     'Theo khoản 3 Điều 36 Luật này, đóng hằng tháng thì đóng ngay trong tháng đó. '
     'Như vậy, không bị phạt, tháng không đóng thì không được tính, còn thời gian đã đóng trước đó vẫn được bảo lưu.'),
    ((r'bán (?:vé số|hàng rong|rau|nước)|xe ôm|chạy xe|lao động tự do|\btự do\b|làm nông|nông dân|nội trợ|buôn bán|giúp việc', r'\bđóng\b|tham gia|\bmua\b', r'ở đâu|chỗ nào|nơi nào|nộp đâu'), r'y tế|bhyt|triệu|thất nghiệp',
     f'Theo khoản 3 Điều 28 {LAW}, người tham gia bảo hiểm xã hội tự nguyện nộp hồ sơ cho cơ quan bảo hiểm xã hội. '
     'Như vậy, bạn đóng bảo hiểm xã hội tự nguyện, nộp tờ khai tại cơ quan bảo hiểm xã hội nơi ở hoặc tổ chức hỗ trợ của cơ quan này.'),
    # ---- Công ty nợ, người đã mất ----
    ((r'bỏ (?:về nước|trốn)|phá sản|giải thể|thu hồi giấy|không còn hoạt động|đóng cửa', r'\bnợ\b|chưa đóng|trốn đóng|chậm đóng|không đóng', r'trước (?:ngày |tháng )?(?:0?1/|tháng )?[\d/]{0,3}(?:năm )?2024|(?:năm |từ |hồi )20(?:1\d|2[0-3])'), r'thất nghiệp|bao nhiêu|triệu',
     f'Theo khoản 1 Điều 27 {DECREE}, công ty phá sản, giải thể hoặc không còn hoạt động thì thời gian nợ trước ngày 01/7/2024 vẫn được xác nhận để tính hưu trí, tử tuất. '
     'Như vậy, có, những tháng công ty nợ trước ngày 01/7/2024 vẫn được xác nhận để tính lương hưu và tử tuất, khi công ty đã phá sản, giải thể hoặc được xác định không còn hoạt động.'),
    ((r'lương hưu', r'trợ cấp tai nạn lao động|trợ cấp bệnh nghề nghiệp', _DEAD, r'tử tuất|\btuất\b|diện nào'), r'triệu',
     f'Theo khoản 2 Điều 19 {DECREE}, người vừa hưởng lương hưu vừa hưởng trợ cấp tai nạn lao động hằng tháng mà chết thì tử tuất tính theo người đang hưởng lương hưu. '
     'Như vậy, chế độ tử tuất được giải quyết theo diện người đang hưởng lương hưu chết.'),
    # ---- Bảo hiểm y tế ----
    ((r'\bvừa\b[^.?!]*\bvừa\b|hai diện|hai đối tượng|nhiều (?:diện|đối tượng)', r'y tế|bhyt|\bthẻ\b', r'mức nào|diện nào|bao nhiêu|đối tượng nào'), r'triệu|\bđóng\b',
     f'Theo khoản 2 Điều 22 {HEALTH}, người thuộc nhiều đối tượng thì hưởng theo đối tượng có quyền lợi cao nhất. '
     'Như vậy, bạn được hưởng theo mức cao nhất trong các diện của mình, chẳng hạn vừa là hộ nghèo vừa là học sinh thì hưởng mức 100% của hộ nghèo.'),
    ((r'thẻ|y tế|bhyt', r'mức hưởng', r'thoát nghèo|đổi|thay đổi|mới|chuyển (?:sang|diện)', r'từ (?:khi|lúc|ngày|bao)|khi nào|lúc nào'), r'triệu',
     'Theo khoản 2 Điều 21 Nghị định số 188/2025/NĐ-CP, chuyển đổi mức hưởng thì mức mới tính từ thời điểm thẻ mới có giá trị sử dụng. '
     'Như vậy, mức hưởng mới tính từ lúc thẻ mới có giá trị sử dụng, trước đó vẫn hưởng theo thẻ cũ.'),
    ((r'(?:hết|thiếu|không có|không còn) (?:sẵn )?(?:thuốc|vật tư|thiết bị)|mua (?:thuốc )?(?:ở )?(?:bên )?ngoài', r'thuốc|vật tư|thiết bị', r'y tế|bhyt|bảo hiểm|bệnh viện', r'trả|hoàn|thanh toán|tiền'), r'triệu',
     'Theo Điều 58 và Điều 59 Nghị định số 188/2025/NĐ-CP, người bệnh tự mua được trả lại khi đó là thuốc hiếm hoặc thiết bị y tế loại C, D mà bệnh viện không có và không thay thế được. '
     'Như vậy, chỉ thuốc hiếm và một số thiết bị y tế mới được trả lại tiền khi phải mua ngoài. Bạn xin bệnh viện phiếu xác nhận thiếu thuốc, rồi nộp hồ sơ cho cơ quan bảo hiểm xã hội.'),
    ((r'cấp cứu', r'(?:không|chưa)[^.?!]{0,15}(?:thẻ|trình)|quên (?:mang )?thẻ', r'lại tiền|xin lại|trả lại|hoàn|thanh toán lại|đòi lại'), r'triệu',
     'Theo khoản 1 Điều 54 Nghị định số 188/2025/NĐ-CP, cấp cứu mà chưa kịp trình thẻ trước khi ra viện thì cơ quan bảo hiểm xã hội trả trực tiếp cho người bệnh. '
     'Như vậy, bạn nộp hồ sơ cho cơ quan bảo hiểm xã hội để được trả lại phần trong phạm vi hưởng. Cần đơn theo mẫu, giấy ra viện, hóa đơn; đủ hồ sơ thì trong 25 ngày được trả.'),
    ((r'xét nghiệm|chụp|chiếu|mẫu bệnh phẩm', r'(?:gửi|chuyển|đưa)[^.?!]{0,15}(?:sang|đến|qua|cho|ra)|(?:nơi|chỗ|bệnh viện|viện) khác', r'trả|thanh toán|chi'), r'triệu|tự (?:đi|làm)',
     'Theo khoản 3 và khoản 4 Điều 44 Nghị định số 188/2025/NĐ-CP, bệnh viện gửi mẫu hoặc chuyển người bệnh sang nơi khác làm xét nghiệm thì quỹ vẫn trả theo giá quy định. '
     'Như vậy, có, bảo hiểm y tế vẫn trả khi bệnh viện gửi xét nghiệm sang nơi khác đủ điều kiện. Nơi làm xét nghiệm không được thu thêm tiền của bạn.'),
    ((r'\bmri\b|cộng hưởng từ|\bct\b|cắt lớp|siêu âm|nội soi|x[- ]?quang|xét nghiệm', r'y tế|bhyt|\bthẻ\b', r'trả|thanh toán|chi'), r'triệu|thai|khám sức khỏe|tự (?:đi|làm|yêu cầu)|dịch vụ|nơi khác|viện khác|gửi',
     f'Theo điểm c khoản 1 Điều 21 {HEALTH}, quỹ trả chi phí dịch vụ kỹ thuật y tế dùng trong khám bệnh, chữa bệnh thuộc phạm vi thanh toán. '
     'Như vậy, có, nếu bác sĩ chỉ định để khám, chữa bệnh và dịch vụ đó thuộc danh mục được trả. Quỹ trả theo mức hưởng của thẻ, thường là 80%.'),
    ((r'vắc xin|vaccine|vacxin|tiêm (?:phòng|ngừa|chủng)', r'y tế|bhyt|\bthẻ\b|bảo hiểm', r'trả|thanh toán|miễn phí|được không'), r'triệu|bị (?:chó|mèo)|chó cắn',
     f'Theo khoản 1 Điều 21 {HEALTH}, quỹ trả chi phí khám bệnh, chữa bệnh và một số dịch vụ phòng bệnh theo lộ trình. Danh sách được trả chưa nêu tiêm vắc xin dịch vụ. '
     'Như vậy, không, tiêm vắc xin dịch vụ theo yêu cầu thì bạn tự trả tiền.'),
    ((r'học sinh|đi học|lớp \d|con (?:tôi|em|mình) học', r'y tế|bhyt', r'(?:ở|tại|qua) (?:trường|nhà)[^.?!]*hay|hay (?:ở|tại|mua|theo)[^.?!]*(?:nhà|hộ|trường)'), r'triệu|hộ nghèo|công an|bộ đội',
     f'Theo điểm b khoản 4 Điều 12 {HEALTH}, học sinh thuộc nhóm được ngân sách nhà nước hỗ trợ mức đóng, tham gia theo diện học sinh. '
     'Như vậy, con học lớp 1 trở lên thì mua bảo hiểm y tế ở trường theo diện học sinh, không mua theo hộ gia đình. Nhà nước hỗ trợ ít nhất 50% mức đóng.'),
    ((r'(?:chuyển|đi|sang|lên)[^.?!]{0,30}(?:bệnh viện|tuyến|viện) (?:khác|trên|tỉnh|trung ương)|chuyển viện|chuyển tuyến', r'(?:cần|phải)[^.?!]{0,20}(?:giấy|phiếu)'), rf'{HOW_MANY} ngày|bao lâu|hiệu lực|giá trị|hết hạn|triệu|cấp cứu|\d+ ?(?:%|phần trăm)|bao nhiêu|(?:không|chưa)(?: có)? giấy|ung thư|đột quỵ|hiểm nghèo|hiếm|\bhẹn\b|\btự\b',
     f'Theo khoản 1 Điều 27 {HEALTH}, chuyển người bệnh theo yêu cầu chuyên môn và khả năng của nơi khám. '
     'Theo khoản 1 Điều 12 Thông tư số 01/2025/TT-BYT, nơi chuyển đi phải có phiếu chuyển cơ sở khám bệnh, chữa bệnh. '
     'Như vậy, có, chuyển viện theo yêu cầu chuyên môn thì cần phiếu chuyển của bệnh viện chuyển đi, dùng trong 10 ngày làm việc kể từ ngày ký. Bản điện tử cũng được.'),
    # ---- Tai nạn lao động, bệnh nghề nghiệp ----
    ((r'\bđiếc\b|bụi phổi|nhiễm độc|bệnh nghề nghiệp|\bviêm\b[^.?!]{0,20}nghề', r'do (?:làm|công việc|môi trường)|làm (?:ở|trong|lâu)|xưởng|\bmỏ\b', r'được|chế độ|bảo hiểm'), r'hồ sơ|triệu|\d+ ?(?:%|phần trăm)|nghỉ hưu',
     f'Theo khoản 1 Điều 46 {SAFETY}, bệnh nghề nghiệp thuộc danh mục của Bộ Y tế mà làm suy giảm khả năng lao động từ 5% trở lên thì được hưởng chế độ. '
     'Như vậy, được, nếu bệnh được xác định là bệnh nghề nghiệp trong danh mục và giám định suy giảm từ 5% trở lên. Bạn đề nghị công ty cho khám phát hiện bệnh nghề nghiệp.'),
    ((r'tai nạn lao động', r'(?:trả|có|hưởng|nhận)[^.?!]{0,12}(?:đủ )?lương', r'điều trị|đang chữa|nằm viện|nghỉ|lúc chữa'), r'triệu|không đóng|chưa đóng|lương hưu|dưỡng sức',
     f'Theo khoản 3 Điều 38 {SAFETY}, công ty phải trả đủ tiền lương cho người bị tai nạn lao động phải nghỉ việc trong thời gian điều trị, phục hồi chức năng. '
     'Như vậy, có, trong thời gian điều trị tai nạn lao động bạn được công ty trả đủ tiền lương.'),
    ((r'(?:từ|ở)[^.?!]{0,15}(?:công ty|xưởng|chỗ làm|nơi làm)[^.?!]{0,10}về|(?:đi làm về|chạy xe về|đường (?:đi làm|về nhà)|trên đường)', r'tai nạn|\bđụng\b|\btông\b|\bngã\b|va chạm', r'tai nạn lao động|được (?:gì|hưởng)|chế độ|có được'), r'triệu|\d+ ?(?:%|phần trăm)|rượu|say|lỗi|ghé|rẽ|đón|(?:mua|ăn) |đi chợ|nhậu',
     f'Theo điểm c khoản 1 Điều 45 {SAFETY}, tai nạn trên đường giữa nhà và nơi làm việc được tính, nếu trong thời gian và tuyến đường hợp lý. '
     'Như vậy, có, tai nạn trên đường đi làm về trong thời gian và tuyến đường hợp lý là tai nạn lao động, khi suy giảm khả năng lao động từ 5% trở lên. Cần biên bản của công an và giấy ra viện.'),
)

# Đi trước dữ kiện trợ cấp hưu trí xã hội: hỏi thẻ bảo hiểm y tế chứ không hỏi tiền trợ cấp.
_CARD_AT_75 = (
    ((r'(?:7[5-9]|[89]\d) tuổi', r'(?:thẻ|bảo hiểm y tế|bhyt)', r'miễn phí|không (?:phải )?(?:mất|trả|đóng) tiền|được cấp|cấp (?:thẻ|cho)|nhà nước'), r'phần trăm|%|viện phí|triệu',
     f'Theo điểm t khoản 3 Điều 12 {HEALTH}, người đang hưởng trợ cấp hưu trí xã hội hằng tháng được ngân sách nhà nước đóng bảo hiểm y tế. '
     f'Theo khoản 1 Điều 21 {LAW}, từ đủ 75 tuổi không có lương hưu thì được trợ cấp hưu trí xã hội. '
     'Như vậy, có, từ đủ 75 tuổi không có lương hưu thì làm đề nghị hưởng trợ cấp hưu trí xã hội, sau đó được cấp thẻ bảo hiểm y tế miễn phí.'),
)


def _said(text: str, rows=_SAID) -> str | None:
    return next((fact for needed, never, fact in rows if all(_has(p, text) for p in needed) and not _has(never, text)), None)


def card_at_75(text: str) -> str | None:
    return _said(text, _CARD_AT_75)


# ---- Có con số của người hỏi ----
def _short_of_fifteen(text: str) -> str | None:
    paid = re.search(r'(\d{1,2}) năm (\d{1,2}) tháng', text)
    if not (paid and _has(r'(?:đủ|là|như|thành|tròn) 15 năm|làm tròn', text) and _has(_WRONG + '|có được|được không|coi (?:như|là)', text)) or _has(r'triệu|tuổi', text):
        return None
    lack = 180 - int(paid[1]) * 12 - int(paid[2])
    if lack <= 0:
        return None
    more = 'được đóng tiếp một lần cho số tháng còn thiếu' if lack <= 6 else 'được đóng tiếp tự nguyện cho đủ'
    return (f'Theo khoản 6 Điều 5 {LAW}, thời gian đóng để xét điều kiện hưởng lương hưu tính theo năm, một năm phải đủ 12 tháng. '
            'Theo khoản 7 Điều 33 Luật này, còn thiếu tối đa 06 tháng thì được đóng tiếp một lần. '
            f'Như vậy, không, {paid[0]} chưa được coi là đủ 15 năm, còn thiếu {lack} tháng. Bạn {more}.')


def _early_and_lost(text: str) -> str | None:
    early = re.search(r'(?:hưu|nghỉ)[^.?!]{0,10}(?:sớm|trước tuổi)[^.?!\d]{0,10}(\d{1,2}) (?:năm|tuổi)', text, re.I)
    lost = re.search(r'suy giảm[^.?!\d]{0,30}(\d{2})\s*(?:%|phần trăm)', text, re.I)
    if not (early and lost and _has(r'trừ|giảm (?:bao|mấy)|mất (?:bao|mấy)|bị', text)) or _has(r'\d{2} tuổi|triệu|đóng', text):
        return None
    years = int(early[1])
    return (f'Theo khoản 3 Điều 66 {LAW}, mỗi năm nghỉ hưu trước tuổi vì suy giảm khả năng lao động thì tỷ lệ lương hưu bị giảm 2%. '
            f'Như vậy, nghỉ hưu sớm {years} năm thì bị giảm {2 * years}% tỷ lệ lương hưu.')


def _allowance_in_pay(text: str) -> str | None:
    """Lương gồm cả khoản phụ: khoản cố định ghi trong hợp đồng thì tính đóng, khoản thay đổi thì không."""
    if not _has(r'tiền ăn|ăn ca|xăng|điện thoại|phụ cấp|hỗ trợ|chuyên cần|nhà ở|năng suất|hoa hồng', text) or not _has(r'đóng (?:bảo hiểm|trên|bao nhiêu)|mức đóng|căn cứ đóng', text) or _has(r'bảo hiểm y tế|bhyt|thất nghiệp|tự nguyện|\bốm\b|thai sản', text):
        return None
    amounts = [round(amount.value) for amount in money_mentions(normalize(text))]
    if len(amounts) < 2 or max(amounts) > 20 * REFERENCE_LEVEL:
        return None
    inside = _has(r'trong đó|nhưng|bao gồm|gồm|\bcó\b[^.?!]{0,12}(?:là|tiền)', text) and not _has(r'cộng|thêm|\bvà\b[^.?!]*phụ cấp', text)
    fixed, whole = (amounts[0] - sum(amounts[1:]), amounts[0]) if inside else (amounts[0], sum(amounts))
    if fixed <= 0:
        return None
    return (f'Theo khoản 1 Điều 7 {DECREE}, tiền lương đóng bảo hiểm gồm mức lương, phụ cấp lương và khoản bổ sung ghi trong hợp đồng, trả thường xuyên, ổn định. '
            'Khoản thay đổi theo năng suất, chất lượng công việc thì không tính. '
            f'Như vậy, khoản thêm đó ghi trong hợp đồng và trả cố định mỗi tháng thì đóng trên {vnd(whole)}. Nếu khoản đó thay đổi theo tháng thì chỉ đóng trên {vnd(fixed)}.')


def _monthly_birth_pay(text: str) -> str | None:
    salary = salary_vnd(text)
    if not (salary and _has(r'(?:mới |vừa |đã )?(?:sinh|đẻ)\b[^.?!]{0,20}|nghỉ (?:sinh|thai sản)', text) and _has(rf'(?:mỗi|một|1|hằng|hàng) tháng[^.?!]{{0,20}}{HOW_MANY}|{HOW_MANY}[^.?!]{{0,15}}(?:mỗi|một|1) tháng', text)):
        return None
    if _has(r'chồng|vợ|tự nguyện|ngày|sảy|\bđóng\b[^.?!]{0,12}\d+ (?:tháng|năm)|thất nghiệp|dưỡng sức|đi làm|con nuôi|hộ\b|trừ|sinh năm|sinh viên', text):
        return None
    return (f'Theo khoản 1 Điều 59 {LAW}, trợ cấp thai sản mỗi tháng bằng 100% bình quân tiền lương đóng bảo hiểm của 06 tháng gần nhất trước khi nghỉ. '
            f'Như vậy, bình quân lương đóng {vnd(salary)} thì mỗi tháng nghỉ thai sản được {vnd(salary)}. Khi sinh còn được trợ cấp một lần {vnd(2 * REFERENCE_LEVEL)} cho mỗi con.')


def _months_before_birth(text: str) -> str | None:
    paid = re.search(r'(?<!\d)(\d{1,2}) tháng(?! (?:tuổi|cuối))[^.?!\d]{0,45}trong (?:vòng |khoảng )?12 tháng', text, re.I)
    if not (paid and _has(r'\b(?:sinh|đẻ)\b', text) and _has(r'điều kiện|có (?:được|đủ)|được[^.?!]*không', text)):
        return None
    if _has(r'dưỡng thai|vô sinh|triệu|nhận con|con nuôi|mang thai hộ|chồng|tự nguyện|trong 24 tháng|nghỉ (?:việc|hẳn|làm)|thôi việc|thất nghiệp', text):
        return None
    months = int(paid[1])
    if not 0 < months <= 12:
        return None
    rule = f'Theo khoản 2 Điều 50 {LAW}, sinh con thì phải đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh. '
    if months < 6:
        return f'{rule}Như vậy, chưa đủ điều kiện hưởng thai sản, mới đóng {months} tháng nên còn thiếu {6 - months} tháng trong 12 tháng trước khi sinh. Nếu chồng đóng đủ 06 tháng trong 12 tháng đó thì chồng được trợ cấp một lần {vnd(2 * REFERENCE_LEVEL)}.'
    return f'{rule}Như vậy, đủ điều kiện hưởng thai sản, vì đã đóng {months} tháng, từ đủ 06 tháng trở lên trong 12 tháng trước khi sinh.'


def _stillbirth(text: str) -> str | None:
    weeks = re.search(r'(\d{2}) tuần', text)
    if not (weeks and int(weeks[1]) >= 22 and _has(r'chết|lưu|sảy|mất tim thai|đình chỉ|phá thai|bỏ thai', text) and _has(r'nghỉ|chế độ|hưởng|được gì', text)) or _has(r'bảo hiểm y tế|bhyt|tự nguyện|triệu|(?:chưa|dưới|trước)[^.?!]{0,8}\d{2} tuần', text):
        return None
    return (f'Theo khoản 2 Điều 52 {LAW}, thai từ đủ 22 tuần mà bị sảy, chết trong tử cung hoặc chết khi chuyển dạ thì vợ và chồng được nghỉ như trường hợp sinh con. '
            f'Như vậy, thai {weeks[1]} tuần thì người mẹ được nghỉ thai sản 06 tháng như sinh con, chồng được nghỉ 05 ngày làm việc. Người mẹ phải đã đóng đủ điều kiện hưởng thai sản.')


def _jobless_window(text: str) -> str | None:
    if not _has(_JOBLESS, text) or _has(r'triệu|học nghề|đang (?:hưởng|nhận|lãnh|lĩnh)|tháng \d+[/ ]|có việc|việc mới', text):
        return None
    left = re.search(r'nghỉ (?:việc|làm)[^.?!\d]{0,12}(\d{1,2}) tháng', text, re.I)
    if left and _has(r'nộp|hồ sơ|kịp|trễ|muộn|làm thủ tục', text) and _has(r'kịp|được không|còn|muộn|trễ|sao', text):
        gone = int(left[1])
        rule = f'Theo điểm c khoản 1 Điều 38 {JOBS}, hồ sơ hưởng trợ cấp thất nghiệp phải nộp trong 03 tháng kể từ ngày chấm dứt hợp đồng. '
        if gone < 3:
            return f'{rule}Như vậy, còn kịp, mới nghỉ {gone} tháng thì bạn còn khoảng {3 - gone} tháng để nộp hồ sơ. Bạn nên nộp sớm tại trung tâm dịch vụ việc làm hoặc qua Cổng Dịch vụ công quốc gia.'
        return f'{rule}Như vậy, không được, nghỉ {gone} tháng là đã quá 03 tháng nên lần này không được hưởng. Thời gian đã đóng không mất mà được cộng vào lần sau.'
    worked = re.search(r'(?:làm|đóng)(?: việc)?(?: được)?[^.?!\d]{0,8}(\d{1,2}) tháng', text, re.I)
    if worked and int(worked[1]) < 12 and _has(r'nghỉ|thôi việc|hết hợp đồng', text) and _has(r'có được|được (?:hưởng|nhận|lãnh|không)', text) and not _has(r'trước đó|công ty cũ|\d+ năm|cộng|lần trước|trong \d', text):
        paid = int(worked[1])
        return (f'Theo điểm b khoản 1 Điều 38 {JOBS}, phải đóng bảo hiểm thất nghiệp từ đủ 12 tháng trong 24 tháng trước khi nghỉ việc. '
                f'Như vậy, chưa được, mới làm {paid} tháng thì còn thiếu {12 - paid} tháng mới đủ 12 tháng. Số tháng này được cộng vào lần sau. Nếu trước đó đã đóng ở nơi khác mà chưa hưởng thì được cộng vào.')
    return None


def _pupil_health_fee(text: str) -> str | None:
    if not (_has(r'học sinh|sinh viên|lớp \d', text) and _has(r'bảo hiểm y tế|bhyt', text) and _has(r'\bđóng\b|\bmua\b|\bnộp\b|\btiền\b|\bphí\b', text) and _has(rf'{HOW_MANY}(?: tiền)?', text)):
        return None
    if _has(r'triệu|khám|viện|chữa|phần trăm|%|hộ gia đình|nghèo|khi nào|người thứ', text):
        return None
    month = REFERENCE_LEVEL * 0.045 / 2
    last_year = _has(r'lớp (?:12|mười hai)', text)
    months, when = (9, 'từ tháng 1 đến hết tháng 9') if last_year else (12, 'cả năm')
    more = ' Căn cứ thời hạn là điểm b khoản 7 Điều 13 Nghị định này.' if last_year else ''
    return ('Theo khoản 4 và khoản 6 Điều 6 Nghị định số 188/2025/NĐ-CP, mức đóng mỗi tháng của học sinh, sinh viên bằng 4,5% lương cơ sở, Nhà nước hỗ trợ ít nhất 50%. '
            f'Như vậy, mỗi tháng đóng tối đa {vnd(month)}, {when} là {vnd(month * months)}.{more} Địa phương hỗ trợ thêm thì số phải đóng còn thấp hơn.')


def _pay_change(text: str) -> str | None:
    change = re.search(r'(?:giảm|tăng|hạ|nâng) lương[^.?!]{0,60}(?:xuống|lên|còn)', text, re.I)
    amounts = [round(amount.value) for amount in money_mentions(normalize(text))]
    if not (change and amounts and _has(r'đóng', text) and _has(r'khi nào|lúc nào|tháng nào|bao giờ|đổi|thay đổi|thế nào', text)) or _has(r'thai sản|thất nghiệp|\bốm\b|lương hưu|tự nguyện', text):
        return None
    return (f'Theo khoản 1 Điều 31 {LAW}, tiền lương làm căn cứ đóng bảo hiểm xã hội bắt buộc là tiền lương tháng, gồm phụ cấp và khoản bổ sung trả thường xuyên, ổn định. '
            f'Như vậy, từ tháng hưởng mức lương mới thì đóng theo {vnd(amounts[-1])}. Công ty phải báo điều chỉnh mức đóng với cơ quan bảo hiểm xã hội.')


def _allowance_or_pension(text: str) -> str | None:
    aged = re.search(r'(\d{2,3}) tuổi', text)
    if not (aged and int(aged[1]) >= 75 and _has(r'khuyết tật|trợ cấp xã hội|bảo trợ', text) and _has(r'cái nào|khoản nào|loại nào|cả hai|mức nào|chọn', text)):
        return None
    amounts = [round(amount.value) for amount in money_mentions(normalize(text)) if amount.value != 500_000]
    extra = ''
    if amounts:
        extra = f' Khoản đang nhận {vnd(amounts[0])} ' + ('cao hơn 500.000 đồng nên giữ khoản đó.' if amounts[0] > 500_000 else 'thấp hơn 500.000 đồng nên chuyển sang trợ cấp hưu trí xã hội.')
    return ('Theo khoản 1 Điều 3 Nghị định số 176/2025/NĐ-CP, vừa thuộc diện trợ cấp hưu trí xã hội vừa thuộc diện trợ cấp xã hội hằng tháng thì hưởng khoản cao hơn. '
            f'Như vậy, chỉ được nhận một khoản cao hơn, không cộng cả hai.{extra}')


def _card_gap(text: str) -> str | None:
    """Ngắt đóng bảo hiểm y tế một thời gian: thẻ dùng được từ ngày nào, còn 5 năm liên tục không. Mốc chung là 90 ngày."""
    gap = re.search(r'(\d{1,2}|một|hai|ba) (tháng|ngày)', re.sub(r'(?:chờ|đợi)[^.?!,]{0,12}30 ngày', '', text), re.I)
    if not gap or _has(r'triệu', text) or not _has(r'hết hạn|gián đoạn|đứt|ngắt|ngừng|ngưng|bỏ|quên|trễ|(?:không|chưa|dừng|nghỉ) (?:đóng|mua)', text):
        return None
    count = {'một': 1, 'hai': 2, 'ba': 3}.get(gap[1].lower()) or int(gap[1])
    days = count * (30 if gap[2].lower() == 'tháng' else 1)
    if _has(r'(?:5|05|năm) năm liên tục', text):
        return ('Theo điểm a khoản 1 Điều 18 Nghị định số 188/2025/NĐ-CP, gián đoạn tham gia bảo hiểm y tế trong vòng 90 ngày thì vẫn được tính là liên tục. '
                + (f'Như vậy, không mất, gián đoạn {gap[0]} vẫn trong vòng 90 ngày nên thời gian 5 năm liên tục vẫn được tính tiếp. Bạn nên đóng lại ngay.' if days <= 90 else
                   f'Như vậy, gián đoạn {gap[0]} đã quá 90 ngày nên thời gian 5 năm liên tục phải tính lại từ đầu.'))
    if not (_has(r'bảo hiểm y tế|bhyt', text) and _has(r'\b(?:đóng|mua|nộp)\b[^.?!]{0,20}(?:lại|tiếp|bù)|(?:đóng|mua) xong', text)
            and _has(r'dùng|chờ|đợi|giá trị|hiệu lực|khám', text)):
        return None
    if days < 90:
        return ('Theo khoản 9 Điều 13 Nghị định số 188/2025/NĐ-CP, thẻ bảo hiểm y tế có giá trị từ ngày đóng tiền, trừ người gián đoạn từ 90 ngày trở lên. '
                f'Như vậy, có, ngắt {gap[0]} chưa tới 90 ngày nên thẻ dùng được từ ngày đóng tiền, không phải chờ 30 ngày.')
    return (f'Theo điểm c khoản 3 Điều 16 {HEALTH}, người gián đoạn từ 90 ngày trở lên thì thẻ có giá trị sau 30 ngày kể từ ngày đóng đủ. '
            f'Như vậy, ngắt {gap[0]} là từ 90 ngày trở lên nên thẻ chỉ dùng được sau 30 ngày kể từ ngày đóng đủ tiền.')


LIFE_RULES = (card_at_75, _short_of_fifteen, _early_and_lost, _allowance_in_pay, _monthly_birth_pay, _months_before_birth, _stillbirth, _jobless_window, _card_gap, _pupil_health_fee, _pay_change, _allowance_or_pension, _said)


# ---- Hỏi cho hai người ----
_PERSON = (r'(?:(?:con|bé|cháu|đứa)(?: trai| gái| lớn| nhỏ)? \d{1,2} (?:tuổi|tháng)|(?:bố|ba|cha|mẹ|vợ|chồng|anh|chị|em|tôi|mình|ông|bà|cụ|chú|bác|cô|dì|cậu|thím|mợ|dượng|con trai|con gái|bạn)'
           r'(?: (?:tôi|em|mình|anh|chị|nội|ngoại|trai|gái|rể|dâu)){0,2})(?!\w)')
_STARTS = re.compile(rf'(?:^|,\s*(?:còn |và |nhưng )?|\s(?:còn|và)\s)({_PERSON})(?! (?:chồng|em|con))', re.I)
_EACH = re.compile(r'(?<!\w)(?:hai người |trong hai người |hai vợ chồng )?(?:mỗi (?:người|bé|con|cháu|đứa)|từng (?:người|bé|cháu)|người nào|ai)(?!\w)|(?:cả )?hai (?:người|bé|cháu|đứa|vợ chồng)(?!\w)', re.I)
_TOPIC = re.compile(r'thất nghiệp|bảo hiểm xã hội tự nguyện|đóng tự nguyện|nghỉ ốm|\bốm\b|thai sản|tai nạn lao động', re.I)


def split_people(text: str) -> list[tuple[str, str]] | None:
    """[(người, câu hỏi riêng của người đó)] khi câu hỏi nêu hai người với hai hoàn cảnh; một người thì None."""
    asked = next((m for m in _EACH.finditer(text) if len(re.findall(r'\d', text[:m.start()])) >= 2), None)
    if not asked:
        return None
    cut = max(text.rfind(', ', 0, asked.start()), text.rfind(' thì ', 0, asked.start()))
    if cut < 0:
        return None
    head = text[:cut]
    tail = re.sub(r'^(?:,|\s|thì\s)+', '', text[cut:])
    which = re.search(r'(?:người nào|ai)(?!\w)', asked[0], re.I)
    tail = re.sub(r'\s+', ' ', _EACH.sub(' có ' if which else ' ', tail)).strip(' ,?')
    if which and not re.search(r'\bkhông$', tail):
        tail += ' không'
    starts = list(_STARTS.finditer(head))
    if len(starts) != 2 or starts[0][1].lower() == starts[1][1].lower():
        return None
    parts = [head[starts[0].start(1):starts[1].start()], head[starts[1].start(1):]]
    if not all(re.search(r'\d', part) for part in parts):
        return None
    shared = re.search(r'\s(?:cùng|đều)\s+(.+)$', parts[1], re.I)
    if shared:
        parts = [f'{parts[0]} {shared[1]}', parts[1][:shared.start()] + ' ' + shared[1]]
    topics = {topic.lower() for part in parts for topic in _TOPIC.findall(part)}
    asks = []
    for start, part in zip(starts, parts):
        missing = [topic for topic in sorted(topics) if topic not in part.lower() and topic not in tail.lower()]
        part = re.sub(r'(\d+ (?:năm|tháng)) đóng(?: bảo hiểm)?\b', r'đóng \1', part)
        who = re.sub(r'(?<=\s)(?:tôi|em|mình)$|^(?:tôi|em|mình)$', 'bạn', start[1])
        asks.append((who, f'{part.strip()}{"".join(" " + topic for topic in missing)}, {tail}'))
    return asks


def told_for(who: str, fact: str) -> str:
    return fact.replace('Như vậy, ', f'Như vậy, phần của {who}: ', 1)


