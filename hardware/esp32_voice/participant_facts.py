"""Dữ kiện nêu sẵn về đối tượng tham gia BHXH (chẩn đoán 28/11/2026, nhóm B).

Câu hỏi gọi tên nhóm người, luật gọi bằng mã điểm: đoạn đúng không vào ngữ cảnh hoặc Gemini không nối được.
"""
import re

from money import REFERENCE_LEVEL, salary_vnd, vnd
from persona import normalized
from spoken_quantities import money_mentions, normalize

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'

_COMMUNE = re.compile(r'không chuyên trách', re.I)
_RATE = re.compile(r'%|phần trăm|tỷ lệ|tỉ lệ|đóng bao nhiêu|mức đóng|đóng vào quỹ', re.I)
_HEALTH = re.compile(r'bhyt|bảo hiểm y tế|thất nghiệp|bhtn', re.I)


def commune_part_time_rate_fact(text: str) -> str | None:
    """Người hoạt động không chuyên trách cấp xã, thôn, tổ dân phố (điểm k) đóng 8% vào quỹ hưu trí, tử tuất."""
    if not (_COMMUNE.search(text) and _RATE.search(text)) or _HEALTH.search(text):
        return None
    return (f'Theo điểm a khoản 1 Điều 33 {LAW}, mức đóng hằng tháng vào quỹ hưu trí và tử tuất là 8% tiền lương làm căn cứ đóng. '
            'Mức này áp dụng cho người lao động thuộc các điểm a, b, c, d, i, k và l khoản 1 và khoản 2 Điều 2. '
            'Người hoạt động không chuyên trách ở cấp xã, ở thôn, tổ dân phố thuộc điểm k khoản 1 Điều 2. '
            'Như vậy, người hoạt động không chuyên trách ở cấp xã, thôn, tổ dân phố tự đóng 8% tiền lương làm căn cứ đóng bảo hiểm xã hội. '
            'Khoản đóng này vào quỹ hưu trí và tử tuất.')


_OWNER = re.compile(r'chủ hộ kinh doanh|chủ hộ|hộ kinh doanh', re.I)
_CONTRACT = re.compile(r'hợp đồng lao động|hđlđ|công ty|\bcty\b|đi làm công', re.I)


def business_owner_with_contract_fact(text: str) -> str | None:
    """Chủ hộ kinh doanh đồng thời làm theo hợp đồng lao động: tham gia theo thứ tự đến trước (NĐ 158 Điều 3 k3)."""
    if not (_OWNER.search(text) and _CONTRACT.search(text)):
        return None
    return ('Theo điểm a khoản 3 Điều 3 Nghị định số 158/2025/NĐ-CP, chủ hộ kinh doanh có đăng ký kinh doanh có thể đồng thời thuộc nhiều đối tượng bắt buộc. '
            'Khi đó, họ tham gia bảo hiểm xã hội bắt buộc theo đối tượng tương ứng theo thứ tự đến trước. '
            'Các đối tượng này tại các điểm b, c, d, đ, e, i, a, l, k, n, h và g khoản 1 Điều 2 Luật Bảo hiểm xã hội. '
            f'Người làm việc theo hợp đồng lao động từ đủ 01 tháng trở lên thuộc điểm a khoản 1 Điều 2 {LAW}. '
            'Như vậy, chủ hộ kinh doanh đang làm việc theo hợp đồng lao động và đã đóng ở công ty thì tham gia theo diện hợp đồng lao động. '
            'Họ không phải đóng thêm bảo hiểm xã hội bắt buộc theo diện chủ hộ kinh doanh.')


_VOLUNTARY = re.compile(r'tự nguyện', re.I)
_REGIMES = re.compile(r'(?:những|các) chế độ|chế độ (?:gì|nào)|quyền lợi gì|được hưởng (?:gì|những gì)|hưởng những gì|'
                      r'gồm những gì', re.I)


def voluntary_regimes_fact(text: str) -> str | None:
    """Các chế độ của BHXH tự nguyện (khoản 3 Điều 4), khác bắt buộc (khoản 2 Điều 4)."""
    if not (_VOLUNTARY.search(text) and _REGIMES.search(text)):
        return None
    return (f'Theo khoản 3 Điều 4 {LAW}, bảo hiểm xã hội tự nguyện có trợ cấp thai sản, hưu trí và tử tuất. '
            'Còn có bảo hiểm tai nạn lao động theo quy định của Luật An toàn, vệ sinh lao động. '
            'Theo khoản 2 Điều 4 Luật này, bảo hiểm xã hội bắt buộc có các chế độ ốm đau, thai sản, hưu trí, tử tuất. '
            'Còn có bảo hiểm tai nạn lao động, bệnh nghề nghiệp. '
            'Như vậy, bảo hiểm xã hội tự nguyện có trợ cấp thai sản, hưu trí, tử tuất và bảo hiểm tai nạn lao động. '
            'Không có chế độ ốm đau như bảo hiểm xã hội bắt buộc.')


