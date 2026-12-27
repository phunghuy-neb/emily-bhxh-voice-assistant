"""Quy định trả lời đúng điều được hỏi, đứng riêng một mình (vòng 1 hỏi rộng 384 câu, 23/12).

Hỏi "hồ sơ gồm những gì", "chậm nhất bao nhiêu ngày" thì các dữ kiện tính tiền, tính ngày nghỉ của cùng chế độ lại bật lên
và kéo lời đáp sang chuyện khác. Khi một quy định ở đây khớp thì chỉ đưa quy định đó cho Gemini.
"""
import re

from asked_cases import CASE_RULES
from asked_daily import DAILY_FIRST
from asked_health import HEALTH_AND_JOB_RULES
from asked_life import LIFE_RULES
from asked_more import MORE_RULES
from asked_work import WORK_RULES
from money import REFERENCE_LEVEL, salary_vnd, vnd
from paid_time import paid_months

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
JOBS = 'Luật Việc làm số 74/2025/QH15'
SAFETY = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'
HEALTH = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
JOBLESS_DECREE = 'Nghị định số 374/2025/NĐ-CP'
FINES = 'Nghị định số 283/2026/NĐ-CP'
HOW_MANY = r'(?:bao nhiêu|mấy)'


def _has(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.I))


# ---- Hồ sơ, hạn nộp, bao lâu có tiền, nộp ở đâu ----
# Mỗi việc: (câu nêu luật, câu kết quả).
_PAPERS = re.compile(r'hồ sơ[^.?!]{0,60}(?:gồm|có (?:những )?gì|(?:những )?gì\b|những giấy|giấy (?:tờ )?(?:gì|nào))|(?:giấy tờ|giấy|thủ tục) (?:gì|nào|những gì)|'
                     r'(?:cần|phải) (?:có |nộp |mang |chuẩn bị )?(?:những )?(?:giấy tờ|giấy|hồ sơ|thủ tục)|thủ tục[^.?!]{0,30}(?:thế nào|như thế nào|ra sao|làm sao|gồm)', re.I)
_WAIT = re.compile(r'(?:nộp|gửi|làm)[^.?!]{0,45}(?:hồ sơ|giấy|đơn)?[^.?!]{0,40}(?:bao lâu|mấy ngày|bao nhiêu ngày|khi nào|chừng nào|bao giờ|mất bao lâu)[^.?!]{0,20}'
                   r'(?:nhận|có (?:tiền|kết quả|lương)|lấy|lĩnh|được (?:tiền|nhận|giải quyết|chi trả|trả)|giải quyết|trả tiền|xong)|(?:bao lâu|mấy ngày|bao nhiêu ngày)[^.?!]{0,12}(?:giải quyết|có kết quả)', re.I)
_DEADLINE = re.compile(r'(?:nộp|gửi)\b[^.?!]{0,60}(?:chậm nhất|trong (?:vòng )?(?:bao lâu|mấy|bao nhiêu)|hạn (?:là )?(?:bao|mấy|cuối)|thời hạn|trước[^.?!]{0,15}(?:bao nhiêu|mấy) ngày|(?:mấy|bao nhiêu) (?:ngày|tháng)|bao lâu)|'
                       r'(?:thời hạn|hạn) nộp|(?:chậm nhất|trễ nhất)[^.?!]{0,30}nộp|(?:bao lâu|(?:mấy|bao nhiêu) (?:ngày|tháng)) (?:thì )?(?:tôi |em )?(?:phải|cần) nộp(?![^.?!]{0,15}(?:cơ quan|bảo hiểm))', re.I)
_WHERE = re.compile(r'nộp[^.?!]{0,60}(?:ở đâu|chỗ nào|nơi nào|cho ai|cơ quan nào|đến đâu)', re.I)
_FILING = re.compile(r'hồ sơ|giấy|đơn|thủ tục|nộp', re.I)
# Hỏi điều kiện, số tiền, hay đã trễ rồi thì để phần tính riêng lo.
_NOT_FILING = re.compile(r'bao nhiêu tiền|mấy tiền|\bđược (?:không|ko)\b|còn (?:được|kịp)|\btrễ\b|\bmuộn\b|quá (?:thời )?hạn|có được hưởng|được hưởng (?:gì|mấy|bao nhiêu)|(?:mấy|bao nhiêu) tháng (?:trợ cấp|thất nghiệp)|(?:mấy|bao nhiêu) (?:năm|tháng) (?:thì )?được|được (?:hưởng )?(?:mấy|bao nhiêu) tháng|làm giả|\bmất\b[^.?!]{0,8}(?:sổ|thẻ)|chốt sổ|đổi|sai|cấp lại|khám (?:bệnh|thai|giám định)', re.I)

