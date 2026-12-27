"""Quy định bảo hiểm y tế, thất nghiệp, tai nạn lao động trả lời đúng điều được hỏi (vòng 1 hỏi rộng 384 câu, 23/12)."""
import re

from money import REFERENCE_LEVEL, money_mentions, normalize, vnd

HEALTH_LAW = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
JOBS = 'Luật Việc làm số 74/2025/QH15'
SAFETY = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'


def _has(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.I))


_COVERED = re.compile(r'(?:bảo hiểm|bhyt|\bthẻ\b)[^?]{0,40}(?:trả|chi trả|thanh toán|chịu|lo|hỗ trợ|hưởng)|(?:trả|chi trả|thanh toán|được)[^?]{0,30}(?:bảo hiểm|bhyt|\bthẻ\b)', re.I)
# (mẫu nhận việc, khoản của Điều 23, tên việc, phần thêm)
_EXCLUDED = (
    (r'\bivf\b|\biui\b|ống nghiệm|hỗ trợ sinh sản|thụ tinh|hiếm muộn|vô sinh', 5, 'kỹ thuật hỗ trợ sinh sản như thụ tinh ống nghiệm', ''),
    (r'(?:phá|bỏ|nạo|hút|đình chỉ) thai', 5, 'nạo hút thai, phá thai theo yêu cầu', ' Chỉ được trả khi phải đình chỉ thai nghén do bệnh lý của thai hoặc của người mẹ.'),
    (r'triệt sản|thắt ống dẫn|đặt vòng|que cấy|kế hoạch hóa', 5, 'dịch vụ kế hoạch hóa gia đình', ' Nếu đang đóng bảo hiểm xã hội bắt buộc thì đặt vòng, triệt sản vẫn được nghỉ hưởng thai sản.'),
    (r'thẩm mỹ|nâng (?:mũi|ngực)|cắt mí|hút mỡ|căng da|xăm|trị nám', 6, 'dịch vụ thẩm mỹ', ''),
    (r'răng giả|trồng răng|răng sứ|implant|chân giả|tay giả|mắt giả|kính (?:cận|mắt|viễn|thuốc)|máy trợ thính|xe lăn|\bnạng\b', 8, 'thiết bị thay thế như răng giả, chân tay giả, kính mắt, máy trợ thính', ' Tiền khám và điều trị bệnh thì vẫn được trả theo mức hưởng của thẻ.'),
    (r'mổ (?:cận|mắt cận)|\blasik\b|(?:cận|viễn|loạn) thị[^.?!]{0,20}(?:mổ|phẫu thuật|laser|bắn)|(?:mổ|phẫu thuật|bắn)[^.?!]{0,15}(?:(?:cận|viễn|loạn) thị|laser)|tật khúc xạ|mắt lác|\blác\b', 7, 'điều trị lác và tật khúc xạ của mắt đối với người từ đủ 18 tuổi', ' Người dưới 18 tuổi thì được trả.'),
    (r'cai (?:nghiện|rượu)|nghiện (?:rượu|ma túy)', 11, 'khám, chữa nghiện ma túy, nghiện rượu', ''),
    (r'an dưỡng|điều dưỡng', 2, 'điều dưỡng, an dưỡng tại cơ sở điều dưỡng, an dưỡng', ''),
    (r'giám định (?:y khoa|pháp y|tâm thần|thương tật)', 13, 'giám định y khoa, giám định pháp y', ''),
    (r'khám sức khỏe (?:xin việc|đi làm|lái xe|kết hôn|du học|để)|giấy khám sức khỏe', 3, 'khám sức khỏe để xin việc, thi bằng lái', ' Khám sức khỏe định kỳ và khám sàng lọc theo quy định thì được trả.'),
)