_UNIT = re.compile(r'đơn vị|công ty|\bcty\b|doanh nghiệp', re.I)
# Thông tin của đơn vị đổi (địa bàn, địa chỉ, trụ sở, tên đơn vị); "tôi chuyển công ty", "tôi đổi tên" là chuyện người lao động.
_UNIT_CHANGE = re.compile(r'chuyển địa bàn|chuyển (?:sang|về) (?:quận|huyện|tỉnh|phường|xã)|(?:đổi|thay đổi|chuyển) '
                          r'(?:địa chỉ|trụ sở)|đổi tên (?:đơn vị|công ty|cty|doanh nghiệp)|(?:đơn vị|công ty|cty|doanh '
                          r'nghiệp)\s+\w*\s*(?:thay đổi|điều chỉnh) thông tin', re.I)


def unit_info_change_fact(text: str) -> str | None:
    """Đơn vị đổi thông tin đăng ký (địa bàn, địa chỉ, tên): Điều 29 Luật BHXH và Mẫu TK3-TS của QĐ 366."""
    if not (_UNIT.search(text) and _UNIT_CHANGE.search(text)):
        return None
    return (f'Theo khoản 1 Điều 29 {LAW}, khi thông tin đăng ký kê khai tham gia bảo hiểm xã hội thay đổi thì phải nộp tờ khai điều chỉnh. '
            'Người đăng ký kê khai gửi kèm bản sao giấy tờ liên quan cho cơ quan bảo hiểm xã hội. '
            'Theo điểm a khoản 2 Điều 4 Quyết định số 366/QĐ-BHXH, đơn vị sử dụng lao động kê khai Mẫu TK3-TS. '
            'Đó là Tờ khai đơn vị đăng ký, điều chỉnh thông tin tham gia bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp. '
            'Đơn vị lập Danh sách tham gia, điều chỉnh đóng, Mẫu D02-LT, kèm hồ sơ nếu có và nộp cho cơ quan bảo hiểm xã hội. '
            'Như vậy, đơn vị thay đổi thông tin như địa bàn, địa chỉ cần kê khai Mẫu TK3-TS kèm giấy tờ liên quan đến thay đổi. '
            'Đơn vị nộp cho cơ quan bảo hiểm xã hội. '
            'Về chuyển nơi quản lý thu, nên hỏi cơ quan bảo hiểm xã hội đang quản lý đơn vị hoặc tổng đài 1900 9068.')


_COMPULSORY_NOW = re.compile(r'đang (?:đóng|tham gia)[^,.?]{0,20}bắt buộc|đang đóng[^,.?]{0,25}(?:ở|tại) (?:công ty|cty)', re.I)
_ADD_MORE = re.compile(r'đóng thêm|cùng lúc|đồng thời|cùng thời gian|song song|vừa đóng', re.I)
_SELF_EMPLOYED = re.compile(r'làm tự do|lao động tự do|nghề tự do|buôn bán|bán hàng|bán buôn|bán lẻ|tiểu thương|làm nông|'
                            r'làm ruộng|nông dân|chạy xe ôm|xe ôm|chạy grab|nội trợ|làm thuê theo ngày', re.I)
_JOIN = re.compile(r'(?:đóng|tham gia|mua)\s+(?:được\s+)?(?:bảo hiểm xã hội|bhxh)', re.I)
# Người làm công ăn lương ("thưởng doanh số bán hàng ... lương đóng bhxh") không phải người làm tự do (GQ057).
_EMPLOYEE = re.compile(r'lương|thưởng|công ty|\bcty\b|hợp đồng|người sử dụng lao động|doanh nghiệp', re.I)
_ELIGIBILITY_RULE = (f'Theo điểm a khoản 4 Điều 2 {LAW}, công dân Việt Nam từ đủ 15 tuổi trở lên có thể tham gia bảo hiểm xã hội tự nguyện. '
                     'Điều kiện là không thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc. '
                     'Đồng thời không phải người đang hưởng lương hưu, trợ cấp bảo hiểm xã hội, trợ cấp hằng tháng.')


_APP_WORK = re.compile(r'\b(?:grab|be|gojek|shopee ?food|xanh sm|shipper|giao hàng|tài xế công nghệ|xe công nghệ|xe ôm công nghệ)\b', re.I)
_IF_COMPULSORY = re.compile(r'bắt buộc|phải (?:đóng|tham gia)', re.I)