_FILES = (
    (r'dưỡng sức', None),
    (r'tự nguyện[^?]*(?:thai sản|\bsinh\b|\bđẻ\b)|(?:thai sản|\bsinh\b|\bđẻ\b)[^?]*tự nguyện', dict(
        papers=(f'Theo khoản 1 Điều 96 {LAW}, hồ sơ hưởng trợ cấp thai sản là bản sao giấy khai sinh, trích lục khai sinh hoặc bản sao giấy chứng sinh của con. ',
                'chỉ cần nộp một trong ba giấy: giấy khai sinh, trích lục khai sinh hoặc giấy chứng sinh của con.'),
        deadline=(f'Theo khoản 1 Điều 97 {LAW}, người lao động nộp hồ sơ trong 60 ngày kể từ ngày sinh con. ', 'phải nộp hồ sơ trong 60 ngày kể từ ngày sinh con.'),
        wait=(f'Theo khoản 2 Điều 97 {LAW}, cơ quan bảo hiểm xã hội giải quyết trong 05 ngày làm việc kể từ ngày nhận đủ hồ sơ. ', 'nộp đủ hồ sơ thì 05 ngày làm việc là được giải quyết.'),
        where=(f'Theo khoản 1 Điều 97 {LAW}, người lao động nộp hồ sơ cho cơ quan bảo hiểm xã hội. ', 'hồ sơ nộp cho cơ quan bảo hiểm xã hội.'))),
    (r'thất nghiệp', dict(
        papers=(f'Theo khoản 1 Điều 14 {JOBLESS_DECREE}, hồ sơ gồm đề nghị hưởng trợ cấp thất nghiệp theo mẫu, giấy tờ xác nhận chấm dứt hợp đồng và sổ bảo hiểm xã hội. ',
                'Hồ sơ gồm ba thứ: đơn đề nghị theo mẫu, giấy tờ xác nhận chấm dứt hợp đồng, như quyết định thôi việc, và sổ bảo hiểm xã hội.'),
        deadline=(f'Theo điểm a khoản 2 Điều 14 {JOBLESS_DECREE}, người lao động nộp hồ sơ trong 03 tháng kể từ ngày chấm dứt hợp đồng. ', 'có 03 tháng kể từ ngày nghỉ việc để nộp hồ sơ.'),
        wait=(f'Theo khoản 3 Điều 39 {JOBS}, trợ cấp thất nghiệp tính từ ngày làm việc thứ 11 kể từ ngày nộp đủ hồ sơ. '
              f'Theo khoản 1 Điều 16 {JOBLESS_DECREE}, quyết định hưởng được xem xét trong 15 ngày làm việc. '
              'Theo khoản 2 Điều này, tiền được chi trong 05 ngày làm việc sau khi hết hạn nhận quyết định. ',
              'nộp đủ hồ sơ thì khoảng 15 ngày làm việc có quyết định, rồi thêm khoảng 05 ngày làm việc thì có tiền.'),
        where=(f'Theo điểm a khoản 2 Điều 14 {JOBLESS_DECREE}, hồ sơ nộp cho tổ chức dịch vụ việc làm công nơi muốn nhận trợ cấp, trực tiếp hoặc qua Cổng Dịch vụ công Quốc gia. ',
               'nộp hồ sơ ở tổ chức dịch vụ việc làm công nơi bạn muốn nhận trợ cấp, hoặc qua Cổng Dịch vụ công Quốc gia. Hạn nộp là 3 tháng kể từ ngày nghỉ việc.'))),
    (r'tai nạn lao động|bệnh nghề nghiệp', dict(
        papers=(f'Theo Điều 57 {SAFETY}, hồ sơ gồm sổ bảo hiểm xã hội và giấy ra viện hoặc trích sao hồ sơ bệnh án nếu điều trị nội trú. '
                'Hồ sơ còn có biên bản giám định mức suy giảm khả năng lao động và văn bản đề nghị theo mẫu. ',
                'Hồ sơ gồm sổ bảo hiểm xã hội, giấy ra viện, Biên bản giám định suy giảm khả năng lao động và văn bản đề nghị theo mẫu.'),
        wait=(f'Theo Điều 59 {SAFETY}, công ty nộp hồ sơ cho cơ quan bảo hiểm xã hội trong 30 ngày. Cơ quan bảo hiểm xã hội giải quyết trong 10 ngày kể từ ngày nhận đủ hồ sơ. ',
              'cơ quan bảo hiểm xã hội nhận đủ hồ sơ thì giải quyết trong 10 ngày.'),
        where=(f'Theo khoản 1 Điều 59 {SAFETY}, người sử dụng lao động nộp hồ sơ cho cơ quan bảo hiểm xã hội. ', 'bạn đưa giấy tờ cho công ty, công ty nộp cho cơ quan bảo hiểm xã hội.'))),
    (r'hưu trí xã hội', dict(
        papers=('Theo điểm a khoản 1 Điều 4 Nghị định số 176/2025/NĐ-CP, người đề nghị gửi văn bản đề nghị theo Mẫu số 01 đến Ủy ban nhân dân cấp xã nơi cư trú. ',
                'chỉ cần văn bản đề nghị theo Mẫu số 01, nộp ở Ủy ban nhân dân cấp xã nơi cư trú.'),
        wait=('Theo điểm b khoản 1 Điều 4 Nghị định số 176/2025/NĐ-CP, Chủ tịch Ủy ban nhân dân cấp xã xem xét và quyết định trong 10 ngày làm việc. ', 'nộp đơn xong thì trong 10 ngày làm việc có kết quả.'),
        where=('Theo điểm a khoản 1 Điều 4 Nghị định số 176/2025/NĐ-CP, đơn gửi Chủ tịch Ủy ban nhân dân cấp xã nơi cư trú, trực tiếp, qua bưu chính hoặc qua mạng. ',
               'nộp đơn ở Ủy ban nhân dân cấp xã nơi cư trú.'))),
    (r'\btuất\b|mai táng|qua đời|\bchết\b|người mất', dict(
        papers=(f'Theo khoản 1 Điều 90 {LAW}, thân nhân của người đang đóng hoặc đang bảo lưu nộp sổ bảo hiểm xã hội, giấy chứng tử hoặc trích lục khai tử và tờ khai của thân nhân. '
                'Theo khoản 2 Điều này, người mất đang hưởng lương hưu thì không cần sổ. ',
                'Hồ sơ gồm sổ bảo hiểm xã hội, giấy chứng tử hoặc trích lục khai tử, và tờ khai của thân nhân. Người mất đang hưởng lương hưu thì không cần sổ.'),
        deadline=(f'Theo khoản 1 và khoản 2 Điều 91 {LAW}, thân nhân nộp hồ sơ trong 90 ngày kể từ ngày người đó mất. ', 'phải nộp hồ sơ trong 90 ngày kể từ ngày người thân mất.'),
        wait=(f'Theo khoản 3 Điều 91 {LAW}, cơ quan bảo hiểm xã hội giải quyết trong 10 ngày làm việc kể từ ngày nhận đủ hồ sơ. ', 'cơ quan bảo hiểm xã hội nhận đủ hồ sơ thì giải quyết trong 10 ngày làm việc.'),
        where=(f'Theo khoản 1 và khoản 2 Điều 91 {LAW}, người mất đang đi làm thì nộp cho công ty, còn lại nộp cho cơ quan bảo hiểm xã hội. ',
               'người mất còn đang đi làm thì nộp cho công ty, còn đã nghỉ hoặc đang hưởng lương hưu thì nộp cho cơ quan bảo hiểm xã hội.'))),
    (r'(?:rút|lấy|hưởng|lãnh|nhận)[^?]{0,40}(?:một|1) lần|(?:bảo hiểm xã hội|bhxh) (?:một|1) lần|\brút\b[^?]{0,15}(?:bảo hiểm|bhxh)', dict(
        papers=(f'Theo khoản 1 Điều 78 {LAW}, hồ sơ hưởng bảo hiểm xã hội một lần gồm sổ bảo hiểm xã hội và văn bản đề nghị của người lao động. '
                'Ra nước ngoài định cư, mắc bệnh hiểm nghèo hoặc suy giảm từ 81% thì thêm giấy tờ chứng minh, theo khoản 2, khoản 3 và khoản 4 Điều này. ',
                'Hồ sơ gồm sổ bảo hiểm xã hội và văn bản đề nghị hưởng một lần. Đi định cư nước ngoài hoặc mắc bệnh hiểm nghèo thì thêm giấy tờ chứng minh.'),
        wait=(f'Theo khoản 3 Điều 79 {LAW}, cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc kể từ ngày nhận đủ hồ sơ. ', 'nộp đủ hồ sơ thì 07 ngày làm việc là được giải quyết.'),
        where=(f'Theo khoản 2 Điều 79 {LAW}, người lao động nộp hồ sơ cho cơ quan bảo hiểm xã hội. ', 'bạn tự nộp hồ sơ cho cơ quan bảo hiểm xã hội.'))),
    (r'lương hưu|nghỉ hưu|về hưu|hưu trí', dict(
        papers=(f'Theo khoản 1 Điều 77 {LAW}, người đang đi làm nộp sổ bảo hiểm xã hội và văn bản chấm dứt hợp đồng hoặc chấm dứt làm việc. '
                'Theo khoản 2 Điều này, người đã nghỉ và đang bảo lưu thì nộp sổ và văn bản đề nghị. Theo Điều 105 Luật này, người đóng tự nguyện cũng nộp sổ và văn bản đề nghị. ',
                'Hồ sơ gồm sổ bảo hiểm xã hội và quyết định nghỉ việc nếu đang đi làm. Người đã nghỉ việc hoặc đóng tự nguyện thì nộp sổ và văn bản đề nghị hưởng lương hưu.'),
        deadline=(f'Theo khoản 1 Điều 79 {LAW}, hồ sơ nộp trong thời hạn 20 ngày trước thời điểm đủ điều kiện hưởng lương hưu. ',
                  'hồ sơ nộp trong 20 ngày trước ngày đủ điều kiện hưởng lương hưu. Đang đi làm thì công ty nộp, đã nghỉ thì tự nộp.'),
        wait=(f'Theo khoản 3 Điều 79 {LAW}, cơ quan bảo hiểm xã hội giải quyết lương hưu trong 20 ngày kể từ ngày nhận đủ hồ sơ, không tính ngày lễ, tết. ', 'nộp đủ hồ sơ thì trong 20 ngày được giải quyết lương hưu.'),
        where=(f'Theo khoản 1 Điều 79 {LAW}, đang đi làm thì công ty nộp hồ sơ cho cơ quan bảo hiểm xã hội, đang bảo lưu thì người lao động tự nộp. ',
               'đang đi làm thì công ty nộp hồ sơ, còn đã nghỉ việc thì bạn tự nộp cho cơ quan bảo hiểm xã hội.'))),
    (r'thai sản|\bsinh\b|\bđẻ\b', dict(
        papers=(f'Theo khoản 1 Điều 61 {LAW}, hồ sơ của lao động nữ sinh con là bản sao giấy khai sinh, trích lục khai sinh hoặc giấy chứng sinh của con. '
                'Theo khoản 5 Điều này, người chồng cũng nộp một trong các giấy đó. ',
                'chỉ cần một trong ba giấy: giấy khai sinh, trích lục khai sinh hoặc giấy chứng sinh của con. Phải nghỉ dưỡng thai hoặc điều trị vô sinh thì thêm giấy của bệnh viện.'),
        deadline=(f'Theo khoản 1 Điều 62 {LAW}, người lao động nộp hồ sơ cho công ty chậm nhất 45 ngày kể từ ngày hết thời gian nghỉ thai sản. ', 'phải nộp hồ sơ cho công ty chậm nhất 45 ngày kể từ ngày hết thời gian nghỉ thai sản.'),
        wait=(f'Theo khoản 1 và khoản 3 Điều 62 {LAW}, công ty nộp hồ sơ trong 07 ngày làm việc. Sau đó cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc. '
              'Người đã nghỉ việc tự nộp thì được giải quyết trong 05 ngày làm việc. ',
              'công ty có 07 ngày làm việc để nộp, rồi cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc nữa. Đã nghỉ việc và tự nộp thì 05 ngày làm việc.'),
        where=(f'Theo khoản 1 và khoản 2 Điều 62 {LAW}, người lao động nộp hồ sơ cho công ty, nếu đã nghỉ việc trước khi sinh thì nộp cho cơ quan bảo hiểm xã hội. ',
               'đang đi làm thì nộp cho công ty, đã nghỉ việc trước khi sinh thì nộp cho cơ quan bảo hiểm xã hội.'))),
    (r'\bốm\b|ốm đau|nghỉ bệnh|nằm viện|nghỉ việc hưởng', dict(
        papers=(f'Theo khoản 1 Điều 47 {LAW}, nằm viện thì nộp giấy ra viện hoặc bản tóm tắt hồ sơ bệnh án. Theo khoản 2 Điều này, khám ngoại trú thì nộp giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội. ',
                'nằm viện thì cần giấy ra viện, còn khám ngoại trú thì cần giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.'),
        deadline=(f'Theo khoản 1 Điều 48 {LAW}, người lao động nộp hồ sơ cho công ty chậm nhất 45 ngày kể từ ngày trở lại làm việc. ', 'phải nộp giấy cho công ty chậm nhất 45 ngày kể từ ngày đi làm lại.'),
        wait=(f'Theo khoản 2 và khoản 3 Điều 48 {LAW}, công ty nộp hồ sơ trong 07 ngày làm việc. Sau đó cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc. ',
              'công ty có 07 ngày làm việc để nộp, rồi cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc nữa.'),
        where=(f'Theo khoản 1 Điều 48 {LAW}, người lao động nộp hồ sơ cho người sử dụng lao động. ', 'bạn nộp giấy cho công ty, công ty lập danh sách gửi cơ quan bảo hiểm xã hội.'))),
)


