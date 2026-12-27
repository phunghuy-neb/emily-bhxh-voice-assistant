"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 4 của đợt hỏi rộng (23/12):
học nghề, nghỉ phép, tiền phạt, ủy quyền, tăng lương hưu, viện phí chưa nêu mức thẻ, thai sản của cả hai vợ chồng.
Dạng hàng của _SAID giống asked_life: mẫu phải có, mẫu không được có, câu dữ kiện."""
import re
from datetime import date

from accident_facts import _company_months, _num
from asked_life import _DEAD, _JOBLESS, _JOIN, _ONCE, HEALTH, HOW_MANY, JOBS, LAW, SAFETY, _has, _said
from everyday_facts import extra_years_fact, hospital_bill_fact
from money import REFERENCE_LEVEL, money_mentions, normalize, salary_vnd, vnd
from paid_time import paid_months
from retirement_age import retirement_age
from sickness_facts import sickness_rate_fact

LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
JOB_DECREE = 'Nghị định số 374/2025/NĐ-CP'
_ON_JOBLESS_PAY = r'đang (?:hưởng|nhận|lãnh|lĩnh|ăn)[^.?!]{0,25}thất nghiệp|(?:hưởng|nhận|lãnh|lĩnh) (?:tiền |trợ cấp )*thất nghiệp mà'
_STOPPED = r'\bcắt\b|\bdừng\b|\bmất\b|chấm dứt|có sao|ảnh hưởng|bị gì|(?:hưởng|nhận|lãnh|lĩnh) tiếp'

_SAID = (
    ((_JOBLESS, r'học nghề|đào tạo nghề', r'tiền ăn'), r'triệu',
     f'Theo khoản 2 Điều 11 {JOB_DECREE}, người học nghề được hỗ trợ tiền ăn 50.000 đồng mỗi ngày thực học. Khoản 1 Điều này hỗ trợ học phí. '
     'Như vậy, có, bạn được hỗ trợ tiền ăn 50.000 đồng mỗi ngày thực học. Học phí được hỗ trợ tối đa 4.500.000 đồng một khóa dưới 3 tháng, hoặc 1.500.000 đồng một tháng nếu học từ 3 tháng.'),
    ((r'thất nghiệp|nghỉ việc|mất việc', r'học nghề|đào tạo nghề', r'(?:mấy|bao nhiêu) tháng|bao lâu'), r'nộp|\bhạn\b|đóng|công ty|triệu|\btiền\b',
     f'Theo khoản 3 Điều 37 {JOBS}, thời gian hỗ trợ học nghề theo thời gian học thực tế nhưng không quá 06 tháng. '
     'Như vậy, được hỗ trợ học nghề tối đa 6 tháng. Khóa từ 3 tháng trở lên thì mỗi tháng tối đa 1.500.000 đồng học phí.'),
    ((r'thất nghiệp|nghỉ việc|mất việc', r'học nghề|đào tạo nghề', rf'học phí|\btiền\b|tối đa|{HOW_MANY}'), r'nộp|\bhạn\b|điều kiện|công ty|triệu',
     f'Theo khoản 1 Điều 11 {JOB_DECREE}, học phí được hỗ trợ tối đa 4.500.000 đồng một khóa dưới 03 tháng, hoặc 1.500.000 đồng một tháng với khóa từ đủ 03 tháng. '
     f'Theo khoản 3 Điều 37 {JOBS}, tổng thời gian hỗ trợ không quá 06 tháng. '
     'Như vậy, học phí được hỗ trợ tối đa 4.500.000 đồng nếu khóa học dưới 3 tháng, hoặc 1.500.000 đồng một tháng nếu học từ 3 tháng. Ngoài ra còn được 50.000 đồng tiền ăn mỗi ngày thực học.'),
    ((_JOBLESS, r'(?:quên|chưa|không)[^.?!]{0,20}(?:nhận|lấy|lãnh|lĩnh)[^.?!]{0,12}tiền|(?:quên|chưa|không)[^.?!]{0,12}(?:tới|đến|đi) (?:nhận|lấy|lãnh|lĩnh)', r'\bmất\b|còn|sao|được không'), r'triệu|quyết định',
     f'Theo khoản 4 Điều 16 {JOB_DECREE}, quá 03 tháng từ ngày hết hạn hưởng mà không đến nhận tiền và không báo bằng văn bản thì coi như không có nhu cầu hưởng. '
     'Như vậy, để quá 03 tháng mà không nhận, không báo thì không được nhận khoản tiền đó nữa. Thời gian đóng tương ứng được xét bảo lưu cho lần sau. Còn trong 3 tháng thì bạn đến nhận ngay.'),
    ((_ON_JOBLESS_PAY, r'\bmở\b|kinh doanh|buôn bán|bán hàng|cửa hàng|\bquán\b|\btiệm\b|\bshop\b', _STOPPED + '|được không'), r'triệu',
     f'Theo khoản 1 Điều 19 {JOB_DECREE}, người có giấy chứng nhận đăng ký hộ kinh doanh hoặc đăng ký doanh nghiệp được xác định là có việc làm. '
     f'Theo điểm a khoản 4 Điều 41 {JOBS}, có việc làm thì bị chấm dứt hưởng. '
     'Như vậy, bạn đăng ký hộ kinh doanh thì bị coi là có việc làm và chấm dứt hưởng trợ cấp. Khi đó phải báo trung tâm dịch vụ việc làm trong 3 ngày làm việc để được bảo lưu những tháng còn lại.'),
    ((_ON_JOBLESS_PAY, r'\bbầu\b|có thai|mang thai|sinh con|\bđẻ\b', _STOPPED), r'triệu|đủ điều kiện|cả hai',
     f'Theo khoản 4 Điều 41 {JOBS}, các trường hợp bị chấm dứt hưởng gồm có việc làm, hưởng lương hưu, ra nước ngoài định cư và một số trường hợp khác, không có mang thai. '
     'Như vậy, không, mang thai hay sinh con không làm bạn mất trợ cấp thất nghiệp. Hằng tháng bạn vẫn phải thông báo tìm việc, làm qua Cổng Dịch vụ công quốc gia cũng được.'),
    ((r'thu hẹp|cắt giảm (?:nhân sự|lao động|nhân viên)|giảm biên chế|tái cơ cấu|thay đổi (?:cơ cấu|công nghệ)|lý do kinh tế|khó khăn', r'nghỉ việc|thôi việc|mất việc|cho nghỉ|cắt giảm', r'được (?:những )?(?:khoản |tiền |chế độ |quyền lợi )?(?:gì|nào)|khoản (?:gì|nào)|quyền lợi|trợ cấp'), r'triệu|bảo hiểm y tế',
     f'Theo khoản 1 Điều 47 {LABOUR}, người làm từ đủ 12 tháng mà mất việc do công ty thay đổi cơ cấu hoặc vì lý do kinh tế được trợ cấp mất việc làm. '
     f'Theo khoản 1 Điều 38 {JOBS}, đóng thất nghiệp từ đủ 12 tháng thì có trợ cấp thất nghiệp. '
     'Như vậy, bạn được hai khoản: công ty trả trợ cấp mất việc làm, và quỹ bảo hiểm trả trợ cấp thất nghiệp. Trợ cấp mất việc làm mỗi năm một tháng lương, ít nhất hai tháng, chỉ tính cho thời gian chưa đóng thất nghiệp.'),
    ((_ONCE, _JOBLESS, r'\bluôn\b|\bkèm\b|\bgồm\b|\bcả\b|\bchung\b|tính vào|có (?:rút|được|lấy|nhận)[^.?!]{0,25}thất nghiệp'), r'triệu|bao lâu|\d+ (?:năm|tháng)',
     f'Theo khoản 3 Điều 70 {LAW}, mức hưởng một lần chỉ tính theo số năm đã đóng bảo hiểm xã hội. Theo Điều 38 Luật Việc làm số 74/2025/QH15, trợ cấp thất nghiệp có điều kiện riêng. '
     'Như vậy, không, tiền rút bảo hiểm xã hội một lần không gồm bảo hiểm thất nghiệp. Trợ cấp thất nghiệp phải nộp hồ sơ riêng trong 3 tháng từ ngày nghỉ việc.'),
    ((_ONCE, r'(?:thời gian|số năm|năm|những năm)[^.?!]{0,15}(?:cũ|trước|đó)[^.?!]{0,20}(?:tính|cộng)'), r'triệu|\d+ năm',
     f'Theo khoản 3 Điều 5 {LAW}, thời gian đóng đã tính hưởng bảo hiểm xã hội một lần thì không được tính vào thời gian hưởng chế độ sau này. '
     'Như vậy, không, thời gian đã rút một lần không được tính nữa. Đi làm lại thì số năm đóng tính từ đầu.'),
    ((r'(?:rút|nhận|lấy|hưởng)[^.?!]{0,30}(?:bảo hiểm|bhxh|một lần|1 lần)|(?:bảo hiểm|bhxh)[^.?!]{0,20}(?:rút|một lần|1 lần)', r'định cư', r'được không|có (?:được|rút)|được (?:rút|nhận)'), rf'triệu|\d+ (?:năm|tháng)|{HOW_MANY}|thất nghiệp|giấy|hồ sơ|người nước ngoài|y tế',
     f'Theo điểm b khoản 1 Điều 70 {LAW}, người ra nước ngoài để định cư được hưởng bảo hiểm xã hội một lần. '
     'Như vậy, có, ra nước ngoài định cư thì được rút bảo hiểm xã hội một lần ngay, không phải chờ đủ 12 tháng. Cần thêm giấy tờ chứng minh việc định cư.'),
    # ---- Thai sản ----
    ((r'\bsinh\b|\bđẻ\b|thai sản', r'(?:còn|vẫn|chưa|rất|quá) (?:thấy )?(?:mệt|yếu|đau|khỏe|khoẻ|hồi phục|phục hồi|lại sức)', r'nghỉ thêm|thêm (?:mấy|vài|bao nhiêu)? ?ngày|được nghỉ'), r'triệu|sảy|sẩy|chồng|không lương|dưỡng sức',
     f'Theo khoản 1 Điều 60 {LAW}, trong 30 ngày sau khi hết thời gian nghỉ thai sản mà chưa phục hồi sức khỏe thì được nghỉ dưỡng sức. Khoản 3 Điều này cho hưởng 30% mức tham chiếu mỗi ngày. '
     f'Như vậy, có, bạn được nghỉ dưỡng sức tối đa 5 ngày nếu sinh thường, 7 ngày nếu sinh mổ, 10 ngày nếu sinh đôi, mỗi ngày {vnd(0.3 * REFERENCE_LEVEL)}. Bạn đề nghị với công ty, số ngày do công ty và công đoàn quyết định.'),
    # ---- Lương hưu ----
    ((r'ủy quyền|uỷ quyền|(?:nhận|lãnh|lĩnh|lấy)[^.?!]{0,25}(?:thay|hộ|giùm|giúp)\b', r'lương hưu|trợ cấp|tiền hưu', r'giấy|hồ sơ|thủ tục|cần gì|làm gì|thế nào|ra sao|làm sao'), r'triệu|\bmất\b|chết|thất nghiệp|giám định',
     f'Theo điểm d khoản 2 Điều 10 {LAW}, người hưởng được ủy quyền bằng văn bản cho người khác nhận lương hưu, trợ cấp. Văn bản có hiệu lực tối đa 12 tháng và phải được chứng thực. '
     'Như vậy, cần một văn bản ủy quyền có chứng thực. Văn bản này dùng tối đa 12 tháng, hết hạn thì làm lại.'),
    ((r'ủy quyền|uỷ quyền|(?:nhận|lãnh|lĩnh|lấy)[^.?!]{0,25}(?:thay|hộ|giùm|giúp)\b', r'lương hưu|trợ cấp|tiền hưu'), r'triệu|\bmất\b|chết|thất nghiệp|giám định',
     f'Theo điểm d khoản 2 Điều 10 {LAW}, người hưởng được ủy quyền bằng văn bản cho người khác nhận lương hưu, trợ cấp. Văn bản có hiệu lực tối đa 12 tháng và phải được chứng thực. '
     'Như vậy, có, người khác nhận thay được, chỉ cần văn bản ủy quyền có chứng thực. Văn bản này dùng tối đa 12 tháng, hết hạn thì làm lại.'),
    ((r'trưởng (?:thôn|bản|ấp|xóm)|tổ trưởng[^.?!]{0,5}dân phố|không chuyên trách|cán bộ xã', r'\d{2} tuổi', r'(?:quyền lợi|chế độ|được) (?:gì|nào)|làm sao', r'đóng[^.?!]{0,25}\b(?:[1-9]|1[0-4]) năm'), r'triệu',
     f'Theo điểm a khoản 1 Điều 70 {LAW}, đủ tuổi nghỉ hưu mà chưa đủ 15 năm đóng thì được hưởng một lần. Theo Điều 23 Luật này, không nhận một lần thì được chọn trợ cấp hằng tháng. '
     'Như vậy, chưa đủ 15 năm đóng nên chưa có lương hưu, bạn chọn một trong ba cách. Rút một lần, nhận trợ cấp hằng tháng từ khoản đã đóng, hoặc đóng tiếp tự nguyện cho đủ 15 năm.'),
    # ---- Tai nạn, bệnh ----
    ((r'tai nạn lao động|bệnh nghề nghiệp', r'chân giả|tay giả|mắt giả|răng giả|xe lăn|nạng|máy trợ thính|dụng cụ chỉnh hình'), r'triệu',
     f'Theo Điều 51 {SAFETY}, người bị tai nạn lao động tổn thương chức năng cơ thể được cấp tiền mua phương tiện trợ giúp, dụng cụ chỉnh hình theo niên hạn. '
     'Như vậy, quỹ bảo hiểm tai nạn lao động cấp tiền để mua chân tay giả và dụng cụ chỉnh hình, theo chỉ định của cơ sở chỉnh hình hoặc bệnh viện. Hết niên hạn thì được cấp lại.'),
    ((r'đánh nhau|bị đánh|ẩu đả|đâm chém|say rượu|tự tử', r'y tế|bhyt|\bthẻ\b', r'trả|thanh toán|chi|\bhưởng\b|dùng được'), r'triệu|công ty|lao động|đi làm về|\d+ ?%',
     f'Theo Điều 23 {HEALTH}, các trường hợp không được hưởng bảo hiểm y tế không có thương tích do đánh nhau, say rượu hay tự gây ra. '
     'Như vậy, có, bảo hiểm y tế vẫn trả chi phí điều trị thương tích theo mức hưởng của thẻ, thường là 80%. Bạn mang thẻ và giấy tờ tùy thân khi vào viện.'),
    # ---- Việc làm ----
    ((r'công ty|\bsếp\b|\bchủ\b|quản lý', r'phạt tiền|trừ (?:lương|tiền|\d)|cắt lương|phạt \d', r'\btrễ\b|\bmuộn\b|nội quy|lỗi|nghỉ không phép|vi phạm|kỷ luật'), r'bảo hiểm|bồi thường|làm hỏng|làm mất',
     f'Theo khoản 2 Điều 127 {LABOUR}, nghiêm cấm phạt tiền, cắt lương thay việc xử lý kỷ luật lao động. '
     'Như vậy, không, công ty không được phạt tiền hay cắt lương vì đi trễ hoặc vi phạm nội quy. Công ty chỉ được kỷ luật theo nội quy, như khiển trách.'),
    ((r'công ty|\bsếp\b|\bchủ\b|đơn vị', r'\bsổ\b', r'(?:không|chưa|chẳng)[^.?!]{0,12}(?:trả|chốt|đưa)|\bgiữ\b', r'đúng (?:luật )?(?:không|ko)|có quyền|được không|đúng hay sai|trái luật'), r'\bnợ\b|triệu',
     f'Theo điểm a khoản 3 Điều 48 {LABOUR}, khi chấm dứt hợp đồng công ty phải hoàn thành thủ tục xác nhận thời gian đóng bảo hiểm và trả lại sổ. '
     'Như vậy, không đúng, nghỉ việc thì công ty phải chốt và trả sổ bảo hiểm cho bạn. Bạn yêu cầu bằng văn bản, công ty vẫn không trả thì báo cơ quan bảo hiểm xã hội nơi công ty đóng.'),
    ((r'vốn (?:đầu tư )?nước ngoài|công ty nước ngoài|công ty của (?:nhật|hàn|đài loan|mỹ|trung quốc)', _JOIN, r'khác|giống|có phải|như nhau'), r'người nước ngoài|chuyên gia|triệu',
     f'Theo khoản 1 Điều 2 {LAW}, người lao động Việt Nam làm việc theo hợp đồng lao động từ đủ 01 tháng thì phải đóng bắt buộc, không phân biệt vốn của công ty. '
     'Như vậy, không khác, mức đóng và quyền lợi giống như ở công ty trong nước. Người lao động đóng 10,5%, công ty đóng 21,5% tiền lương.'),
    ((r'bảo hiểm xã hội|bhxh', r'tiếp (?:công )?dân|làm việc', r'thứ (?:bảy|7)|chủ nhật|cuối tuần|ngày nghỉ'), r'triệu|nghỉ việc|lương|công ty',
     'Theo khoản 1 Điều 8 Quyết định số 378/QĐ-BHXH, cơ quan bảo hiểm xã hội tiếp công dân thường xuyên vào các ngày làm việc trong tuần. '
     'Như vậy, không, cơ quan bảo hiểm xã hội tiếp dân vào ngày làm việc trong tuần, không nhận vào ngày nghỉ. Việc gấp thì gọi tổng đài 1900 9068 hoặc nộp qua Cổng Dịch vụ công quốc gia.'),
)


def _over_twenty_years(text: str) -> str | None:
    paid = paid_months(text)
    if not (_has(_ONCE, text) and paid and paid >= 240 and _has(r'được không|có được|rút được|được (?:rút|nhận)|có (?:rút|nhận)', text)) or _has(r'định cư|ung thư|bại liệt|xơ gan|lao nặng|aids|hiv|suy giảm|khuyết tật|triệu|nước ngoài|trong đó|tự nguyện|quân|công an', text):
        return None
    return (f'Theo điểm đ khoản 1 Điều 70 {LAW}, diện rút sau 12 tháng nghỉ việc chỉ dành cho người đóng chưa đủ 20 năm. '
            f'Như vậy, không, đã đóng {paid // 12} năm thì không được rút theo diện nghỉ việc 12 tháng. Bạn chờ đủ tuổi để nhận lương hưu. Chỉ được rút khi ra nước ngoài định cư, mắc bệnh hiểm nghèo hoặc suy giảm từ 81%.')


_FIRST_PAID = re.compile(r'(?:đóng|tham gia|đi làm)[^.?!,]{0,30}?\btừ (?:tháng (\d{1,2})\s*(?:/|năm)?\s*|năm )?(20\d{2})(?!\s*(?:đến|tới))', re.I)
_FROM_TO = re.compile(r'\btừ (?:năm )?(20\d{2}) (?:đến|tới) (?:năm )?(20\d{2})', re.I)


def _new_payer(text: str) -> str | None:
    first = _FIRST_PAID.search(text)
    if not (first and _has(_ONCE, text)) or (int(first[2]), int(first[1] or 1)) < (2025, 7) or _has(r'định cư|ung thư|bại liệt|xơ gan|lao nặng|aids|hiv|suy giảm|trước đó|triệu', text):
        return None
    since = f'tháng {int(first[1])}/{first[2]}' if first[1] else f'năm {first[2]}'
    return (f'Theo điểm đ khoản 1 Điều 70 {LAW}, diện rút sau 12 tháng nghỉ việc chỉ dành cho người đã đóng trước ngày 01/7/2025. '
            f'Như vậy, không, mới đóng lần đầu từ {since} thì không được rút theo cách chờ 12 tháng sau khi nghỉ việc. Thời gian đã đóng được bảo lưu. '
            'Chỉ được rút khi đủ tuổi mà chưa đủ 15 năm đóng, ra nước ngoài định cư hoặc mắc bệnh hiểm nghèo.')


def _whole_years(text: str) -> str | None:
    """Đóng từ năm này đến năm kia, rút một lần được bao nhiêu: không nêu tháng thì tính trọn cả hai năm và nói rõ."""
    span = _FROM_TO.search(text)
    if not (span and _has(_ONCE, text) and _has(HOW_MANY, text)) or paid_months(text) is not None or int(span[1]) < 2014 or int(span[2]) < int(span[1]):
        return None
    years = int(span[2]) - int(span[1]) + 1
    salary = salary_vnd(text)
    money = f', với bình quân {vnd(salary)} thì được {vnd(2 * years * salary)}' if salary else ''
    return (f'Theo điểm b khoản 3 Điều 70 {LAW}, mỗi năm đóng từ năm 2014 trở đi được 02 tháng bình quân tiền lương đóng. '
            f'Như vậy, đóng trọn từ đầu năm {span[1]} đến hết năm {span[2]} là {years} năm, được {2 * years} tháng bình quân{money}. Tháng nào không đóng thì trừ ra, số này chưa tính hệ số điều chỉnh.')


def _under_a_year(text: str) -> str | None:
    paid = paid_months(text)
    if not (_has(_ONCE, text) and paid and paid < 12 and _has(HOW_MANY, text)) or _has(r'thất nghiệp|\bmất\b|định cư|nghỉ (?:việc|làm)[^.?!]{0,15}tháng|triệu', text):
        return None
    return (f'Theo điểm c khoản 3 Điều 70 {LAW}, đóng chưa đủ một năm thì mức hưởng bằng số tiền đã đóng, không quá 02 tháng bình quân tiền lương đóng. '
            f'Như vậy, đóng {paid} tháng thì được nhận lại đúng số tiền đã đóng, tối đa 2 tháng bình quân tiền lương. Người đóng lần đầu từ ngày 01/7/2025 thì không được rút theo diện nghỉ việc 12 tháng.')


def _extra_when_retiring(text: str) -> str | None:
    if not _has(r'ngoài lương hưu', text):
        return None
    return extra_years_fact(f'{text} trợ cấp một lần')


def _few_months_short(text: str) -> str | None:
    lack = re.search(r'thiếu (\d{1,2}|một|hai|ba|bốn|năm|sáu) tháng', text, re.I)
    if not (lack and _has(r'\bhưu\b', text) and _has(r'đủ tuổi|đến tuổi|tới tuổi', text)) or _has(r'tự nguyện|triệu|thất nghiệp|\d+ năm|\bmất\b|chết', text):
        return None
    months = {'một': 1, 'hai': 2, 'ba': 3, 'bốn': 4, 'năm': 5, 'sáu': 6}.get(lack[1].lower()) or int(lack[1])
    if months > 6:
        return None
    return (f'Theo khoản 7 Điều 33 {LAW}, còn thiếu tối đa 06 tháng để đủ điều kiện hưởng lương hưu thì được đóng tiếp một lần cho số tháng còn thiếu. '
            f'Như vậy, {"có, " if _has("được không|có được", text) else ""}bạn đóng tiếp một lần cho {months} tháng còn thiếu là đủ điều kiện nhận lương hưu. Mức đóng mỗi tháng bằng phần của cả bạn và công ty trước khi nghỉ việc, đóng vào quỹ hưu trí và tử tuất.')


def _buy_the_rest(text: str) -> str | None:
    paid = paid_months(text)
    if not (paid and paid < 180 and _has(r'đủ tuổi|hết tuổi|đến tuổi|tới tuổi', text) and _has(r'mua (?:thêm|nốt|cho đủ)|đóng (?:thêm|bù|nốt|tiếp|cho đủ|một lần|1 lần)', text) and _has(r'được không|có được|có thể|cho phép|được (?:mua|đóng)', text)) or _has(r'triệu|\brút\b|bao nhiêu tiền|y tế|thất nghiệp', text):
        return None
    lack = 180 - paid
    rest = ' '.join(part for part in (f'{lack // 12} năm' if lack // 12 else '', f'{lack % 12} tháng' if lack % 12 else '') if part)
    said = (f'có, còn thiếu {rest} thì được đóng một lần cho đủ 15 năm để nhận lương hưu ngay' if lack <= 60
            else f'có, nhưng còn thiếu {rest} nên phải đóng tiếp hằng tháng, đến khi chỉ còn thiếu 5 năm mới được đóng một lần cho đủ')
    return (f'Theo khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP, người đủ tuổi nghỉ hưu mà còn thiếu không quá 05 năm thì được đóng tự nguyện một lần cho số năm còn thiếu. '
            f'Như vậy, {said}. Bạn đăng ký đóng tự nguyện tại cơ quan bảo hiểm xã hội hoặc điểm thu gần nhà.')


def _wife_short_husband_out(text: str) -> str | None:
    """Vợ mới đóng dưới 06 tháng, chồng cũng không đi làm: không ai đủ điều kiện (e1_62 23/12: nói ngày nghỉ của chồng)."""
    paid = re.search(r'(?:vợ|tôi|em|mình)[^.?!,]{0,30}\bđóng[^.?!,\d]{0,25}(\d) tháng', text, re.I)
    if not (paid and int(paid[1]) < 6 and _has(r'\bsinh\b|\bđẻ\b|thai sản', text) and _has(r'chồng[^.?!,]{0,15}(?:(?:không|chưa)[^.?!,]{0,10}(?:đi làm|đóng|có việc|việc làm|tham gia|bảo hiểm)|thất nghiệp|ở nhà|làm tự do)', text)) or _has(r'tự nguyện|triệu', text):
        return None
    who = 'bạn' if _has(r'\b(?:tôi|em|mình)\b[^.?!,]{0,30}đóng', text) else 'vợ'
    more = ' Sinh từ ngày 15 trở đi mà tháng sinh vẫn đóng thì tính cả tháng đó, thành đủ 6 tháng.' if paid[1] == '5' else ''
    return (f'Theo khoản 2 Điều 50 {LAW}, phải đóng bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh con. '
            f'Như vậy, chưa đủ điều kiện hưởng thai sản, vì {who} mới đóng {paid[1]} tháng mà cần đủ 6 tháng, còn chồng không đóng nên cũng không có trợ cấp một lần.{more}')


def _pension_raise(text: str) -> str | None:
    amounts = [round(amount.value) for amount in money_mentions(normalize(text))]
    if not (len(amounts) == 1 and _has(r'lương hưu', text) and _has(rf'(?:tăng|điều chỉnh|nâng)[^.?!]{{0,20}}{HOW_MANY}|{HOW_MANY}[^.?!]{{0,15}}tăng', text)) or _has(r'đã tăng|sau khi tăng|đóng|\brút\b|tối thiểu|dưới 3', text):
        return None
    raised = round(amounts[0] * 1.08)
    low = ' Người nghỉ hưu trước năm 1995 mà sau khi tăng vẫn dưới 3.800.000 đồng thì được tăng thêm nữa.' if raised < 3_800_000 else ''
    return ('Theo khoản 1 Điều 2 Nghị định số 162/2026/NĐ-CP, từ ngày 01/7/2026 lương hưu tăng thêm 8% trên mức của tháng 6/2026. '
            f'Như vậy, lương hưu {vnd(amounts[0])} được tăng thêm {vnd(raised - amounts[0])}, thành {vnd(raised)} mỗi tháng.{low}')


_NOT_MINE = r'không (?:phải )?(?:do |hoàn toàn do )?lỗi (?:của )?(?:mình|tôi|em|người lao động|bản thân)|(?:do )?lỗi (?:của )?(?:công ty|người khác|máy)|máy hỏng'
_MINE = r'(?:do )?lỗi (?:của )?(?:mình|tôi|em|bản thân|chính)|do (?:tôi|em|mình) tự|tự (?:tôi|em|mình) làm sai|tự làm sai|làm sai quy (?:trình|định)|bất cẩn'


def _company_pays_injury(text: str) -> str | None:
    level = re.search(r'(\d{1,3})\s*(?:%|phần trăm)', text)
    if not (level and 5 <= int(level[1]) <= 100 and _has(r'tai nạn lao động|bệnh nghề nghiệp|công nhân[^.?!]{0,15}tai nạn|tai nạn[^.?!]{0,20}(?:khi|lúc|đang) làm|tai nạn[^.?!]{0,40}làm sai', text) and _has(rf'công ty[^.?!]{{0,25}}(?:bồi thường|trả|đền|trợ cấp)[^.?!]{{0,20}}{HOW_MANY}', text)) or _has(r'\bquỹ\b|đi làm về|đường (?:đi|về)|\bchết\b', text):
        return None
    lost, salary = int(level[1]), salary_vnd(text)
    full, part = _company_months(lost)
    not_mine = _has(_NOT_MINE, text) or not _has('tai nạn', text)
    mine = not not_mine and _has(_MINE, text)
    who = 'người bị nạn' if _has(r'chồng|\bvợ\b|\bbố\b|\bba\b|\bmẹ\b|\bcon\b|\banh\b|\bchị\b|\bbạn\b|đồng nghiệp|công nhân', text) else 'bạn'
    money = lambda months: f'ít nhất {_num(months)} tháng tiền lương' + (f', là {vnd(months * salary)}' if salary else '')
    said = (f'công ty phải trợ cấp {money(part)}, vì tai nạn do lỗi của chính {who}' if mine else f'công ty phải bồi thường {money(full)}' if not_mine else
            f'công ty phải bồi thường {money(full)} nếu tai nạn không hoàn toàn do lỗi của {who}. Nếu do lỗi của chính {who} thì trợ cấp {money(part)}')
    basis = 'khoản 5' if mine else 'khoản 4'
    fund = 'trợ cấp hằng tháng' if lost >= 31 else 'trợ cấp một lần'
    return (f'Theo {basis} Điều 38 {SAFETY}, công ty {"trợ cấp ít nhất bằng 40% mức bồi thường khi tai nạn do lỗi của chính người lao động" if mine else "bồi thường khi tai nạn lao động không hoàn toàn do lỗi của người lao động"}. '
            f'Mức cụ thể theo Điều {4 if mine else 3} Thông tư số 28/2021/TT-BLĐTBXH. Như vậy, {said}. Ngoài ra quỹ bảo hiểm tai nạn lao động còn trả {fund} riêng.')


def _bill_without_card(text: str) -> str | None:
    """Có tiền viện mà không nêu mức hưởng của thẻ: dưới 15% lương cơ sở thì quỹ trả hết, còn lại lấy mức thường 80%."""
    amounts = {round(amount.value) for amount in money_mentions(normalize(text))}
    if hospital_bill_fact(text) or len(amounts) != 1 or not _has(r'\bkhám\b|nằm viện|viện phí|điều trị|chữa bệnh', text) or not _has(rf'\bhết\b|tốn|viện phí|hóa đơn|{HOW_MANY}|có phải trả', text):
        return None
    if _has(r'lương|liên tục|năm nay|trung ương|trái tuyến|không (?:có )?giấy|tự (?:đi|lên|ý)|dịch vụ|yêu cầu|\btư\b|sinh con|\bđẻ\b|thai|tai nạn|thuốc|chuyển viện|đồng chi trả|vận chuyển|thẻ (?:\d|của)|nghèo|\bhưu\b|\bđóng\b|\bmua\b|trẻ|\bcon\b|\bbé\b|\d+ tuổi|công an|bộ đội|người có công|không (?:có )?thẻ|chưa có thẻ', text):
        return None
    bill, floor = amounts.pop(), 0.15 * REFERENCE_LEVEL
    if bill < floor:
        return (f'Theo khoản 1 Điều 17 Nghị định số 188/2025/NĐ-CP, một lần khám đúng quy định mà chi phí dưới 15% mức lương cơ sở, là {vnd(floor)}, thì quỹ bảo hiểm y tế trả 100%. '
                + (f'Như vậy, không, lần khám hết {vnd(bill)} thấp hơn {vnd(floor)} nên bạn không phải trả gì, nếu khám đúng quy định.' if _has(r'có (?:phải|bị)|\bkhông$', text) and not _has(HOW_MANY, text) else
                   f'Như vậy, bạn không phải trả gì, nếu khám đúng quy định, vì lần khám hết {vnd(bill)} thấp hơn {vnd(floor)}.'))
    if bill <= 2 * floor and _has(r'miễn|khỏi (?:phải )?trả|không phải trả|trả hết|trả 100', text):
        return (f'Theo khoản 1 Điều 17 Nghị định số 188/2025/NĐ-CP, chỉ lần khám dưới 15% mức lương cơ sở, là {vnd(floor)}, mới được quỹ bảo hiểm y tế trả 100%. '
                f'Như vậy, không, {vnd(bill)} không thấp hơn {vnd(floor)} nên bạn vẫn phải trả phần của mình. Thẻ mức 80% thì bạn trả {vnd(bill * 0.2)}, nếu khám đúng quy định.')
    if _has(r'%|phần trăm', text) or not _has(r'đúng tuyến|đúng (?:nơi|chỗ|quy định)|nơi đăng ký|ban đầu|có giấy', text):
        return None
    return (f'Theo khoản 1 Điều 22 {HEALTH}, khám đúng quy định thì quỹ trả theo mức hưởng của thẻ, mức thường gặp là 80%. '
            f'Như vậy, thẻ mức 80% thì quỹ trả {vnd(bill * 0.8)}, bạn tự trả {vnd(bill * 0.2)}. Thẻ mức 95% thì bạn trả {vnd(bill * 0.05)}, thẻ mức 100% thì không phải trả.')


def _long_illness(text: str) -> str | None:
    """Bệnh phải chữa dài ngày: trong hạn mức năm hưởng 75%, sau đó 50, 55 hoặc 65% (khoản 2, 3 Điều 45)."""
    if not (_has(r'bệnh lao\b|\blao phổi|ung thư|suy thận|chạy thận|dài ngày|tâm thần|xơ gan|đột quỵ|\bhiv\b', text) and _has(r'nghỉ', text) and _has(rf'phần trăm|%|{HOW_MANY}', text)) or _has(r'y tế|bhyt|một lần|(?:nghỉ|về) hưu|lương hưu|suy giảm|thất nghiệp|dưỡng sức|\bvới con\b|\bcon\b', text):
        return None
    if _has(rf'{HOW_MANY} (?:ngày|tháng)', text) and not _has(r'tiền|phần trăm|%', text):
        return None
    if sickness_rate_fact(text):
        return None
    paid, salary = paid_months(text), salary_vnd(text)
    days = re.search(r'(\d{2,3}) ngày', text)
    rule = (f'Theo khoản 2 và khoản 3 Điều 45 {LAW}, nghỉ trong hạn mức của năm được 75% tiền lương đóng. Hết hạn mức mà bệnh thuộc danh mục chữa dài ngày thì được 65%, 55% hoặc 50%. ')
    if paid is None:
        return (f'{rule}Như vậy, trong 30, 40 hoặc 60 ngày làm việc đầu của năm được 75% lương đóng. Những ngày sau được 50% nếu đóng dưới 15 năm, 55% nếu đóng từ 15 năm, 65% nếu đóng từ 30 năm. '
                'Bệnh phải nằm trong danh mục bệnh dài ngày của Bộ Y tế.')
    limit, rate = (30, 50) if paid < 180 else (40, 55) if paid < 360 else (60, 65)
    said = f'đóng {paid // 12} năm thì {limit} ngày làm việc đầu của năm được 75% lương đóng, những ngày sau được {rate}% nếu bệnh thuộc danh mục dài ngày'
    if days and salary and int(days[1]) > limit:
        first, later = limit * salary * 0.75 / 24, (int(days[1]) - limit) * salary * rate / 100 / 24
        said += f'. Nghỉ {days[1]} ngày với lương {vnd(salary)} thì tổng khoảng {vnd(first + later)}'
    return f'{rule}Như vậy, {said}.'


def _yearly_leave(text: str) -> str | None:
    if not _has(r'(?:nghỉ |ngày )?phép(?: năm)?\b|nghỉ hằng năm', text) or not _has(rf'{HOW_MANY} (?:ngày|hôm)|{HOW_MANY} phép', text) or _has(r'không phép|giấy phép|xin phép|chưa (?:nghỉ|dùng)|còn \d|trả tiền|bảo hiểm|thai sản|\bốm\b', text):
        return None
    years = re.search(r'(\d{1,2}) năm', text)
    base = 16 if _has(r'đặc biệt nặng nhọc', text) else 14 if _has(r'nặng nhọc|độc hại|nguy hiểm|khuyết tật|chưa thành niên', text) else 12
    if not years:
        return (f'Theo khoản 1 Điều 113 {LABOUR}, làm đủ 12 tháng thì được nghỉ hằng năm hưởng nguyên lương. '
                f'Như vậy, mỗi năm được nghỉ phép {base} ngày làm việc. Cứ làm đủ 5 năm ở một công ty thì thêm 1 ngày.')
    worked = int(years[1])
    extra = worked // 5
    return (f'Theo Điều 114 {LABOUR}, cứ đủ 05 năm làm việc cho một công ty thì ngày nghỉ hằng năm tăng thêm 01 ngày. '
            f'Theo khoản 1 Điều 113 Bộ luật này, mức gốc là {base} ngày làm việc. '
            f'Như vậy, làm {worked} năm thì mỗi năm được nghỉ phép {base + extra} ngày, ' + (f'gồm {base} ngày và {extra} ngày thâm niên.' if extra else 'đủ 5 năm mới được thêm 1 ngày.'))


def _payment_after_raise(text: str) -> str | None:
    amounts = [round(amount.value) for amount in money_mentions(normalize(text))]
    change = re.search(r'(tăng|nâng|giảm|hạ) lương (?:từ )?', text, re.I)
    if change and len(amounts) == 1 and (first := re.search(r'từ (\d{1,2}(?:[.,]\d)?) lên', text, re.I)) and amounts[0] >= 1_000_000:
        # "từ 8 lên 10 triệu": số đầu dùng chung đơn vị với số sau.
        amounts.insert(0, round(float(first[1].replace(',', '.')) * 1_000_000))
    if not (change and len(amounts) == 2 and _has(r'đóng|trừ', text) and _has(rf'thêm {HOW_MANY}|(?:bớt|giảm) {HOW_MANY}|{HOW_MANY}[^.?!]{{0,10}}thêm', text)) or max(amounts) > 20 * REFERENCE_LEVEL or _has(r'thất nghiệp|tự nguyện|lương hưu|y tế', text):
        return None
    before, after = amounts
    gap = abs(after - before)
    more = 'thêm' if after > before else 'ít đi'
    return (f'Theo khoản 1 Điều 33 {LAW}, người lao động đóng 8% tiền lương vào quỹ hưu trí và tử tuất. Cộng 1,5% bảo hiểm y tế và 1% bảo hiểm thất nghiệp là 10,5%. '
            f'Như vậy, mỗi tháng bạn đóng {more} {vnd(gap * 0.105)}, từ {vnd(before * 0.105)} thành {vnd(after * 0.105)}. Trong đó riêng bảo hiểm xã hội {more} {vnd(gap * 0.08)}.')


def _voluntary_payer_died(text: str) -> str | None:
    if not (_has('tự nguyện', text) and _has(_DEAD, text) and _has(r'được (?:hưởng |nhận )?(?:những )?(?:gì|bao nhiêu|mấy)|quyền lợi|chế độ|tiền gì|có được', text)) or _has(r'bắt buộc|công ty|đang (?:hưởng|nhận) lương hưu|có lương hưu|(?:hằng|hàng) tháng|mai táng', text):
        return None
    paid = paid_months(text)
    rule = (f'Theo Điều 109 {LAW}, đóng từ đủ 60 tháng thì người lo mai táng được trợ cấp 10 lần mức tham chiếu. '
            'Theo Điều 110 Luật này, thân nhân được trợ cấp tuất một lần. ')
    if paid is not None and paid < 60:
        return f'{rule}Như vậy, thân nhân được trợ cấp tuất một lần bằng số tiền đã đóng. Đóng chưa đủ 60 tháng nên không có trợ cấp mai táng.'
    return (f'{rule}Như vậy, người lo mai táng được {vnd(10 * REFERENCE_LEVEL)}, và gia đình được trợ cấp tuất một lần. '
            'Tuất một lần tính mỗi năm đóng từ 2014 là 2 tháng bình quân thu nhập, trước 2014 là 1,5 tháng. Đóng tự nguyện thì không có tuất hằng tháng.')


_HER_SALARY = re.compile(r'\b(?:vợ(?: (?:tôi|em|mình|anh))?|bà xã)(?: (?:có|thì|được))? lương ', re.I)
_HIS_SALARY = re.compile(r'\b(?:chồng(?: (?:tôi|em|mình|chị))?|ông xã)(?: (?:có|thì|được))? lương ', re.I)
_MY_SALARY = re.compile(r'(?<!chồng )(?<!vợ )(?<!xã )\b(?:tôi|em|mình)(?: (?:có|thì|được))? lương ', re.I)


def _couple_birth_pay(text: str) -> str | None:
    """Lương của cả hai vợ chồng, hỏi mỗi người được bao nhiêu khi sinh: tính riêng từng người."""
    if not (_has(r'\bsinh\b|\bđẻ\b|thai sản', text) and _has(rf'mỗi người|hai vợ chồng|cả hai|từng người|vợ chồng', text) and _has(HOW_MANY, text)) or _has(r'tự nguyện|sảy|thất nghiệp|nhận nuôi|mang thai hộ|chưa đóng|không đóng', text):
        return None
    hers, his, mine = _HER_SALARY.search(text), _HIS_SALARY.search(text), _MY_SALARY.search(text)
    hers, his = hers or (mine if his else None), his or (mine if hers else None)
    if not hers or not his:
        return None
    pay = [round(next((amount.value for amount in money_mentions(normalize(text[at.end():]))), 0)) for at in (hers, his)]
    if not all(pay) or max(pay) > 20 * REFERENCE_LEVEL:
        return None
    twins, second, surgery = _has(r'(?:sinh|đẻ|con|thai) đôi|hai bé|2 bé', text), _has(r'(?:con|bé|đứa|lần) thứ (?:hai|2)', text), _has(r'\bmổ\b|phẫu thuật', text)
    months = 7 if twins or second else 6
    days = 14 if twins and surgery else 10 if twins or second else 7 if surgery else 5
    grant = 2 * REFERENCE_LEVEL * (2 if twins else 1)
    return (f'Theo khoản 1 Điều 59 {LAW}, trợ cấp thai sản mỗi tháng bằng 100% bình quân lương đóng 06 tháng gần nhất. Người chồng tính theo ngày, lấy mức tháng chia 24. '
            f'Như vậy, vợ được {vnd(months * pay[0])} cho {months} tháng nghỉ, cộng trợ cấp một lần {vnd(grant)}. '
            f'Chồng được {vnd(days * pay[1] / 24)} cho {days} ngày làm việc nghỉ khi vợ sinh. Hai người đều phải đang đóng bảo hiểm xã hội bắt buộc.')


def where_social_pension(text: str) -> str | None:
    aged = re.search(r'(\d{2,3}) tuổi', text)
    if not (aged and int(aged[1]) >= 75 and _has(r'(?:xin|nộp|làm|đăng ký|gửi)[^.?!]{0,35}(?:ở đâu|chỗ nào|nơi nào|cơ quan nào)', text) and _has(r'trợ cấp|hưu trí xã hội', text) and _has(r'(?:không|chưa) (?:có |được |hưởng )*lương hưu|hưu trí xã hội', text)):
        return None
    return ('Theo khoản 1 Điều 4 Nghị định số 176/2025/NĐ-CP, văn bản đề nghị hưởng trợ cấp hưu trí xã hội gửi Chủ tịch Ủy ban nhân dân cấp xã nơi cư trú, trong 10 ngày làm việc được giải quyết. '
            f'Như vậy, bạn nộp văn bản đề nghị ở Ủy ban nhân dân cấp xã nơi cư trú. Người {aged[1]} tuổi không có lương hưu được trợ cấp hưu trí xã hội 500.000 đồng mỗi tháng.')


_MAN = r'\b(?:bố|ba|cha|ông|chồng|anh|chú|bác trai|cậu|nam)\b'
_WOMAN = r'\b(?:mẹ|má|bà|vợ|chị|cô|dì|nữ|bác gái)\b'


def pension_verdict(text: str, today: date) -> str | None:
    """Một người nêu tuổi và số năm đóng, hỏi có được lương hưu không: nói thẳng đủ hay còn thiếu gì."""
    aged, paid = re.search(r'(\d{2}) tuổi(?: (\d{1,2}) tháng)?', text), paid_months(text)
    man, woman = _has(_MAN, text), _has(_WOMAN, text)
    if not (aged and paid and man != woman and _has(r'(?:hưởng|nhận|lãnh|lĩnh|có)[^.?!]{0,12}lương hưu|(?:nghỉ|về) hưu', text)) or _has(r'suy giảm|nặng nhọc|độc hại|hầm lò|triệu|tự nguyện', text):
        return None
    need = retirement_age('nam' if man else 'nu', today.year)
    old_enough = (int(aged[1]), int(aged[2] or 0)) >= need
    lack = 180 - paid
    needed = f'{need[0]} tuổi' + (f' {need[1]} tháng' if need[1] else '')
    years = f'{paid // 12} năm' + (f' {paid % 12} tháng' if paid % 12 else '')
    rule = f'Theo điểm a khoản 1 Điều 64 {LAW}, đủ tuổi nghỉ hưu và đóng từ đủ 15 năm thì được hưởng lương hưu. '
    if old_enough and lack <= 0:
        return f'{rule}Như vậy, có, {aged[0]} đã đủ tuổi nghỉ hưu và đóng {years} là đủ mức 15 năm.'
    missing = []
    if not old_enough:
        missing.append(f'{aged[0]} chưa đủ {needed}')
    if lack > 0:
        rest = ' '.join(part for part in (f'{lack // 12} năm' if lack // 12 else '', f'{lack % 12} tháng' if lack % 12 else '') if part)
        missing.append(('' if missing else f'{aged[0]} đã đủ tuổi nhưng ') + f'mới đóng {years}, còn thiếu {rest} mới đủ 15 năm')
    return f'{rule}Như vậy, chưa, vì {" và ".join(missing)}.'


def _rows(text: str) -> str | None:
    return _said(text, _SAID)


WORK_RULES = (_couple_birth_pay, _over_twenty_years, _new_payer, _whole_years, _under_a_year, _extra_when_retiring, _few_months_short, _buy_the_rest, _wife_short_husband_out, _pension_raise,
              _company_pays_injury, _bill_without_card, _long_illness, _yearly_leave, _payment_after_raise, _voluntary_payer_died, _rows)