def app_work_fact(text: str) -> str | None:
    """Chạy xe, giao hàng qua ứng dụng có phải đóng bắt buộc không (điểm a khoản 1 Điều 2, Y19 23/12: lúc trả lời, lúc từ chối)."""
    if not (_APP_WORK.search(text) and _IF_COMPULSORY.search(text)) or re.search(r'hợp đồng lao động', text, re.I):
        return None
    return (f'Theo điểm a khoản 1 Điều 2 {LAW}, người làm việc theo hợp đồng lao động từ đủ 01 tháng trở lên thuộc diện bắt buộc. Tên gọi khác mà vẫn có '
            'trả công và chịu sự quản lý, điều hành, giám sát thì cũng tính là hợp đồng lao động. Như vậy, chạy xe hoặc giao hàng qua ứng dụng mà không có '
            'hợp đồng lao động thì không thuộc diện bắt buộc. Người đó có thể tham gia bảo hiểm xã hội tự nguyện theo điểm a khoản 4 Điều 2. '
            'Nếu ký hợp đồng lao động từ đủ 01 tháng thì phải đóng bắt buộc.')


def voluntary_eligibility_fact(text: str) -> str | None:
    """Ai được đóng BHXH tự nguyện (điểm a khoản 4 Điều 2): người làm tự do được; người đang đóng bắt buộc thì không."""
    if _VOLUNTARY.search(text) and _COMPULSORY_NOW.search(text) and _ADD_MORE.search(text):
        return (f'{_ELIGIBILITY_RULE} Như vậy, người đang đóng bảo hiểm xã hội bắt buộc không thuộc đối tượng tham gia '
                'bảo hiểm xã hội tự nguyện. Vì vậy, không được đồng thời đóng thêm bảo hiểm xã hội tự nguyện trong cùng thời '
                'gian đó. Khi không còn thuộc diện bắt buộc thì có thể chuyển sang đóng tự nguyện.')
    if app := app_work_fact(text):
        return app
    if _SELF_EMPLOYED.search(text) and _JOIN.search(text) and not _EMPLOYEE.search(text) and 'hỗ trợ' not in text.lower():
        return (f'{_ELIGIBILITY_RULE} Như vậy, người làm tự do, buôn bán không thuộc diện bắt buộc thì được tham gia bảo hiểm xã hội tự nguyện. '
                'Họ phải là công dân Việt Nam từ đủ 15 tuổi trở lên và không đang hưởng lương hưu, trợ cấp bảo hiểm xã hội hằng tháng. '
                'Riêng chủ hộ kinh doanh có đăng ký kinh doanh có thể thuộc diện bắt buộc theo điểm m khoản 1 Điều 2. '
                'Có thể liên hệ cơ quan bảo hiểm xã hội nơi cư trú hoặc tổng đài 1900 9068 để được hướng dẫn đăng ký.')
    return None


# GQ026 (moi7): tìm luật ra khoản 2 Điều 32 (tự nguyện 22%) thay vì khoản 4 Điều 33.
_MANAGER = re.compile(r'giám đốc|người quản lý doanh nghiệp|kiểm soát viên|thành viên hội đồng quản trị', re.I)
_UNPAID = re.compile(r'không (?:hưởng|nhận|có|lĩnh|ăn) (?:tiền )?lương', re.I)


def unpaid_manager_rate_fact(text: str) -> str | None:
    """Người quản lý không hưởng tiền lương đóng 3% và 22% (điểm n khoản 1 Điều 2, điểm a khoản 4 Điều 33)."""
    if not (_MANAGER.search(text) and _UNPAID.search(text) and _RATE.search(text)) or _HEALTH.search(text):
        return None
    return (f'Theo điểm n khoản 1 Điều 2 {LAW}, người quản lý không hưởng tiền lương thuộc các nhóm liệt kê phải tham gia bắt buộc. '
            'Các nhóm gồm người quản lý doanh nghiệp, kiểm soát viên, người đại diện phần vốn. '
            'Còn có thành viên Hội đồng quản trị, Tổng giám đốc, Giám đốc, thành viên Ban kiểm soát của hợp tác xã, liên hiệp hợp tác xã. '
            'Theo điểm a khoản 4 Điều 33 Luật này, mức đóng vào quỹ ốm đau và thai sản là 3% tiền lương làm căn cứ đóng. '
            'Mức đóng vào quỹ hưu trí và tử tuất là 22%. '
            'Như vậy, giám đốc không hưởng lương tự đóng tổng cộng 25% tiền lương làm căn cứ đóng. '
            'Trong đó, 3% vào quỹ ốm đau và thai sản. Còn 22% vào quỹ hưu trí và tử tuất.')


# S006 (moi7): tìm luật ra mức phạt theo số người vi phạm (Nghị định 283) và Gemini coi đó là ngưỡng.
_EMPLOYER = re.compile(r'doanh nghiệp|công ty|\bcty\b|hộ kinh doanh|cơ sở|xưởng', re.I)
_HEADCOUNT = re.compile(r'(?:bao nhiêu|mấy|từ \d+|dưới \d+|ít hơn \d+|chỉ có \d+|có \d+|chỉ có (?:một|hai|ba))\s*'
                        r'(?:người|nhân viên|lao động|nhân sự|công nhân)', re.I)