def _procedure(text: str) -> str | None:
    if not _FILING.search(text) or _NOT_FILING.search(text) or salary_vnd(text):
        return None
    asked = [name for name, pattern in (('papers', _PAPERS), ('wait', _WAIT), ('deadline', _DEADLINE), ('where', _WHERE)) if pattern.search(text)]
    if 'papers' in asked and 'deadline' in asked and not _has(r'gồm|(?:giấy tờ|giấy|thủ tục) (?:gì|nào)|những gì', text):
        asked.remove('papers')
    if 'wait' in asked and 'deadline' in asked and not _has(r'chậm nhất|thời hạn|hạn nộp|trong vòng', text):
        asked.remove('deadline')
    if not asked:
        return None
    file = next((steps for topic, steps in _FILES if re.search(topic, text, re.I)), None)
    given = [file[name] for name in asked if name in file] if file else []
    if not given:
        return None
    results = ' '.join(result[0].upper() + result[1:] for _, result in given)
    return ''.join(rule for rule, _ in given) + 'Như vậy, ' + (results if results.startswith('Hồ sơ') else results[0].lower() + results[1:])


# ---- Trốn đóng, chậm đóng ----
_EVASION_LIMIT = re.compile(rf'{HOW_MANY} (?:ngày|lâu|tháng)[^.?!]*trốn đóng|(?:coi|tính|gọi|xem|xử) là trốn đóng|(?:có phải|có) (?:là )?trốn đóng|(?:thế nào|khi nào|lúc nào)[^.?!]{{0,15}}(?:là )?trốn đóng|trốn đóng (?:là gì|khi nào)', re.I)
_ACT_OF_GOD = re.compile(r'\bbão\b|\blũ\b|\blụt\b|thiên tai|động đất|hỏa hoạn|\bcháy\b|dịch bệnh|bất khả kháng|hạn hán', re.I)
_EVENTS = ((r'hỏa hoạn|\bcháy\b', 'hỏa hoạn lớn', 'khoản 1'), (r'\bbão\b|\blũ\b|\blụt\b|thiên tai|động đất|hạn hán', 'thiên tai nặng', 'khoản 1'),
           (r'dịch bệnh', 'dịch bệnh nguy hiểm', 'khoản 2'))
_NOT_PAYING = re.compile(r'trốn đóng|chậm đóng|chậm nộp|nợ (?:tiền )?bảo hiểm|(?:không|chưa|chẳng) (?:chịu |kịp |thể )?(?:đóng|nộp)', re.I)


def _evasion(text: str) -> str | None:
    if not _has(r'bảo hiểm|bhxh|trốn đóng', text) or _has(r'tự nguyện', text):
        return None
    if _ACT_OF_GOD.search(text) and _NOT_PAYING.search(text):
        event, clause = next(((name, clause) for pattern, name, clause in _EVENTS if _has(pattern, text)), ('sự kiện bất khả kháng', 'khoản 4'))
        return (f'Theo {clause} Điều 4 Nghị định số 274/2025/NĐ-CP, chưa đóng được vì {event} thì không bị coi là trốn đóng, nếu cơ quan có thẩm quyền đã công bố. '
                f'Theo khoản 4 Điều 38 {LAW}, trường hợp này là chậm đóng. '
                f'Như vậy, công ty bị {event}, có công bố của cơ quan có thẩm quyền, thì không bị coi là trốn đóng. Công ty vẫn phải đóng đủ số tiền còn thiếu.')
    if _has(r'(?:đăng ký|khai|đóng|báo)[^.?!]{0,40}(?:lương|mức|triệu)', text) and _has(r'(?:trong khi|nhưng|mà|còn)[^.?!]{0,25}(?:thực|trả|nhận|lương thật|lĩnh)|thấp hơn (?:lương|thực|mức)|lương thật', text) and _has(r'trốn đóng', text):
        return (f'Theo điểm c khoản 1 Điều 39 {LAW}, đăng ký tiền lương làm căn cứ đóng thấp hơn quy định là trốn đóng. '
                'Theo khoản 1 Điều 41 Luật này, công ty phải đóng đủ phần thiếu và nộp thêm 0,03% mỗi ngày. '
                'Như vậy, có, khai lương với bảo hiểm thấp hơn lương phải đóng là trốn đóng. Bạn giữ hợp đồng, bảng lương làm bằng chứng và báo cơ quan bảo hiểm xã hội.')
    if _has(r'bảo hiểm y tế|bhyt', text) and _NOT_PAYING.search(text) and _has(r'hoàn trả|trả lại|hoàn lại|viện phí|tiền (?:khám|viện|thuốc)|bồi thường', text):
        return (f'Theo khoản 4 Điều 49 {HEALTH}, người sử dụng lao động chậm đóng hoặc trốn đóng phải hoàn trả chi phí khám chữa bệnh mà người lao động đã tự trả khi chưa có thẻ. '
                'Như vậy, công ty phải hoàn trả toàn bộ tiền khám chữa bệnh trong phạm vi và mức hưởng bảo hiểm y tế mà bạn đã trả. Bạn nên giữ hóa đơn và giấy tờ viện phí để đòi lại.')
    if _NOT_PAYING.search(text) and _has(r'bồi thường|đền bù|đền tiền', text) and not _has('tai nạn', text):
        return (f'Theo khoản 8 Điều 13 {LAW}, công ty không đóng hoặc đóng không đủ bảo hiểm mà gây thiệt hại thì phải bồi thường cho người lao động. '
                'Như vậy, có, bạn được đòi công ty bồi thường phần quyền lợi bị thiệt. Công ty không trả thì bạn khiếu nại hoặc khởi kiện ra Tòa án.')
    if _has(r'chậm đóng', text) and _has(r'trốn đóng', text) and _has(r'khác|phân biệt|giống', text):
        return (f'Theo Điều 38 {LAW}, chậm đóng là quá hạn mà chưa đóng đủ hoặc chưa đăng ký đủ người, trong vòng 60 ngày. '
                'Theo khoản 1 Điều 39 Luật này, trốn đóng là không đăng ký sau 60 ngày kể từ khi hết hạn, khai lương thấp hơn quy định, hoặc đã bị đôn đốc mà vẫn không đóng. '
                'Như vậy, khác nhau chủ yếu ở mốc 60 ngày: trong 60 ngày sau khi hết hạn là chậm đóng, quá 60 ngày là trốn đóng. '
                'Cả hai đều phải đóng đủ và nộp thêm 0,03% mỗi ngày, riêng trốn đóng còn có thể bị xử lý hình sự.')
    if _has(r'trừ[^.?!]{0,25}(?:lương|tiền)[^.?!]*(?:không|chưa|chẳng)[^.?!]{0,10}(?:nộp|đóng)', text) and _has(r'tội gì|\btội\b|bị (?:gì|sao|phạt|xử)|xử lý|hình sự', text):
        return (f'Theo khoản 1 Điều 9 {LAW}, chậm đóng, trốn đóng bảo hiểm xã hội là hành vi bị nghiêm cấm. '
                'Theo khoản 1 và khoản 2 Điều 41 Luật này, công ty trốn đóng phải đóng đủ, nộp thêm 0,03% mỗi ngày, bị phạt hành chính hoặc truy cứu trách nhiệm hình sự. '
                'Như vậy, công ty trừ lương mà không nộp là chậm đóng, quá 60 ngày sau hạn đóng và đã bị đôn đốc thì là trốn đóng. '
                'Công ty có thể bị phạt hành chính, nặng thì bị truy cứu trách nhiệm hình sự. Bạn giữ bảng lương làm bằng chứng và tố cáo với cơ quan bảo hiểm xã hội.')
    if _NOT_PAYING.search(text) and _has(rf'phạt[^.?!]*(?:{HOW_MANY}|mức|cao nhất|tối đa|thế nào|ra sao|không)', text) and not _has(r'\d+ (?:ngày|triệu)|thất nghiệp|y tế|bhyt|tôi (?:có )?bị phạt|chốt', text):
        late = _has(r'chậm|\bnợ\b', text) and not _has(r'trốn', text)
        rule, rate, kind = (('khoản 3 Điều 43', 'từ 12% đến 15%', 'chậm đóng') if late else ('khoản 2 Điều 44', 'từ 18% đến 20%', 'trốn đóng'))
        return (f'Theo {rule} {FINES}, công ty {kind} bảo hiểm xã hội bắt buộc bị phạt {rate} số tiền {kind}, tối đa 75.000.000 đồng. '
                f'Theo khoản 1 Điều {40 if late else 41} {LAW}, công ty còn phải đóng đủ và nộp thêm 0,03% mỗi ngày. '
                f'Như vậy, công ty {kind} bị phạt {rate} số tiền {kind}, cao nhất 75.000.000 đồng. Ngoài tiền phạt, công ty phải đóng đủ và nộp thêm 0,03% mỗi ngày trên số tiền còn thiếu.')
    if _EVASION_LIMIT.search(text):
        rule = (f'Theo khoản 1 Điều 39 {LAW}, quá 60 ngày kể từ khi hết hạn đăng ký mà chưa đăng ký là trốn đóng. '
                'Theo khoản 1 Điều 28 Luật này, công ty có 30 ngày để đăng ký bảo hiểm cho người mới vào làm. '
                'Đã đăng ký mà quá 60 ngày sau hạn đóng, đã bị đôn đốc mà vẫn không đóng, cũng là trốn đóng. ')
        months = re.search(r'(?:sau|được|quá|hơn)?\s*(\d{1,2}|một|hai|ba) tháng (?:làm|đi làm|vào làm)|(?:làm|vào làm|đi làm)[^.?!,]{0,15}?(\d{1,2}|một|hai|ba) tháng', text, re.I)
        if months and _has(r'đăng ký|(?:không|chưa) (?:chịu )?đóng', text):
            count = {'một': 1, 'hai': 2, 'ba': 3}.get((months[1] or months[2]).lower()) or int(months[1] or months[2])
            if count < 3:
                return (f'{rule}Như vậy, mới làm {count} tháng thì chưa bị coi là trốn đóng, '
                        + ('vì công ty còn trong 30 ngày để đăng ký.' if count < 1 else 'mà là chậm đăng ký. Phải quá khoảng 90 ngày kể từ ngày vào làm mới là trốn đóng.'))
            return f'{rule}Như vậy, làm {count} tháng mà công ty chưa đăng ký thì đã quá 90 ngày kể từ ngày vào làm, nên bị coi là trốn đóng. Bạn có thể tố cáo với cơ quan bảo hiểm xã hội.'
        return f'{rule}Như vậy, mốc là 60 ngày sau khi hết hạn: trong 60 ngày là chậm đóng, quá 60 ngày là trốn đóng.'
    return None