def _excluded(text: str) -> str | None:
    if not _COVERED.search(text) or _has(r'tai nạn lao động|bảo hiểm xã hội|bhxh|nghỉ (?:mấy|bao nhiêu)|thai sản', text):
        return None
    aged = re.search(r'(\d{1,2}) tuổi', text)
    for pattern, clause, name, more in _EXCLUDED:
        if _has(pattern, text):
            if clause == 7 and aged and int(aged[1]) < 18:
                return (f'Theo khoản 7 Điều 23 {HEALTH_LAW}, bảo hiểm y tế chỉ không trả điều trị lác và tật khúc xạ của mắt cho người từ đủ 18 tuổi. '
                        f'Như vậy, có, người {aged[1]} tuổi chưa đủ 18 tuổi nên điều trị lác, tật khúc xạ được bảo hiểm y tế trả theo mức hưởng của thẻ.')
            if name.startswith('nạo hút thai') and _has(r'dị tật|dị dạng|bệnh lý|thai lưu|chết lưu|nguy hiểm|bác sĩ chỉ định', text):
                return (f'Theo khoản 5 Điều 23 {HEALTH_LAW}, nạo hút thai không được trả, trừ trường hợp phải đình chỉ thai nghén do nguyên nhân bệnh lý của thai nhi hoặc của sản phụ. '
                        'Như vậy, có, phải đình chỉ thai nghén vì bệnh lý của thai hoặc của người mẹ thì bảo hiểm y tế trả theo mức hưởng của thẻ. Cần có chỉ định của bác sĩ.')
            return (f'Theo khoản {clause} Điều 23 {HEALTH_LAW}, {name} không thuộc phạm vi được hưởng. '
                    f'Như vậy, không, bảo hiểm y tế không trả cho {name}.{more}')
    return None


# Khoản 1 Điều 22: nhóm nào được mấy phần trăm. Không có nhóm ở đây thì để phần tìm luật lo.
_GROUPS = (
    (r'(?:hộ )?cận nghèo', 95, 'người thuộc hộ cận nghèo', 'điểm đ khoản 1'),
    (r'hộ nghèo|(?:gia đình|diện) nghèo', 100, 'người thuộc hộ nghèo', 'điểm a khoản 1'),
    (r'(?:hưởng|lĩnh|lãnh|có|nhận) lương hưu|người (?:về|nghỉ) hưu|hưu trí', 95, 'người đang hưởng lương hưu', 'điểm đ khoản 1'),
    (r'(?:trẻ|cháu|\bcon\b|\bbé\b)[^.?!]{0,20}(?:dưới 6 tuổi|(?<!\d)[1-5] tuổi)', 100, 'trẻ em dưới 6 tuổi', 'điểm a khoản 1'),
    (r'công nhân|người lao động|nhân viên|đi làm công ty|sinh viên|học sinh|hộ gia đình|thất nghiệp', 80, 'người lao động, học sinh hoặc người mua theo hộ gia đình', 'điểm e khoản 1'),
)
_OWN_WAY = re.compile(r'\btự (?:ý )?(?:đi|lên|đến|ra|vào|xin|chuyển)|trái tuyến|không (?:có )?giấy (?:chuyển|giới thiệu)|vượt tuyến|(?:80|95|100) ?(?:%|phần trăm)|5 năm liên tục|dịch vụ|theo yêu cầu|trung ương|không đúng (?:tuyến|nơi)', re.I)


def _card_group(text: str) -> str | None:
    """Nhóm thẻ nào quỹ trả mấy phần trăm; biết tiền viện thì nhân sẵn phần tự trả."""
    if _OWN_WAY.search(text) or _has(r'lương hưu (?:bao nhiêu|mấy)|\bđóng\b|\bmua\b|(?:nhà nước|ngân sách)[^.?!]{0,10}hỗ trợ|bảo hiểm xã hội|bhxh|tai nạn lao động|mai táng', text):
        return None
    share = _has(r'(?:mấy|bao nhiêu) (?:phần trăm|%)|mức hưởng', text) and _has(r'bảo hiểm y tế|bhyt|\bthẻ\b|viện|khám', text)
    amounts = {round(m.value) for m in money_mentions(normalize(text))}
    bill = amounts.pop() if len(amounts) == 1 and _has(r'viện|khám|chữa|\bmổ\b|điều trị|thuốc', text) and _has(r'phải trả|tự trả|trả bao nhiêu|mất bao nhiêu|được trả', text) else None
    if not (share or bill):
        return None
    group = next(((rate, name, point) for pattern, rate, name, point in _GROUPS if _has(pattern, text)), None)
    if not group:
        return None
    rate, name, point = group
    rule = f'Theo {point} Điều 22 {HEALTH_LAW}, {name} được quỹ trả {rate}% chi phí khi khám đúng quy định. '
    if not bill:
        return f'{rule}Như vậy, {name} được bảo hiểm y tế trả {rate}% chi phí khi khám đúng quy định' + ('.' if rate == 100 else f', phần còn lại {100 - rate}% tự trả.')
    own = f'{bill * (100 - rate) // 100:,}'.replace(',', '.') + ' đồng'
    return (f'{rule}Như vậy, viện phí {vnd(bill)} thì người bệnh tự trả {own}, quỹ trả {rate}% là {vnd(bill * rate // 100)}. '
            'Cách tính này áp dụng khi khám đúng quy định và cho chi phí trong phạm vi bảo hiểm.')