_MUST_JOIN = re.compile(r'phải (?:đăng ký|tham gia|đóng)|bắt buộc (?:phải )?(?:đăng ký|tham gia|đóng)|có phải đóng', re.I)
_PENALTY = re.compile(r'phạt|nợ|chậm đóng|trốn đóng', re.I)


def employer_any_size_fact(text: str) -> str | None:
    """Mọi người sử dụng lao động theo hợp đồng lao động đều phải tham gia, không có ngưỡng số lao động (khoản 3 Điều 2)."""
    if not (_EMPLOYER.search(text) and _HEADCOUNT.search(text) and _MUST_JOIN.search(text)) or _PENALTY.search(text):
        return None
    return (f'Theo khoản 3 Điều 2 {LAW}, người sử dụng lao động theo hợp đồng lao động phải tham gia bảo hiểm xã hội bắt buộc. '
            'Đối tượng gồm doanh nghiệp, hợp tác xã, hộ kinh doanh, tổ chức khác và cá nhân có thuê mướn, sử dụng lao động theo hợp đồng. '
            'Luật không đặt ngưỡng số lao động tối thiểu. '
            'Như vậy, doanh nghiệp chỉ cần sử dụng từ 01 người lao động thuộc diện tham gia bảo hiểm xã hội bắt buộc là phải đăng ký. '
            'Doanh nghiệp phải đóng bảo hiểm xã hội bắt buộc cho người đó.')


# Hồi quy moi8 (DT057, H020): câu "công ty trừ lương mà không đóng" và "trốn đóng thì sao" phụ thuộc may rủi tìm luật.
_EVADE = re.compile(r'trốn đóng', re.I)
_DEDUCTED = re.compile(r'(?:công ty|\bcty\b|doanh nghiệp|chủ|sếp|đơn vị)\b.{0,40}\b(?:trừ|trích|thu)\b.{0,40}'
                       r'\b(?:không|chưa)\s+(?:đóng|nộp)', re.I)
# So khớp trên chữ bỏ dấu: câu gõ không dấu ("phai lam gi") không được phục hồi dấu hết.
_WHAT_TO_DO = re.compile(r'\b(?:lam gi|lam sao|phai lam|o dau|bao ai|to cao|khieu nai)\b')
_WHERE_TO_SEND = re.compile(r'(?:gửi|nộp|tố cáo|khiếu nại|báo|đơn)[^.?!]{0,40}(?:đâu|\bai\b|cơ quan nào|chỗ nào)', re.I)
_EVADE_SKIP = re.compile(r'là gì|thế nào là|hành vi nào|kiểm tra|tra cứu|thai sản|ốm đau|hưu|thất nghiệp|trợ cấp|'
                         r'\bhưởng\b|chậm đóng|chủ tịch|ủy ban|thanh tra|trách nhiệm (?:gì|của)', re.I)


def evasion_fact(text: str) -> str | None:
    """Hậu quả trốn đóng; người lao động bị trừ lương mà công ty không đóng thì chỉ thêm nơi tố cáo."""
    deducted = bool(_DEDUCTED.search(text))
    worker = deducted or bool(_EVADE.search(text) and _WHAT_TO_DO.search(normalized(text)))
    if not (worker or _EVADE.search(text)) or _EVADE_SKIP.search(text):
        return None
    consequences = ('Người trốn đóng bị buộc đóng đủ số tiền trốn đóng. '
                    'Họ phải nộp thêm 0,03% mỗi ngày, tính trên số tiền và số ngày trốn đóng. '
                    'Họ còn bị xử phạt vi phạm hành chính hoặc truy cứu trách nhiệm hình sự. ')
    if worker:
        return (f'Theo điểm đ khoản 1 Điều 39 {LAW}, người sử dụng lao động không đóng số tiền bảo hiểm xã hội đã đăng ký '
                'sau 60 ngày và đã bị đôn đốc là trốn đóng. '
                'Theo khoản 1 và khoản 2 Điều 41 Luật này, ' + consequences[0].lower() + consequences[1:] +
                'Theo khoản 2 Điều 131 Luật này, cơ quan bảo hiểm xã hội giải quyết tố cáo về vi phạm pháp luật bảo hiểm xã hội. '
                + ('Như vậy, công ty trừ tiền bảo hiểm trong lương mà không đóng thì có thể bị xử lý vì trốn đóng. ' if deducted
                   else 'Như vậy, bạn gửi đơn tố cáo đến cơ quan bảo hiểm xã hội nơi công ty đóng bảo hiểm. ' if _WHERE_TO_SEND.search(text)
                   else 'Như vậy, công ty trốn đóng phải đóng đủ, nộp thêm 0,03% mỗi ngày và có thể bị phạt hoặc xử lý hình sự. ') +
                ('Cần hướng dẫn thì gọi tổng đài 1900 9068.' if _WHERE_TO_SEND.search(text) and not deducted
                 else 'Bạn có thể tố cáo với cơ quan bảo hiểm xã hội, hoặc gọi tổng đài 1900 9068 để được hướng dẫn.'))
    return (f'Theo khoản 1, khoản 2 và khoản 3 Điều 41 {LAW}, ' + consequences[0].lower() + consequences[1:] +
            'Họ cũng không được xét tặng danh hiệu thi đua, hình thức khen thưởng. '
            'Như vậy, trốn đóng thì người sử dụng lao động phải đóng đủ và nộp thêm 0,03% mỗi ngày. '
            'Họ có thể bị xử phạt hành chính hoặc truy cứu trách nhiệm hình sự.')