# ---- Ốm đau, thai sản ----
_SICK_WORD = r'\bốm\b|nghỉ bệnh|nằm viện'
_BIRTH_WORD = r'\bsinh\b|\bđẻ\b|thai sản'
_WIFE = r'(?:vợ|bà xã)[^.?!]{0,20}(?:sinh|đẻ)|\bchồng\b[^?]*(?:vợ|sinh|đẻ)'


def _sick_and_birth(text: str) -> str | None:
    if _has(_SICK_WORD, text) and _has(r'nửa ngày|nửa buổi|một buổi|không trọn ngày|(?<!\d)[1-3] (?:tiếng|giờ)\b', text):
        return (f'Theo khoản 5 Điều 45 {LAW}, nửa ngày ốm được bằng một nửa mức hưởng của một ngày. Nghỉ dưới nửa ngày tính là nửa ngày, từ nửa ngày đến dưới một ngày tính là một ngày. '
                'Như vậy, nghỉ ốm nửa ngày hay vài tiếng đều tính là nửa ngày, được một nửa tiền ốm đau của một ngày. Một ngày bằng 75% tiền lương tháng đóng bảo hiểm chia cho 24.')
    if 'dưỡng sức' in text.lower():
        return _recovery(text)
    if _has(_WIFE, text) and _has(rf'trong (?:vòng )?{HOW_MANY} ngày|(?:bắt đầu|phải) nghỉ[^.?!]*(?:khi nào|lúc nào|{HOW_MANY} ngày kể từ)|hạn[^.?!]*nghỉ|để dành|nghỉ (?:sau|muộn)', text):
        return (f'Theo khoản 3 Điều 53 {LAW}, người chồng phải bắt đầu nghỉ trong 60 ngày kể từ ngày vợ sinh con. '
                'Như vậy, bạn phải bắt đầu nghỉ trong vòng 60 ngày kể từ ngày vợ sinh. Có thể chia làm nhiều lần, nhưng lần cuối cũng phải bắt đầu trong 60 ngày đó.')
    salary, told = salary_vnd(text), re.search(r'nghỉ (?:được |đủ )?0?(\d{1,2}) ngày', text, re.I)
    # Chỉ khi đã nói nghỉ mấy ngày; sinh đôi, sinh mổ hay hai người hai mức lương thì phần thai sản riêng tính đủ hơn.
    if (salary and told and int(told[1]) <= 5 and _has(_WIFE, text) and len(re.findall(r'triệu|\btr\b|\bcủ\b', text, re.I)) < 2
            and _has(r'bao nhiêu(?! ngày)|mấy (?:tiền|đồng|triệu)', text) and not _has(r'một lần|1 lần|10 ngày|dân số|con thứ', text)):
        days = int(told[1])
        return (f'Theo khoản 2 Điều 59 {LAW}, tiền mỗi ngày nghỉ của người chồng bằng mức bình quân lương đóng bảo hiểm 06 tháng gần nhất chia cho 24. '
                f'Như vậy, bình quân {vnd(salary)} thì nghỉ {days} ngày tổng cộng được {vnd(salary / 24 * days)}, mỗi ngày {vnd(salary / 24)}.')
    visit = re.search(r'khám thai', text, re.I)
    if salary and visit and _has(r'bao nhiêu|mấy (?:tiền|đồng)', text) and not _has(r'\d+ lần|đủ', text):
        told = re.search(r'(\d|một|hai) ngày', text, re.I)
        days = {'một': 1, 'hai': 2}.get(told[1].lower()) or int(told[1]) if told else 1
        return (f'Theo khoản 2 Điều 59 {LAW}, tiền mỗi ngày nghỉ khám thai bằng mức bình quân lương đóng bảo hiểm 06 tháng gần nhất chia cho 24. '
                f'Như vậy, bình quân {vnd(salary)} thì nghỉ khám thai {days} ngày tổng cộng được {vnd(salary / 24 * days)}. Được nghỉ khám thai tối đa 05 lần, mỗi lần không quá 02 ngày.')
    if _has(r'dưỡng thai', text) and _has(r'thai sản|điều kiện|đóng', text):
        return (f'Theo khoản 3 Điều 50 {LAW}, điều kiện nhẹ hơn cho người đã đóng bắt buộc từ đủ 12 tháng và phải nghỉ dưỡng thai theo chỉ định của bác sĩ. Người đó chỉ cần đóng đủ 03 tháng trong 12 tháng trước khi sinh. '
                'Như vậy, phải nghỉ dưỡng thai thì được hưởng thai sản nếu tổng đã đóng từ đủ 12 tháng và có đủ 03 tháng trong 12 tháng trước khi sinh. Cần giấy xác nhận của bệnh viện về việc nghỉ dưỡng thai.')
    if 'tự nguyện' in text.lower() and _has(_BIRTH_WORD, text) and _has(rf'điều kiện|{HOW_MANY} (?:tháng|lâu)|bao lâu', text) and not _has(r'\d+ tháng', text):
        return (f'Theo khoản 1 Điều 94 {LAW}, người đóng tự nguyện được trợ cấp thai sản khi đã đóng từ đủ 06 tháng trong 12 tháng trước khi sinh con. '
                'Như vậy, cần đóng từ đủ 06 tháng trong 12 tháng trước khi sinh. Vừa có tháng bắt buộc vừa có tháng tự nguyện thì được cộng lại. Mức trợ cấp là 2.000.000 đồng cho mỗi con.')
    if _has(rf'đi làm (?:lại |trở lại )?(?:sớm|trước)', text) and _has(_BIRTH_WORD, text) and _has(r'điều kiện|cần gì|phải (?:làm )?gì|thủ tục|bao lâu|mấy tháng', text):
        return (f'Theo khoản 4 Điều 139 {LABOUR}, lao động nữ được đi làm sớm khi đã nghỉ ít nhất 04 tháng, báo trước và được công ty đồng ý. '
                'Còn phải có xác nhận của cơ sở khám bệnh, chữa bệnh là đi làm sớm không hại sức khỏe. '
                'Như vậy, cần ba điều kiện: đã nghỉ đủ 04 tháng, công ty đồng ý, và có xác nhận của cơ sở khám bệnh. Khi đó vừa có lương vừa vẫn nhận trợ cấp thai sản.')
    return None