_JOBLESS_LIMIT = r'đủ điều kiện|có được (?:hưởng|nhận|trợ cấp|lãnh)|được (?:hưởng |nhận |lãnh )?(?:trợ cấp )?(?:thất nghiệp )?không'


def _jobless(text: str) -> str | None:
    if not _has('thất nghiệp|bhtn', text):
        return None
    if _has(r'(?:đủ tuổi|đủ điều kiện|đến tuổi|hết tuổi)[^.?!]{0,20}(?:nghỉ hưu|về hưu|hưu|lương hưu)', text) and _has(r'thất nghiệp', text) and not _has(r'\d+ năm', text):
        return (f'Theo điểm a khoản 1 Điều 38 {JOBS}, người nghỉ việc khi đã đủ điều kiện hưởng lương hưu thì không được hưởng trợ cấp thất nghiệp. '
                'Như vậy, đủ tuổi và đã đóng từ đủ 15 năm thì không được trợ cấp thất nghiệp mà làm hồ sơ hưởng lương hưu. '
                'Đủ tuổi nhưng chưa đủ năm đóng để có lương hưu thì vẫn được xét trợ cấp thất nghiệp.')
    window = re.search(r'đóng[^.?!]{0,30}?(\d{1,2}) tháng[^.?!]{0,15}trong[^.?!\d]{0,12}(\d{1,2}|hai|ba) (năm|tháng)', text, re.I)
    if window and _has(_JOBLESS_LIMIT, text):
        paid = int(window[1])
        span = {'hai': 2, 'ba': 3}.get(window[2].lower()) or int(window[2])
        span *= 12 if window[3].lower() == 'năm' else 1
        short = _has(r'mùa vụ|thời vụ|(?:hợp đồng|ký)[^.?!\d]{0,20}(?:dưới 12|[1-9]|1[01]) tháng|dưới (?:một|1) năm', text)
        limit = 36 if short else 24
        rule = (f'Theo điểm b khoản 1 Điều 38 {JOBS}, phải đóng bảo hiểm thất nghiệp từ đủ 12 tháng trong 24 tháng trước khi nghỉ việc. '
                'Hợp đồng từ đủ 01 tháng đến dưới 12 tháng thì tính trong 36 tháng. ')
        if paid >= 12 and span <= 24:
            return (f'{rule}Như vậy, đóng {paid} tháng trong {span} tháng là đủ điều kiện về thời gian đóng, vì luật cần từ đủ 12 tháng. '
                    'Còn phải nộp hồ sơ trong 3 tháng kể từ ngày nghỉ việc và chưa có việc làm mới.')
        if paid >= 12 and span <= limit:
            return (f'{rule}Như vậy, đóng {paid} tháng rải trong {span} tháng vẫn nằm trong {limit} tháng nên đủ điều kiện về thời gian đóng. '
                    'Còn phải nộp hồ sơ trong 3 tháng kể từ ngày nghỉ việc và chưa có việc làm mới.')
        if paid < 12:
            return f'{rule}Như vậy, mới đóng {paid} tháng thì chưa đủ điều kiện, còn thiếu {12 - paid} tháng mới đủ 12 tháng. Thời gian đã đóng được cộng vào lần sau.'
        if paid == 12:
            return f'{rule}Như vậy, đóng 12 tháng rải trong {span} tháng thì vượt quá {limit} tháng nên chưa đủ điều kiện. Thời gian đã đóng được cộng vào lần sau.'
        return f'{rule}Như vậy, đóng {paid} tháng trong {span} tháng thì chưa chắc đủ, vì chỉ tính những tháng đóng trong {limit} tháng trước khi nghỉ.'
    again = re.search(r'(?:đã|từng|lần trước)[^.?!]{0,30}(?:hưởng|nhận|lãnh|lĩnh)[^.?!]*?(?:làm|đóng)(?: lại| tiếp| thêm)?[^.?!\d]{0,20}(\d{1,3}) (tháng|năm)', text, re.I)
    if again and _has(r'(?:mấy|bao nhiêu) tháng|có được|được (?:hưởng|nhận|không)', text) and not _has(r'bảo lưu|còn dư|chưa hưởng hết', text):
        paid = int(again[1]) * (12 if again[2].lower() == 'năm' else 1)
        rule = (f'Theo khoản 2 Điều 35 {JOBS}, hưởng xong thì thời gian đóng tiếp theo được tính lại từ đầu. '
                'Theo khoản 2 Điều 39 Luật này, đóng đủ 12 đến 36 tháng được 03 tháng trợ cấp, cứ thêm đủ 12 tháng được thêm 01 tháng. ')
        if paid < 12:
            return f'{rule}Như vậy, làm lại mới đóng {paid} tháng thì chưa đủ 12 tháng nên chưa được hưởng lần này. Số tháng đó được cộng vào lần sau.'
        months = min(3 + max(paid - 36, 0) // 12, 12)
        return f'{rule}Như vậy, làm lại và đóng {paid} tháng thì lần này được hưởng {months} tháng trợ cấp thất nghiệp. Những tháng đã hưởng lần trước không tính lại.'
    return None


def _accident(text: str) -> str | None:
    if not _has(r'tai nạn lao động|bệnh nghề nghiệp|tnlđ', text):
        return None
    if _has(r'giám định', text) and _has(r'\bai\b[^.?!]{0,20}(?:trả|chịu|chi)|(?:trả|chịu|mất) (?:tiền|phí)|phí', text):
        return (f'Theo khoản 1 Điều 42 {SAFETY}, quỹ bảo hiểm tai nạn lao động trả phí giám định khi kết quả đủ điều kiện hưởng trợ cấp. '
                'Theo điểm b khoản 2 Điều 38 Luật này, công ty giới thiệu đi giám định mà kết luận dưới 5% thì công ty trả. '
                'Như vậy, kết luận suy giảm từ 5% trở lên thì quỹ bảo hiểm trả phí giám định. Kết luận dưới 5% thì người sử dụng lao động trả.')
    if _has(r'(?:do |lỗi |vì )[^.?!]{0,25}(?:lỗi|bất cẩn|sơ ý|chủ quan)[^.?!]{0,25}(?:tôi|mình|họ|người lao động|chính|nhân viên|công nhân)|lỗi hoàn toàn|hoàn toàn do lỗi|(?:tôi|mình) (?:bất cẩn|sơ ý|có lỗi)', text) and _has(r'công ty|chủ|sếp|người sử dụng|trợ cấp|bồi thường', text) and not _has(r'\d+ ?(?:%|phần trăm)|triệu', text):
        return (f'Theo khoản 5 Điều 38 {SAFETY}, tai nạn lao động do lỗi của chính người lao động thì công ty trợ cấp ít nhất bằng 40% mức bồi thường ở khoản 4. '
                'Theo khoản 2 và khoản 3 Điều này, công ty còn trả viện phí ngoài bảo hiểm y tế và đủ tiền lương trong thời gian điều trị. '
                'Như vậy, công ty vẫn phải trả trợ cấp, ít nhất bằng 40% mức bồi thường. Cố ý tự gây thương tích hoặc dùng ma túy thì không được hưởng.')
    times = _has(r'(?:mấy|bao nhiêu) (?:lần|tháng)[^.?!]{0,20}(?:lương|mức)', text)
    if times and _has(r'\bchết\b|\bmất\b|tử vong|qua đời', text):
        return (f'Theo Điều 53 {SAFETY}, thân nhân được trợ cấp một lần bằng 36 lần mức lương cơ sở và được hưởng chế độ tử tuất. '
                f'Như vậy, gia đình được 36 lần mức lương cơ sở, là {vnd(36 * REFERENCE_LEVEL)}. Ngoài ra còn tiền mai táng và trợ cấp tuất.')
    lost = re.search(r'(\d{1,2}(?:,\d)?)\s*(?:%|phần trăm)', text)
    if times and lost and 5 <= int(float(lost[1].replace(',', '.'))) <= 30 and not _has(r'triệu|đóng', text):
        level = int(float(lost[1].replace(',', '.')))
        count = 5 + (level - 5) * 0.5
        return (f'Theo khoản 2 Điều 48 {SAFETY}, suy giảm 5% được 5 lần mức lương cơ sở, cứ thêm 1% được thêm 0,5 lần. '
                f'Như vậy, suy giảm {level}% thì được {f"{count:g}".replace(".", ",")} lần mức lương cơ sở, là {vnd(count * REFERENCE_LEVEL)}. '
                'Ngoài ra còn được thêm một khoản tính theo số năm đóng vào quỹ tai nạn lao động.')
    return None


HEALTH_AND_JOB_RULES = (_excluded, _card_group, _jobless, _accident)