_LATE = re.compile(r'chậm (?:đóng|nộp)|trốn đóng|\bnợ\b[^.?!]{0,25}(?:bảo hiểm|bhxh)', re.I)
_LATE_DAYS = re.compile(r'(?<![\d.,/])(\d{1,4})\s*ngày\b', re.I)


def late_payment_fact(text: str) -> str | None:
    """Số tiền phải nộp thêm khi chậm đóng, trốn đóng: 0,03% mỗi ngày (khoản 1 Điều 40, khoản 1 Điều 41) (y1 Y15)."""
    owed, days = {round(m.value) for m in money_mentions(normalize(text))}, set(_LATE_DAYS.findall(text))
    if not _LATE.search(text) or len(owed) != 1 or len(days) != 1 or not re.search(r'bao nhiêu|mấy|tính', text, re.I):
        return None
    amount, late = owed.pop(), int(days.pop())
    kind, article = ('trốn đóng', 41) if re.search(r'trốn đóng', text, re.I) else ('chậm đóng', 40)
    extra = round(amount * 3 * late / 10_000)
    return (f'Theo khoản 1 Điều {article} {LAW}, người sử dụng lao động phải đóng đủ số tiền {kind}. '
            f'Họ còn phải nộp thêm 0,03% mỗi ngày, tính trên số tiền và số ngày {kind}. '
            f'Như vậy, {kind} {vnd(amount)} trong {late} ngày thì phải nộp thêm {vnd(extra)}. '
            f'Cả tiền {kind} và tiền nộp thêm là {vnd(amount + extra)}.')


_TWO_JOBS = re.compile(r'(?:\blàm|\bký|hợp đồng)\b[^.?!,]{0,25}\b(?:hai|2|ba|3|nhiều)\s+(?:công ty|cty|nơi|chỗ|doanh nghiệp|hợp đồng)', re.I)
# "có việc chính đã đóng, làm thêm ở công ty khác" (TH22 23/12): cũng là hai nơi cùng lúc.
_SIDE_JOB = re.compile(r'(?:việc chính|công ty chính|chỗ chính|công ty (?:kia|này|cũ))[^.?!]*\bđóng\b[^.?!]*(?:làm thêm|bán thời gian|công ty (?:khác|thứ hai))|'
                       r'làm thêm[^.?!]*(?:công ty|chỗ|nơi) (?:khác|thứ hai|nữa)', re.I)
_ONE_AFTER_ANOTHER = re.compile(r'sáp nhập|trước đây|lần lượt|chuyển (?:sang|việc|công ty)|gộp sổ|\bsổ\b', re.I)


def two_employers_fact(text: str) -> str | None:
    """Làm nhiều công ty cùng lúc thì từng loại bảo hiểm đóng ở đâu (y1 Y10)."""
    if not ((_TWO_JOBS.search(text) or _SIDE_JOB.search(text)) and re.search(r'bảo hiểm|bhxh|bhyt', text, re.I) and re.search(r'đóng|tham gia', text, re.I)):
        return None
    if _ONE_AFTER_ANOTHER.search(text) or re.search(r'giám đốc|quản lý doanh nghiệp|thai sản|lương hưu', text, re.I):
        return None
    return (f'Theo điểm a khoản 5 Điều 2 {LAW}, người ký hợp đồng lao động với nhiều công ty thì đóng bảo hiểm xã hội bắt buộc theo hợp đồng lao động giao kết đầu tiên. '
            'Theo khoản 1 Điều 31 Luật Việc làm số 74/2025/QH15, bảo hiểm thất nghiệp đóng cùng với bảo hiểm xã hội bắt buộc. '
            'Theo điểm b khoản 5 Điều 13 Luật Bảo hiểm y tế, bảo hiểm y tế đóng theo hợp đồng làm căn cứ đóng bảo hiểm xã hội bắt buộc. '
            'Theo khoản 2 Điều 43 Luật An toàn, vệ sinh lao động số 84/2015/QH13, bảo hiểm tai nạn lao động thì từng công ty đều phải đóng. '
            'Như vậy, bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp đóng ở công ty ký hợp đồng đầu tiên. '
            'Riêng bảo hiểm tai nạn lao động đóng theo từng hợp đồng, ở cả hai nơi.')