def _recovery(text: str) -> str | None:
    """Dưỡng sức sau ốm (Điều 46) và sau thai sản (Điều 60)."""
    daily, birth = REFERENCE_LEVEL * 0.3, _has(_BIRTH_WORD, text)
    if birth and _has(r'đi làm (?:lại )?(?:sớm|trước)|trước (?:hạn|khi hết)', text):
        return (f'Theo khoản 4 Điều 60 {LAW}, lao động nữ đi làm trước khi hết thời gian nghỉ thai sản thì không áp dụng chế độ dưỡng sức. '
                'Như vậy, đi làm sớm trước hạn thì không còn được nghỉ dưỡng sức sau thai sản.')
    if birth and not _has(r'\bsảy\b|chia|tách|nhiều (?:đợt|lần)|\d+ ngày', text):
        cases = ((r'đôi|\bba\b|hai con|từ 2 con', 10, 'sinh từ hai con trở lên', 'điểm a'), (r'\bmổ\b|phẫu thuật', 7, 'sinh mổ', 'điểm b'), (r'sinh thường|đẻ thường|thường|một con|1 con', 5, 'sinh thường một con', 'điểm c'))
        case = next(((days, name, point) for pattern, days, name, point in cases if _has(pattern, text)), None)
        if case:
            days, name, point = case
            return (f'Theo {point} khoản 2 Điều 60 {LAW}, {name} thì được nghỉ dưỡng sức tối đa {days:02d} ngày. Theo khoản 3 Điều này, mỗi ngày được 30% mức tham chiếu, là {vnd(daily)}. '
                    f'Như vậy, {name} được nghỉ dưỡng sức tối đa {days:02d} ngày, mỗi ngày {vnd(daily)}, tổng cộng được {vnd(daily * days)}. Phải nghỉ trong 30 ngày đầu sau khi hết thai sản và sức khỏe chưa phục hồi.')
    if not birth and _has(rf'(?:mỗi|một|1) ngày[^.?!]{{0,25}}{HOW_MANY}|{HOW_MANY}[^.?!]{{0,15}}(?:mỗi|một|1) ngày', text) and not _has(r'tai nạn|bệnh nghề nghiệp', text):
        return (f'Theo khoản 3 Điều 46 {LAW}, mỗi ngày nghỉ dưỡng sức sau ốm đau được 30% mức tham chiếu. '
                f'Như vậy, mỗi ngày nghỉ dưỡng sức sau ốm được {vnd(daily)}. Mức này như nhau cho mọi người, không theo lương.')
    told = re.search(rf'(?:ốm|bệnh)[^.?!\d]{{0,20}}(\d{{1,3}}) ngày', text, re.I)
    if not birth and _has(_SICK_WORD + r'|\bbệnh\b', text) and (told or _has(rf'từ {HOW_MANY} ngày|{HOW_MANY} ngày[^.?!]*(?:mới|thì)[^.?!]*dưỡng sức|điều kiện', text)):
        rule = f'Theo khoản 1 Điều 46 {LAW}, nghỉ hưởng chế độ ốm đau từ đủ 30 ngày trở lên trong một năm mà sức khỏe chưa phục hồi thì mới được nghỉ dưỡng sức. '
        if told and int(told[1]) < 30:
            return f'{rule}Như vậy, mới nghỉ ốm {told[1]} ngày thì chưa được nghỉ dưỡng sức, vì phải nghỉ ốm từ đủ 30 ngày trong năm.'
        if told:
            return (f'{rule}Theo khoản 2 Điều này, tối đa 05 ngày, sau phẫu thuật thì 07 ngày, bệnh cần chữa trị dài ngày thì 10 ngày. '
                    f'Như vậy, có, đã nghỉ ốm {told[1]} ngày mà sức khỏe chưa phục hồi thì được nghỉ dưỡng sức từ 5 đến 10 ngày tùy bệnh. Mỗi ngày được {vnd(daily)}.')
        if not told:
            return f'{rule}Như vậy, phải nghỉ ốm từ đủ 30 ngày trong năm thì mới được nghỉ dưỡng sức. Mỗi ngày dưỡng sức được {vnd(daily)}.'
    return None


# ---- Hưu trí, một lần, tử tuất ----
_HARD_JOB = re.compile(r'dệt may|may mặc|nặng nhọc|độc hại|nguy hiểm|mầm non|lái xe|thợ hàn|luyện kim|đúc|khai thác đá|điện cao thế|chế biến thủy sản|cầu đường', re.I)
_EARLY = r'(?:nghỉ|về) hưu (?:sớm|trước)|hưu (?:sớm|trước tuổi)|sớm (?:hơn )?(?:mấy|bao nhiêu) tuổi|(?:nghỉ|về) sớm'


_BOTH = re.compile(r'(\d{1,2}) năm[^.?!\d]{0,30}(?:bắt buộc|tự nguyện)[^.?!\d]{0,25}(\d{1,2}) năm|(?:bắt buộc|tự nguyện)[^.?!\d]{0,12}(\d{1,2}) năm[^.?!\d]{0,30}(?:bắt buộc|tự nguyện)[^.?!\d]{0,12}(\d{1,2}) năm', re.I)