_NOT_PAID_IN = re.compile(r'(?:công ty|\bcty\b|doanh nghiệp|chủ|sếp|đơn vị)\b[^.?!]{0,70}?(?:(?:không|chưa|chẳng)\s+(?:chịu\s+|hề\s+)?(?:đóng|nộp)|'
                          r'\bnợ\b|chậm (?:đóng|nộp)|trốn đóng)', re.I)
_RIGHTS = re.compile(r'quyền lợi|chế độ|thai sản|\bsinh\b|\bđẻ\b|\bốm\b|được hưởng|có được', re.I)
_UNPAID_MONTHS = re.compile(r'(\d{1,2})\s*tháng[^.?!,\d]{0,15}(?:không|chưa|nợ|chậm)|'
                            r'(?:\bnợ|chậm (?:đóng|nộp)|(?:không|chưa) (?:đóng|nộp))\b[^.?!,\d]{0,25}(\d{1,2})\s*tháng', re.I)


# Công ty nợ thì chốt sổ ra sao, hoặc trừ lương mà không nộp (P10, P20 23/12: một câu bị từ chối, một câu chỉ bảo xem ứng dụng).
_CLOSE_BOOK = re.compile(r'chốt[^.?!]{0,12}sổ|trả sổ|xác nhận (?:sổ|thời gian|quá trình)|tờ rời', re.I)
_OWES = re.compile(r'\bnợ\b|chậm (?:đóng|nộp)|trốn đóng|(?:không|chưa) (?:chịu )?(?:đóng|nộp)', re.I)
_TAKEN_FROM_PAY = re.compile(r'(?:bị |vẫn |có )?trừ\s+(?:tiền|lương|bảo hiểm)', re.I)
_NOT_SHOWN = re.compile(r'(?:không|chưa|chẳng)\s+(?:thấy\s+)?(?:đóng|nộp|có|hiện)', re.I)


def _debt_fact(text: str) -> str | None:
    closing = _CLOSE_BOOK.search(text) and _OWES.search(text) and re.search(r'công ty|\bcty\b|doanh nghiệp', text, re.I)
    taken = _TAKEN_FROM_PAY.search(text) and _NOT_SHOWN.search(text) and re.search(r'bảo hiểm|bhxh', text, re.I)
    if not (closing or taken) or re.search(r'thai sản|\bsinh\b|\bốm\b|bao nhiêu tiền|thử việc', text, re.I):
        return None
    rule = ('Theo khoản 3 Điều 8 Nghị định số 158/2025/NĐ-CP, công ty phải đóng đủ tiền bảo hiểm xã hội còn thiếu cho người nghỉ việc. '
            'Khi công ty chưa đóng đủ, cơ quan bảo hiểm xã hội xác nhận thời gian đến lúc đã đóng. Thu đủ tiền thì xác nhận bổ sung. ')
    right = (f'Theo điểm d và điểm g khoản 1 Điều 10 {LAW}, người lao động có quyền yêu cầu công ty đóng đủ. '
             'Người lao động cũng có quyền khiếu nại, tố cáo hoặc khởi kiện. ')
    if closing:
        return (f'{rule}{right}Như vậy, công ty còn nợ thì vẫn được cơ quan bảo hiểm xã hội xác nhận những tháng đã đóng. '
                'Những tháng còn nợ được bổ sung khi công ty đóng đủ. '
                'Người lao động nên yêu cầu công ty chốt phần đã đóng, công ty không làm thì khiếu nại hoặc báo cơ quan bảo hiểm xã hội.')
    return (f'{rule}{right}Như vậy, công ty đã trừ lương mà chưa nộp thì tháng đó chưa được tính cho đến khi công ty đóng đủ. '
            'Người lao động nên giữ bảng lương làm bằng chứng và yêu cầu công ty nộp. '
            'Công ty không nộp thì khiếu nại hoặc tố cáo với cơ quan bảo hiểm xã hội.')