def _years_and_scheme(text: str) -> str | None:
    """Cộng hai loại, rút rồi đóng lại, tự nguyện có những chế độ gì."""
    voluntary = 'tự nguyện' in text.lower()
    both = _BOTH.search(text)
    if both and voluntary and _has('bắt buộc', text) and _has(r'cộng|tổng|gộp|lương hưu|nghỉ hưu', text) and not _has(r'triệu|sinh năm|\d{2} tuổi|tuất|mất|một lần', text):
        first, second = (int(year) for year in both.groups() if year)
        total = first + second
        result = (f'tổng cộng là {total} năm, đã đủ 15 năm nên được hưởng lương hưu khi đủ tuổi nghỉ hưu' if total >= 15
                  else f'tổng cộng là {total} năm, còn thiếu {15 - total} năm nữa mới đủ 15 năm để hưởng lương hưu')
        return ('Theo khoản 1 Điều 17 Nghị định số 158/2025/NĐ-CP, thời gian tính hưởng hưu trí là tổng thời gian đóng tự nguyện và bắt buộc. '
                f'Như vậy, được cộng: {first} năm và {second} năm {result}.')
    if _has(r'(?:hưởng|nhận|lĩnh|lãnh|có) lương hưu|(?:nghỉ|về) hưu rồi', text) and voluntary and _has(r'đóng|tham gia', text) and _has(r'có được|được không|tăng|tiếp', text) and not _has(r'\d+ năm|chưa đủ|để (?:có|được|hưởng) lương hưu|đủ tuổi', text):
        return (f'Theo điểm a khoản 4 Điều 2 {LAW}, người đang hưởng lương hưu không thuộc đối tượng tham gia bảo hiểm xã hội tự nguyện. '
                'Như vậy, không được, đang hưởng lương hưu thì không đóng thêm bảo hiểm xã hội tự nguyện để tăng lương hưu. Lương hưu tăng khi Nhà nước điều chỉnh.')
    if _has(r'\brút\b[^.?!]{0,40}(?:rồi|hết)|(?:rút|nhận|hưởng|lấy)[^.?!]{0,40}(?:một lần|1 lần)', text) and not _has('lương hưu', text) and _has(r'đóng (?:lại|tiếp|mới|nữa)|tham gia lại|đi làm lại|cộng (?:dồn|lại|thêm)', text) and _has(r'bảo hiểm|bhxh', text) and not _has(r'triệu|thất nghiệp|trả lại|nộp lại|hoàn', text):
        return (f'Theo khoản 3 Điều 5 {LAW}, thời gian đóng đã tính hưởng bảo hiểm xã hội một lần thì không được tính vào thời gian hưởng chế độ sau này. '
                'Như vậy, đã rút một lần thì vẫn được đóng lại, nhưng số năm đóng tính lại từ đầu. Những năm đã rút không được cộng nữa.')
    if voluntary and _has(r'\bốm\b|ốm đau|nghỉ bệnh|thất nghiệp', text) and _has(r'có được|được (?:hưởng|trợ cấp|không)|có (?:chế độ|tiền)|không', text) and not _has(r'bắt buộc|\d+ (?:năm|tháng)|chuyển sang|nghỉ việc|sau khi|đang (?:hưởng|nhận|lãnh)', text):
        lacks = ' và '.join(name for name, pattern in (('chế độ ốm đau', r'\bốm\b|ốm đau|nghỉ bệnh'), ('trợ cấp thất nghiệp', 'thất nghiệp')) if _has(pattern, text))
        return (f'Theo khoản 3 Điều 4 {LAW}, bảo hiểm xã hội tự nguyện có trợ cấp thai sản, hưu trí, tử tuất và bảo hiểm tai nạn lao động. '
                f'Như vậy, đóng tự nguyện thì không có {lacks}. Người ốm đau khám chữa bệnh thì dùng thẻ bảo hiểm y tế.')
    if _has(r'mức tham chiếu', text) and _has(r'là gì|bao nhiêu|là mấy|nghĩa là', text) and not _has(r'mai táng|một lần|dưỡng sức|đóng|hưởng|phần trăm|%|trợ cấp|suy giảm', text):
        return (f'Theo khoản 1 Điều 7 {LAW}, mức tham chiếu là mức tiền do Chính phủ quyết định, dùng để tính mức đóng, mức hưởng một số chế độ. '
                'Theo khoản 13 Điều 141 Luật này, khi chưa bãi bỏ mức lương cơ sở thì mức tham chiếu bằng mức lương cơ sở. '
                f'Như vậy, mức tham chiếu hiện nay bằng mức lương cơ sở, là {vnd(REFERENCE_LEVEL)}. Mức này dùng để tính trợ cấp mai táng, dưỡng sức, trợ cấp khi sinh con và mức đóng cao nhất.')
    if _has(r'(?:lương|mức|tiền lương|căn cứ)[^.?!]{0,30}đóng[^.?!]{0,30}(?:thấp nhất|tối thiểu|cao nhất|tối đa)|(?:thấp nhất|tối thiểu|cao nhất|tối đa)[^.?!]{0,30}(?:lương|mức)[^.?!]{0,15}đóng', text) and not _has(r'tự nguyện|triệu|y tế|bhyt|thất nghiệp|tôi đóng|phải đóng|công ty|vùng', text):
        highest = _has('cao nhất|tối đa', text)
        limit = (f'mức lương đóng cao nhất là {vnd(20 * REFERENCE_LEVEL)}, thấp nhất là {vnd(REFERENCE_LEVEL)}' if highest
                 else f'mức lương đóng thấp nhất là {vnd(REFERENCE_LEVEL)}, cao nhất là {vnd(20 * REFERENCE_LEVEL)}')
        return (f'Theo điểm đ khoản 1 Điều 31 {LAW}, tiền lương làm căn cứ đóng bắt buộc thấp nhất bằng mức tham chiếu, cao nhất bằng 20 lần mức tham chiếu. '
                f'Như vậy, {limit}, tính theo mức tham chiếu hiện nay {vnd(REFERENCE_LEVEL)}.')
    extra = re.search(r'\b(nam|nữ)\b[^.?!\d]{0,25}đóng[^.?!\d]{0,20}(\d{2}) năm', text, re.I)
    if extra and _has(r'(?:một|1) lần|thêm|dư|thừa', text) and _has(rf'{HOW_MANY} tháng', text) and not _has(r'triệu|tuổi|\brút\b', text):
        base = 35 if extra[1].lower() == 'nam' else 30
        over = int(extra[2]) - base
        if over > 0:
            months = f'{over / 2:g}'.replace('.', ',')
            return (f'Theo khoản 1 và khoản 2 Điều 68 {LAW}, lao động nam đóng trên 35 năm, lao động nữ đóng trên 30 năm thì khi nghỉ hưu được thêm trợ cấp một lần. '
                    'Mỗi năm đóng cao hơn được 0,5 tháng bình quân tiền lương. '
                    f'Như vậy, lao động {extra[1].lower()} đóng {extra[2]} năm thì dư {over} năm, được thêm {months} tháng bình quân tiền lương. Năm nào đóng sau khi đã đủ tuổi nghỉ hưu thì được 02 tháng thay vì 0,5 tháng.')
    aged, pay = re.search(r'(\d{2}) tuổi', text), salary_vnd(text)
    if aged and int(aged[1]) >= 70 and _has(r'lương hưu', text) and not _has(r'(?:không|chưa) (?:có |được |hưởng )*lương hưu', text) and _has(r'500 ?(?:nghìn|ngàn|k|\.000)|hưu trí xã hội|trợ cấp (?:người già|người cao tuổi|xã hội|hằng tháng|hàng tháng)', text):
        low = pay is not None and pay < 500_000
        return ('Theo điểm b khoản 1 Điều 2 Nghị định số 176/2025/NĐ-CP, trợ cấp hưu trí xã hội chỉ dành cho người không có lương hưu, hoặc lương hưu thấp hơn 500.000 đồng mỗi tháng. '
                + (f'Như vậy, lương hưu thấp hơn 500.000 đồng mỗi tháng thì vẫn được xét hưởng trợ cấp hưu trí xã hội khi đủ tuổi.' if low
                   else 'Như vậy, không được nhận thêm, vì đang có lương hưu cao hơn mức 500.000 đồng mỗi tháng.'))
    return None


def _pension(text: str) -> str | None:
    if _has(r'hầm lò', text) and _has('hưu', text) and _has(rf'sớm|trước|{HOW_MANY} tuổi|bao giờ|khi nào', text) and not _has(r'(?!10)\d{2} tuổi', text):
        rule = f'Theo điểm c khoản 1 Điều 64 {LAW}, người có từ đủ 15 năm khai thác than trong hầm lò được nghỉ hưu ở tuổi thấp hơn tối đa 10 tuổi. '
        worked = re.search(r'(\d{1,2}) năm', text)
        if worked and int(worked[1]) < 15:
            return f'{rule}Như vậy, chưa được, mới làm {worked[1]} năm trong hầm lò thì chưa đủ 15 năm, còn thiếu {15 - int(worked[1])} năm nữa.'
        return f'{rule}Như vậy, làm hầm lò từ đủ 15 năm thì được về hưu sớm tối đa 10 tuổi so với tuổi bình thường. Nghỉ theo diện này không bị trừ tỷ lệ lương hưu.'
    if _HARD_JOB.search(text) and _has(_EARLY, text) and not _has(r'\d{2} tuổi|sinh năm|suy giảm|\d+%|bị (?:trừ|giảm)', text):
        teacher = _has('mầm non', text)
        extra = ('Riêng giáo viên mầm non có quy định tại Luật Nhà giáo, văn bản này chưa có trong kho tài liệu của mình.' if teacher
                 else 'Muốn biết nghề của mình có trong danh mục không thì hỏi công ty hoặc cơ quan bảo hiểm xã hội.')
        return (f'Theo điểm b khoản 1 Điều 64 {LAW}, người có từ đủ 15 năm làm nghề nặng nhọc, độc hại, nguy hiểm thuộc danh mục được nghỉ hưu sớm. '
                f'Theo khoản 3 Điều 169 {LABOUR}, tuổi được thấp hơn không quá 5 tuổi. '
                f'Như vậy, làm nghề thuộc danh mục nặng nhọc, độc hại từ đủ 15 năm thì được về hưu sớm tối đa 5 tuổi, không bị trừ tỷ lệ. {extra}')
    lost = re.search(r'(?:suy giảm|giám định|mất sức)[^.?!\d]{0,30}(\d{2,3})\s*(?:%|phần trăm)|(\d{2,3})\s*(?:%|phần trăm)[^.?!]{0,20}(?:sức lao động|khả năng lao động)', text, re.I)
    if lost and _has(r'hưu', text) and not _has(r'\d{2} tuổi|sinh (?:năm|tháng)|một lần|triệu|tai nạn lao động|nặng nhọc|độc hại|sớm \d+ năm', text):
        level, paid = int(lost[1] or lost[2]), paid_months(text)
        rule = (f'Theo khoản 1 Điều 65 {LAW}, người đóng bắt buộc từ đủ 20 năm, suy giảm từ 61% đến dưới 81% được nghỉ hưu sớm tối đa 5 tuổi. Suy giảm từ 81% trở lên thì sớm tối đa 10 tuổi. '
                'Theo khoản 3 Điều 66 Luật này, mỗi năm nghỉ trước tuổi bị giảm 2%. ')
        if level < 61:
            return f'{rule}Như vậy, suy giảm {level}% thì chưa được nghỉ hưu sớm theo diện này, vì phải từ 61% trở lên.'
        if paid and paid < 240:
            return f'{rule}Như vậy, đóng {paid // 12} năm thì chưa được nghỉ hưu sớm, dù suy giảm {level}%, vì phải đóng bắt buộc từ đủ 20 năm.'
        return f'{rule}Như vậy, suy giảm {level}% và đóng từ đủ 20 năm thì được nghỉ hưu sớm tối đa {10 if level >= 81 else 5} tuổi. Mỗi năm nghỉ sớm bị giảm 2% tỷ lệ lương hưu, lẻ dưới 06 tháng thì không giảm.'
    early = re.search(r'sớm[^.?!\d]{0,12}(?:(\d{1,2}) năm )?(\d{1,2}) tháng', text, re.I)
    if early and _has('hưu', text) and _has(r'trừ|giảm|mất', text) and not _has(r'suy giảm|\d{2} tuổi|triệu|đóng', text):
        years, months = int(early[1] or 0), int(early[2])
        cut = 2 * years + (1 if months >= 6 else 0) + 2 * (months // 12)
        said = 'không bị giảm phần trăm nào, vì phần lẻ dưới 06 tháng không tính giảm' if not cut else f'bị giảm {cut}% tỷ lệ lương hưu'
        return (f'Theo khoản 3 Điều 66 {LAW}, mỗi năm nghỉ hưu trước tuổi vì suy giảm khả năng lao động bị giảm 2%. Lẻ dưới 06 tháng thì không giảm, từ đủ 06 tháng đến dưới 12 tháng thì giảm 1%. '
                f'Như vậy, nghỉ hưu sớm {f"{years} năm " if years else ""}{months} tháng thì {said}.')
    if _has(r'đủ tuổi', text) and _has(r'không (?:muốn |thích )?(?:rút|nhận|lấy)[^.?!]{0,10}(?:một|1) lần', text):
        return (f'Theo Điều 23 {LAW}, người đủ tuổi nghỉ hưu mà chưa đủ 15 năm đóng, không nhận một lần và không bảo lưu thì được hưởng trợ cấp hằng tháng từ chính khoản đã đóng. '
                'Như vậy, có, bạn được đề nghị hưởng trợ cấp hằng tháng cho đến khi đủ tuổi nhận trợ cấp hưu trí xã hội. Trong thời gian đó ngân sách đóng bảo hiểm y tế cho bạn.')
    paid = paid_months(text)
    if (_has(r'đủ tuổi (?:nghỉ |về )?(?:hưu|rồi|mà)|hết tuổi', text) and paid and paid < 180 and _has(r'rút|một lần|cách nào|trợ cấp hằng tháng|hàng tháng|hằng tháng|lựa chọn|làm (?:sao|gì)|mần răng', text)
            and not _has(r'triệu|thất nghiệp|kịp', text)):
        lack = 180 - paid
        years, months = divmod(lack, 12)
        lack_said = ' '.join(part for part in (f'{years} năm' if years else '', f'{months} tháng' if months else '') if part)
        top_up = (f'đóng tiếp tự nguyện cho đủ 15 năm, được đóng một lần cho {lack_said} còn thiếu để có lương hưu ngay' if lack <= 60
                  else f'đóng tiếp tự nguyện, khi nào chỉ còn thiếu không quá 5 năm thì được đóng một lần để có lương hưu')
        return (f'Theo điểm a khoản 1 Điều 70 {LAW}, đủ tuổi mà chưa đủ 15 năm đóng thì được hưởng một lần. Theo Điều 23 Luật này, không nhận một lần thì được chọn trợ cấp hằng tháng cho đến khi đủ 75 tuổi. '
                f'Theo khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP, còn thiếu không quá 5 năm thì được đóng tự nguyện một lần cho đủ. '
                f'Như vậy, còn thiếu {lack_said} nên có ba cách. Cách có lợi lâu dài là {top_up}. Hai cách còn lại là nhận một lần, hoặc nhận trợ cấp hằng tháng.')
    return None


_DIED = r'\bmất\b|\bchết\b|qua đời'


def _lump_sums(text: str) -> str | None:
    drawn = re.search(r'(?:hưởng|lĩnh|lãnh|nhận)[^.?!\d]{0,20}lương hưu[^.?!\d]{0,12}(?:được )?(\d{1,2}) (tháng|năm)|(?:hưởng|lĩnh|lãnh|nhận)[^.?!\d]{0,10}(\d{1,2}) (tháng|năm) lương hưu', text, re.I)
    if drawn and _has(_DIED, text) and _has(r'\btuất\b|một lần|được (?:bao nhiêu|gì|mấy)', text) and not _has(r'hằng tháng|hàng tháng|mỗi tháng', text):
        count, unit = int(drawn[1] or drawn[3]), (drawn[2] or drawn[4]).lower()
        months = count * (12 if unit == 'năm' else 1)
        lump = max(48 - 0.5 * max(months - 2, 0), 3)
        pay, said = salary_vnd(text), f'{lump:g}'.replace('.', ',')
        money = f', tổng cộng là {vnd(pay * lump)}' if pay else ''
        return (f'Theo khoản 2 Điều 89 {LAW}, mất trong 2 tháng đầu hưởng lương hưu thì tuất một lần bằng 48 tháng lương hưu. '
                'Từ tháng thứ ba, mỗi tháng đã hưởng giảm 0,5 tháng, thấp nhất còn 3 tháng. '
                f'Như vậy, đã hưởng {count} {unit} thì tuất một lần bằng {said} tháng lương hưu{money}. '
                f'Người lo mai táng còn nhận {vnd(10 * REFERENCE_LEVEL)}.')
    paid, pay = paid_months(text), salary_vnd(text)
    if paid and paid < 12 and pay and _has(r'\brút\b|một lần', text) and not _has(_DIED + r'|thất nghiệp|thai sản', text):
        amount = min(pay * 0.22 * paid, 2 * pay)
        return (f'Theo điểm c khoản 3 Điều 70 {LAW}, đóng chưa đủ một năm thì mức hưởng bằng số tiền đã đóng, nhưng không quá 02 tháng bình quân tiền lương. '
                'Theo khoản 1 Điều 32 Luật này, phần đóng vào quỹ hưu trí và tử tuất là 22% tiền lương. '
                f'Như vậy, đóng {paid} tháng với bình quân {vnd(pay)} thì tổng cộng được khoảng {vnd(amount)}. '
                'Phải nghỉ việc đủ 12 tháng và có thời gian đóng trước ngày 01/7/2025 mới được rút.')
    if 'tự nguyện' in text.lower() and _has(_DIED + r'|\btuất\b|mai táng', text) and not _has(r'bắt buộc', text):
        funeral = _has('mai táng|ma chay', text)
        if funeral and paid:
            enough = paid >= 60
            return (f'Theo khoản 1 và khoản 2 Điều 109 {LAW}, người đóng tự nguyện từ đủ 60 tháng khi chết thì người lo mai táng được 10 lần mức tham chiếu. '
                    + (f'Như vậy, đã đóng từ đủ 60 tháng nên người lo mai táng được nhận {vnd(10 * REFERENCE_LEVEL)}.' if enough
                       else f'Như vậy, đóng {paid} tháng thì chưa có tiền mai táng, vì phải đóng từ đủ 60 tháng. Thân nhân vẫn được nhận tuất một lần.'))
        if _has(r'\btuất\b|gia đình|thân nhân', text) and _has(r'hằng tháng|hàng tháng|mỗi tháng', text):
            return (f'Theo khoản 1 Điều 110 {LAW}, người đóng tự nguyện chết thì thân nhân được hưởng trợ cấp tuất một lần. '
                    'Như vậy, người chỉ đóng tự nguyện mất thì gia đình không có tuất hằng tháng, chỉ nhận tuất một lần. Đã đóng từ đủ 60 tháng thì có thêm tiền mai táng.')
    return None


# ---- Ai phải đóng, đóng ở đâu ----
_ASKS_JOIN = re.compile(r'(?:phải|bắt buộc|có|không|chưa|được|cần|nên|đúng)[^.?!]{0,30}\b(?:đóng|tham gia)\b[^.?!]{0,30}(?:bảo hiểm|bhxh)|(?:đóng|tham gia)[^.?!]{0,15}(?:bảo hiểm|bhxh)[^.?!]{0,30}(?:không|chưa|ở đâu|công ty nào|đúng)|'
                        r'(?:bảo hiểm|bhxh)[^.?!]{0,30}(?:phải|có) đóng|\bai (?:phải )?đóng', re.I)
_NO_JOIN = re.compile(r'\btiền\b|thưởng|phụ cấp|tự nguyện|bảo hiểm y tế|bhyt|thất nghiệp|tai nạn|\brút\b|thai sản|lương hưu|\bốm\b|phạt|trốn|\bnợ\b|phần trăm|%|bao nhiêu|nghỉ (?:việc|không lương)', re.I)


def _who_joins(text: str) -> str | None:
    if _has(r'quỹ ốm đau|ốm đau (?:và|,) thai sản', text) and _has(rf'{HOW_MANY} (?:phần|%)|phần trăm|ai (?:phải )?đóng|\bgóp\b|có phải đóng', text):
        return (f'Theo điểm a khoản 1 Điều 34 {LAW}, người sử dụng lao động đóng 3% tiền lương vào quỹ ốm đau và thai sản. Theo khoản 1 Điều 33 Luật này, người lao động chỉ đóng 8% vào quỹ hưu trí và tử tuất. '
                'Như vậy, công ty đóng 3% vào quỹ ốm đau và thai sản. Người lao động không phải góp vào quỹ này.')
    if _has(r'quỹ (?:bảo hiểm )?(?:tai nạn|bệnh nghề nghiệp)|(?:tiền|bảo hiểm) tai nạn lao động', text) and _has(rf'ai (?:phải )?đóng|đóng (?:bao nhiêu|mấy)|{HOW_MANY} phần|phần trăm', text) and not _has(r'triệu|tự nguyện|năm', text):
        return ('Theo khoản 2 Điều 43 Nghị định số 158/2025/NĐ-CP, người sử dụng lao động đóng vào quỹ tai nạn lao động, bệnh nghề nghiệp mức bình thường là 0,5% tiền lương làm căn cứ đóng. '
                'Như vậy, công ty đóng 0,5% tiền lương vào quỹ này, người lao động không phải đóng.')
    unpaid = re.search(r'nghỉ[^.?!\d]{0,25}(\d{1,2}) ngày(?: làm việc)?[^.?!]{0,30}không lương|nghỉ không (?:hưởng )?lương[^.?!\d]{0,12}(\d{1,2}) ngày', text, re.I)
    if unpaid and _has(r'\bđóng\b', text) and _has(r'bảo hiểm|bhxh', text):
        days = int(unpaid[1] or unpaid[2])
        rule = f'Theo khoản 5 Điều 33 {LAW}, không hưởng lương từ 14 ngày làm việc trở lên trong tháng thì không phải đóng bảo hiểm xã hội tháng đó. '
        if days < 14:
            return f'{rule}Như vậy, nghỉ không lương {days} ngày làm việc thì tháng đó vẫn phải đóng bảo hiểm xã hội, vì chưa tới 14 ngày.'
        return f'{rule}Như vậy, nghỉ không lương {days} ngày làm việc thì không phải đóng bảo hiểm xã hội tháng đó, và tháng đó không được tính vào thời gian đóng.'
    if not _ASKS_JOIN.search(text):
        return None
    if _has(r'thử việc', text) and _has(r'(?:ghi|nằm|có|để)[^.?!]{0,20}trong hợp đồng(?: lao động)?|hợp đồng lao động[^.?!]{0,30}(?:gồm|có|ghi)[^.?!]{0,20}thử việc', text):
        return (f'Theo điểm a khoản 1 Điều 2 {LAW}, người làm theo hợp đồng lao động từ đủ 01 tháng phải đóng bảo hiểm xã hội bắt buộc. '
                'Theo khoản 5 Điều 3 Nghị định số 158/2025/NĐ-CP, chỉ người làm theo hợp đồng thử việc riêng mới không phải đóng. '
                'Như vậy, thử việc ghi trong hợp đồng lao động thì tháng thử việc vẫn phải đóng bảo hiểm xã hội. Ký hợp đồng thử việc riêng thì mới không phải đóng.')
    if _has(r'giám đốc|quản lý doanh nghiệp|kiểm soát viên|hội đồng quản trị', text) and _has(r'(?:hai|2|ba|3|nhiều) (?:công ty|doanh nghiệp|nơi|chỗ)', text):
        return (f'Theo điểm c khoản 5 Điều 2 {LAW}, người quản lý làm ở nhiều doanh nghiệp thì đóng bảo hiểm xã hội bắt buộc ở doanh nghiệp đầu tiên tham gia quản lý, điều hành. '
                'Như vậy, bạn đóng bảo hiểm xã hội ở công ty đầu tiên mà bạn tham gia quản lý. Nếu còn ký hợp đồng lao động ở nơi khác thì đóng theo diện nào đến trước.')
    if _NO_JOIN.search(text):
        return None
    if _has(r'công an|bộ đội|quân nhân|sĩ quan|quân đội|nghĩa vụ quân sự', text) and not _has('xuất ngũ|phục viên', text):
        return (f'Theo điểm d khoản 1 Điều 2 {LAW}, sĩ quan, quân nhân chuyên nghiệp và sĩ quan, hạ sĩ quan công an thuộc diện đóng bắt buộc. '
                'Theo điểm đ khoản 1 Điều 2 Luật này, hạ sĩ quan, binh sĩ và chiến sĩ nghĩa vụ công an cũng thuộc diện này. Theo khoản 2 Điều 34 Luật này, đơn vị đóng 22% cho người đi nghĩa vụ. '
                + ('Như vậy, người đi nghĩa vụ không phải tự đóng, đơn vị đóng thay 22% vào quỹ hưu trí và tử tuất. Thời gian đó được tính là thời gian đóng bảo hiểm xã hội.'
                   if _has(r'nghĩa vụ|binh sĩ|\bai\b', text) else
                   'Như vậy, có, công an và bộ đội đều tham gia bảo hiểm xã hội bắt buộc. Riêng người đi nghĩa vụ không phải tự đóng, đơn vị đóng thay.'))
    if _has(r'cộng tác viên|khoán việc|hợp đồng (?:dịch vụ|khoán|hợp tác)|tên (?:gọi )?khác|không ghi là hợp đồng lao động', text) and not _has(r'dưới (?:1|01|một) tháng', text):
        return (f'Theo điểm a khoản 1 Điều 2 {LAW}, hợp đồng mang tên gọi khác vẫn thuộc diện bắt buộc nếu có trả lương và có sự quản lý, điều hành, giám sát của một bên. '
                'Như vậy, dù ghi tên gì, đi làm có trả lương, có người quản lý, chấm công và thời hạn từ đủ 01 tháng thì vẫn phải đóng bảo hiểm xã hội. '
                'Nếu tự làm, không ai quản lý và chỉ trả tiền theo sản phẩm thì không thuộc diện bắt buộc.')
    if _has(r'hợp tác xã|xã viên', text):
        return (f'Theo điểm a khoản 1 Điều 2 {LAW}, người làm việc có hợp đồng lao động từ đủ 01 tháng ở hợp tác xã thuộc diện bắt buộc. Theo khoản 3 Điều này, hợp tác xã là người sử dụng lao động phải tham gia. '
                'Như vậy, có, làm ở hợp tác xã theo hợp đồng và hưởng tiền lương thì phải đóng bảo hiểm xã hội bắt buộc như đi làm công ty.')
    if _has(r'giúp việc', text) and _has(r'gia đình|\bnhà\b', text):
        return (f'Theo điểm b khoản 7 Điều 2 {LAW}, người giúp việc gia đình không thuộc đối tượng đóng bắt buộc. Theo khoản 2 Điều 163 Bộ luật Lao động số 45/2019/QH14, chủ nhà phải trả tiền bảo hiểm cho người giúp việc tự tham gia. '
                'Như vậy, người giúp việc nhà không phải đóng bắt buộc. Chủ nhà trả thêm tiền bảo hiểm vào lương để người giúp việc tự đóng bảo hiểm xã hội tự nguyện và mua bảo hiểm y tế.')
    term = re.search(r'(?:hợp đồng|ký|làm)[^.?!\d]{0,30}?(?:dưới )?(\d{1,2}|một|hai|ba|sáu) (tháng|năm)', text, re.I)
    days = re.search(r'(?:hợp đồng|thời vụ|mùa vụ|làm)[^.?!\d]{0,30}(\d{1,2}) ngày', text, re.I)
    rule = f'Theo điểm a khoản 1 Điều 2 {LAW}, hợp đồng lao động có thời hạn từ đủ 01 tháng trở lên thì phải đóng bảo hiểm xã hội bắt buộc. '
    if days and int(days[1]) < 28 and not term:
        return f'{rule}Như vậy, chỉ làm {days[1]} ngày thì chưa đủ 01 tháng nên không phải đóng bảo hiểm xã hội bắt buộc. Làm tiếp cho đủ 01 tháng trở lên thì phải đóng.'
    if term and not _has(r'dưới (?:1|01|một) tháng|\d+ tuổi|đóng (?:được )?\d', text):
        said = f'{term[1]} {term[2]}'
        false = _has(r'dưới 0?[2-9] tháng|bảo[^.?!]{0,20}không (?:phải|cần)', text)
        return (f'{rule}Như vậy, {"không đúng, " if false else ""}hợp đồng từ đủ 01 tháng là đã phải đóng bảo hiểm xã hội, không cần đủ 3 tháng hay 1 năm. '
                f'Hợp đồng {said} thuộc diện này' + (', và gia hạn từng tháng cũng vậy.' if _has('gia hạn|từng tháng|ký lại', text) else '.'))
    return None


_RULES = (*DAILY_FIRST, *CASE_RULES, *WORK_RULES, *LIFE_RULES, *MORE_RULES, _procedure, _evasion, _sick_and_birth, _years_and_scheme, _lump_sums, _pension, _who_joins, *HEALTH_AND_JOB_RULES)


_NUMBER = re.compile(r'(?<![\d./])\d+(?:[.,]\d+)*(?![\d/])(?:\s*(?:%|đồng|ngày làm việc|ngày|tháng|năm|tuổi|triệu))?')


_YES_NO = re.compile(r'\b(?:không|ko|kg|hông|hem|chưa|hả|hở|à|đúng|sai|nhỉ|phải|hay|có)\b', re.I)


def asked_rule_fact(text: str) -> str | None:
    """Quy định đúng điều được hỏi; có thì các dữ kiện khác của cùng chủ đề không đưa kèm."""
    fact = next((fact for rule in _RULES if (fact := rule(text))), None)
    # "ai được tiền mai táng" mà đáp "có, ..." thì lạc điệu: chỉ mở đầu bằng có khi câu hỏi là câu có hay không.
    return fact if not fact or _YES_NO.search(text) else re.sub(r'(?<=Như vậy, )có, (?!nhưng)', '', fact)