def unpaid_by_employer_fact(text: str) -> str | None:
    """Công ty không nộp, nợ bảo hiểm thì người lao động có mất chế độ không (khoản 3 Điều 8 NĐ 158/2025) (y1 Y08)."""
    debt = _debt_fact(text)
    if debt:
        return debt
    if not (_NOT_PAID_IN.search(text) and _RIGHTS.search(text) and re.search(r'bảo hiểm|bhxh', text, re.I)):
        return None
    if re.search(r'thất nghiệp|tai nạn|bệnh nghề nghiệp|tự nguyện|y tế|bhyt|bị xử lý|phạt|thử việc|bao nhiêu tiền', text, re.I):
        return None
    said = ('Theo khoản 3 Điều 8 Nghị định số 158/2025/NĐ-CP, công ty phải đóng đủ tiền còn nợ để kịp giải quyết chế độ cho người lao động. '
            'Khi công ty chưa đóng đủ, chế độ được giải quyết theo thời gian đã đóng. Thu được tiền rồi thì thời gian đó được xác nhận bổ sung và tính lại mức hưởng. '
            f'Theo khoản 8 Điều 13 {LAW}, công ty không đóng mà gây thiệt hại thì phải bồi thường cho người lao động. ')
    result = 'Như vậy, quyền lợi không mất hẳn, nhưng những tháng công ty chưa nộp thì chưa được tính cho đến khi công ty đóng đủ.'
    if re.search(r'thai sản|\bsinh\b|\bđẻ\b', text, re.I):
        months = _UNPAID_MONTHS.search(text)
        unpaid = int(months[1] or months[2]) if months else None
        said += 'Theo khoản 2 Điều 50 Luật này, thai sản cần đóng đủ 06 tháng trong 12 tháng trước khi sinh. '
        if unpaid and unpaid > 6:
            left = max(12 - unpaid, 0)
            result += (f' Công ty thiếu {unpaid} tháng thì trong 12 tháng trước khi sinh chỉ còn tối đa {left} tháng đã đóng, '
                       'chưa đủ 06 tháng để hưởng thai sản ngay.')
    return (f'{said}{result} Người lao động nên yêu cầu công ty đóng đủ trước khi sinh hoặc nghỉ hưởng chế độ, '
            'và có thể tố cáo với cơ quan bảo hiểm xã hội.').replace(' trước khi sinh hoặc nghỉ hưởng chế độ', ' sớm')


_PART_TIME = re.compile(r'bán thời gian|làm thêm (?:buổi|ngoài giờ|cuối tuần|ca)|không trọn (?:thời gian|ngày)|part.?time|(?:mỗi|một|1) tuần (?:chỉ )?(?:làm )?(?:\d|một|hai|ba) (?:buổi|ngày)|nửa ngày', re.I)
_ASKS_TO_PAY = re.compile(r'đóng|tham gia|bắt buộc', re.I)
_INSURANCE_WORD = re.compile(r'bảo hiểm|bhxh|bhtn', re.I)


def part_time_fact(text: str) -> str | None:
    """Làm không trọn thời gian: đóng khi lương tháng từ mức thấp nhất, bằng mức tham chiếu (S14 23/12)."""
    if not (_PART_TIME.search(text) and _ASKS_TO_PAY.search(text) and _INSURANCE_WORD.search(text)) or _VOLUNTARY.search(text):
        return None
    if _SIDE_JOB.search(text) or re.search(r'không chuyên trách|thất nghiệp|y tế|lương hưu', text, re.I):
        return None
    # "mỗi tháng lĩnh 2 triệu" không có chữ lương; câu chỉ có một số tiền thì đó là tiền lương.
    amounts = {round(amount.value) for amount in money_mentions(normalize(text))}
    pay = salary_vnd(text) or (amounts.pop() if len(amounts) == 1 else None)
    rule = (f'Theo điểm l khoản 1 Điều 2 {LAW}, người làm không trọn thời gian phải đóng bảo hiểm xã hội bắt buộc khi lương tháng từ mức đóng thấp nhất trở lên. '
            f'Theo điểm đ khoản 1 Điều 31 Luật này, mức thấp nhất bằng mức tham chiếu, hiện là {vnd(REFERENCE_LEVEL)}. ')
    if pay is None:
        return (f'{rule}Như vậy, làm bán thời gian mà lương tháng từ {vnd(REFERENCE_LEVEL)} trở lên thì phải đóng bảo hiểm xã hội bắt buộc. Dưới mức này thì không bắt buộc.')
    if pay >= REFERENCE_LEVEL:
        return (f'{rule}Như vậy, làm bán thời gian lương {vnd(pay)} một tháng thì phải đóng bảo hiểm xã hội bắt buộc, vì đã từ mức {vnd(REFERENCE_LEVEL)} trở lên. '
                'Điều kiện là có hợp đồng lao động từ đủ 01 tháng.')
    return f'{rule}Như vậy, làm bán thời gian lương {vnd(pay)} một tháng thì không phải đóng bảo hiểm xã hội bắt buộc, vì thấp hơn mức {vnd(REFERENCE_LEVEL)}.'


_SHORT_CONTRACT = re.compile(r'hợp đồng(?: lao động| thời vụ| ngắn hạn)*\s+(?:chỉ\s+|có\s+|trong\s+)?(\d{1,2})\s*(ngày|tuần)\b|hợp đồng[^.?!,]{0,20}dưới (?:1|01|một) tháng', re.I)


def short_contract_fact(text: str) -> str | None:
    """Hợp đồng dưới 01 tháng không thuộc diện bắt buộc; công ty trả thêm vào lương (S15 23/12)."""
    found = _SHORT_CONTRACT.search(text)
    if not (found and _ASKS_TO_PAY.search(text) and _INSURANCE_WORD.search(text)):
        return None
    days = int(found[1]) * (7 if found[2].lower() == 'tuần' else 1) if found[1] else 0
    if days >= 28:
        return None
    term = f'{found[1]} {found[2].lower()}' if found[1] else 'dưới 01 tháng'
    return (f'Theo điểm a khoản 1 Điều 2 {LAW}, hợp đồng lao động xác định thời hạn từ đủ 01 tháng trở lên mới thuộc diện bắt buộc. '
            'Theo điểm a khoản 1 Điều 31 Luật Việc làm số 74/2025/QH15, bảo hiểm thất nghiệp cũng tính từ đủ 01 tháng. '
            'Theo khoản 3 Điều 168 Bộ luật Lao động số 45/2019/QH14, công ty phải trả thêm cùng kỳ lương một khoản tương đương mức công ty đóng bảo hiểm. '
            f'Như vậy, hợp đồng {term} thì không phải đóng bảo hiểm xã hội bắt buộc và bảo hiểm thất nghiệp. '
            'Công ty trả thêm vào lương khoản tiền tương đương mức công ty đáng lẽ phải đóng.')


_LOWER_PAY = re.compile(r'(?:đóng|khai|đăng ký)[^.?!]{0,50}(?:theo|trên|mức|có|lương)[^.?!]{0,40}(?:lương thật|thực (?:lãnh|nhận|lĩnh|tế)|lương thực|thấp hơn)|'
                        r'(?:lương thật|thực (?:lãnh|nhận|lĩnh)|lương thực)[^.?!]{0,60}(?:đóng|khai)[^.?!]{0,40}(?:theo|trên|mức|có|thấp)', re.I)


def low_declared_pay_fact(text: str) -> str | None:
    """Công ty đóng theo mức thấp hơn lương thật: sai ở đâu, thiệt gì, làm gì (S16 23/12: máy từ chối)."""
    if not (_LOWER_PAY.search(text) and re.search(r'công ty|cty|doanh nghiệp|chủ|sếp|\bhọ\b', text, re.I) and _INSURANCE_WORD.search(text)):
        return None
    amounts = sorted({round(m.value) for m in money_mentions(normalize(text))})
    base = f'{vnd(amounts[0])}, không phải {vnd(amounts[-1])}' if len(amounts) == 2 else 'mức công ty đã khai, không phải lương thật'
    return (f'Theo điểm c khoản 1 Điều 39 {LAW}, đăng ký tiền lương đóng bảo hiểm thấp hơn quy định là trốn đóng. '
            'Theo điểm b khoản 1 Điều 31 Luật này, lương đóng gồm mức lương, phụ cấp và khoản bổ sung trả thường xuyên, ổn định. '
            'Theo khoản 8 Điều 13 Luật này, công ty đóng không đủ mà gây thiệt hại thì phải bồi thường cho người lao động. '
            'Theo khoản 2 Điều 131 Luật này, cơ quan bảo hiểm xã hội giải quyết tố cáo. '
            f'Như vậy, công ty đóng thấp hơn lương thật là làm sai. Bạn bị thiệt vì tiền ốm đau, thai sản, thất nghiệp và lương hưu đều tính theo {base}. '
            'Bạn nên yêu cầu công ty khai lại và đóng bù, nếu không được thì tố cáo với cơ quan bảo hiểm xã hội.')


_OLD_YEARS = re.compile(r'(?:số năm|thời gian|năm đóng|quá trình|đóng)[^.?!]{0,30}(?:cũ|trước|tự nguyện)?[^.?!]{0,20}(?:\bmất\b|cộng|tính (?:vào|chung|tiếp|gộp)|bảo lưu|bỏ)', re.I)


def both_schemes_fact(text: str) -> str | None:
    """Đang đóng tự nguyện chuyển sang bắt buộc (hoặc ngược lại): thời gian được cộng (S18 23/12: máy từ chối)."""
    if not (_VOLUNTARY.search(text) and re.search(r'công ty|bắt buộc|đi làm|hợp đồng', text, re.I) and _OLD_YEARS.search(text)):
        return None
    if re.search(r'thai sản|\bsinh\b|thất nghiệp|một lần', text, re.I):
        return None
    return (f'Theo khoản 3 Điều 5 {LAW}, người có cả thời gian đóng bắt buộc và tự nguyện được hưởng hưu trí, tử tuất trên cơ sở cả hai thời gian đó. '
            'Như vậy, số năm đóng tự nguyện không mất mà được cộng với số năm đóng bắt buộc. '
            'Khi đi làm công ty có hợp đồng lao động từ đủ 01 tháng thì chuyển sang đóng bắt buộc, không đóng tự nguyện nữa.')
