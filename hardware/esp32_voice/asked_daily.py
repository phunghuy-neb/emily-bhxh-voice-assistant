"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 6 của đợt hỏi rộng (23/12): chuyện thường ngày về thẻ bảo hiểm y tế, viện phí,
thất nghiệp, đóng tự nguyện, thôi việc. Dạng hàng của _SAID giống asked_life: mẫu phải có, mẫu không được có, câu dữ kiện."""
import re
from datetime import date

from asked_labour import LABOUR_FIRST, LABOUR_RULES
from asked_life import _DEAD, _JOBLESS, _ONCE, DECREE, HEALTH, HOW_MANY, JOBS, LAW, SAFETY, _has, _said
from asked_exact import EXACT_FIRST, EXACT_RULES
from asked_people import PEOPLE_FIRST, PEOPLE_RULES
from money import REFERENCE_LEVEL, vnd
from retirement_age import retire_year, retirement_age

LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
HEALTH_DECREE = 'Nghị định số 188/2025/NĐ-CP'
SOCIAL = 'Nghị định số 176/2025/NĐ-CP'
JOB_DECREE = 'Nghị định số 374/2025/NĐ-CP'
CARE = 'Thông tư số 01/2025/TT-BYT'
_CARD = r'bảo hiểm y tế|\bbhyt\b|\bthẻ\b'
_PAID = r'(?:có|được)[^.?!]{0,35}(?:trả|chi|thanh toán|hưởng|tính)|có (?:được )?(?:dùng|bảo hiểm)|được không'
_SOCIAL_PENSION = r'hưu trí xã hội|trợ cấp (?:người (?:già|cao tuổi)|tuổi già)'
_OFF = r'triệu|\d+ (?:nghìn|đồng)'

# Hỏi đúng hay sai một lời đồn: phải nói không trước, dữ kiện chung chỉ kể mức nên đứng sau.
_BELIEFS = (
    ((r'15 năm', r'75 ?(?:%|phần trăm)', r'lương|hưu', r'phải không|đúng không|có đúng|nghe nói|có được'), _OFF,
     f'Theo khoản 1 Điều 66 {LAW}, đóng 15 năm thì tỷ lệ lương hưu của nữ là 45%, của nam là 40%. Mức tối đa 75% cần nữ đóng đủ 30 năm, nam đóng đủ 35 năm. '
     'Như vậy, không, đóng 15 năm chỉ được 40% với nam và 45% với nữ. Muốn đạt 75% thì nam phải đóng đủ 35 năm, nữ phải đóng đủ 30 năm.'),
    ((r'\bmổ\b|sinh mổ', r'(?:7|bảy) tháng', r'phải không|đúng không|có đúng|nghe nói|có được'), _OFF + r'|thai (?:7|bảy) tháng|con thứ|đóng|(?:7|bảy) tháng tuổi',
     f'Theo khoản 1 Điều 139 {LABOUR}, sinh con được nghỉ thai sản 6 tháng, không phân biệt sinh thường hay sinh mổ. Sinh con thứ hai được nghỉ 7 tháng, sinh đôi trở lên thì mỗi con thêm 1 tháng. '
     'Như vậy, không, sinh mổ cũng được nghỉ 6 tháng như sinh thường. Mức 7 tháng dành cho người sinh con thứ hai từ ngày 01/7/2026, hoặc người sinh đôi. Sinh mổ thì được thêm ngày dưỡng sức nếu còn yếu.'),
    ((r'con thứ (?:ba|tư|năm|3|4|5)|(?:đứa|bé) thứ (?:ba|tư|3|4)|(?:3|4|ba|bốn) con', r'thai sản|\bsinh\b|\bđẻ\b', r'có (?:được|bị)|được không|hưởng'), _OFF + rf'|sinh ba|{HOW_MANY}|tuất|\bốm\b|đóng \d',
     f'Theo Điều 50 {LAW}, điều kiện hưởng thai sản là đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh, luật không giới hạn số con. '
     'Như vậy, vẫn được hưởng thai sản, vì luật không giới hạn số con, sinh con thứ mấy cũng như nhau. Bạn cần đã đóng từ đủ 6 tháng trong 12 tháng trước khi sinh.'),
    ((r'100 ?(?:%|phần trăm)', _CARD + r'|đúng tuyến|viện phí', r'phải không|đúng không|có đúng|nghe nói|nghe bảo|có phải'), _OFF + r'|nghèo|cựu chiến binh|có công|trẻ|dưới 6|\d tuổi|5 năm|thương binh|hưu|cấp cứu|trạm y tế|dân tộc|75|ung thư|quân|công an|xã|hộ gia đình',
     f'Theo khoản 1 Điều 22 {HEALTH}, đa số người tham gia được trả 80% khi khám đúng quy định. Mức 100% dành cho một số nhóm như hộ nghèo, người có công, trẻ dưới 6 tuổi, hoặc khám ở trạm y tế. '
     'Như vậy, không phải ai cũng được trả 100%, đa số người có thẻ chỉ được trả 80% và tự trả 20%. Người hưởng lương hưu, người thuộc hộ cận nghèo được trả 95%.'),
    ((r'\bsổ\b', r'(?:không|chưa|giữ|giam|chây ì)[^.?!]{0,15}(?:trả|sổ|đưa)', r'công ty|chủ|sếp|doanh nghiệp', r'\bphạt\b'), _OFF,
     'Theo khoản 3 Điều 48 Nghị định số 283/2026/NĐ-CP, người lao động yêu cầu mà không trả sổ bảo hiểm xã hội bản giấy thì công ty bị phạt với mỗi người lao động, tối đa 75.000.000 đồng. '
     'Như vậy, công ty bị phạt từ 2.000.000 đồng đến 4.000.000 đồng với mỗi người lao động không được trả sổ. Bạn gửi yêu cầu trả sổ bằng văn bản, công ty vẫn giữ thì khiếu nại đến cơ quan bảo hiểm xã hội.'),
)

_SAID = (
    # ---- Rút một lần ----
    ((_ONCE + r'|\brút\b[^.?!]{0,20}bảo hiểm', r'lao phổi|bệnh lao\b', r'được không|có được|\bngay\b|\bluôn\b|chờ'), _OFF + r'|\bmất\b|chết|người nhà|\b(?:vợ|chồng|con|bố|mẹ)\b',
     f'Theo điểm c khoản 1 Điều 70 {LAW}, người đang mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS đã dừng đóng thì được hưởng một lần. '
     'Như vậy, có, bệnh lao mà bệnh viện xác nhận là lao nặng thì được rút ngay sau khi dừng đóng, không phải chờ đủ 12 tháng. Bạn nộp kèm giấy tờ của bệnh viện chứng minh bệnh.'),
    ((r'\brút\b|một lần|1 lần', r'bảo hiểm|bhxh', r'(?:sang|qua|đi) (?:nhật|hàn|đài loan|đức|úc|singapore|malaysia|nga|nước ngoài)[^.?!]{0,25}(?:\blàm\b|hợp đồng|lao động|học)', r'được không|có (?:được )?rút|được rút'), _OFF + r'|định cư|ở luôn|về nước',
     f'Theo điểm b khoản 1 Điều 70 {LAW}, chỉ người ra nước ngoài để định cư mới được rút một lần theo diện này. '
     'Như vậy, không, đi làm hoặc đi học có thời hạn không phải là định cư nên không được rút ngay. Thời gian đã đóng được bảo lưu, về nước đóng tiếp thì cộng dồn.'),
    ((r'bảo hiểm|bhxh', r'(?:sang|qua|đi)[^.?!]{0,20}(?:mỹ|úc|canada|nhật|hàn|đức|pháp|anh|nước ngoài)', r'ở (?:luôn|hẳn)|sống (?:luôn|hẳn)|không về nữa'), _OFF + r'|lương hưu|y tế|bhyt|thất nghiệp|định cư',
     f'Theo điểm b khoản 1 Điều 70 {LAW}, người ra nước ngoài để định cư được hưởng bảo hiểm xã hội một lần. '
     'Như vậy, bạn được rút bảo hiểm xã hội một lần ngay khi ra nước ngoài định cư. Hồ sơ cần thêm giấy tờ chứng minh việc định cư. Không rút thì số năm đã đóng vẫn được giữ nguyên.'),
    # ---- Tử tuất ----
    ((r'\btuất\b', r'(?:5|6|7|8|năm|sáu|bảy|tám) (?:người|đứa|con|thân nhân)', rf'{HOW_MANY}|\bhết\b|tất cả|cả (?:nhà|năm|sáu)|được không'), _OFF + r'|tự nguyện|một lần|đóng',
     f'Theo khoản 2 Điều 87 {LAW}, một người mất thì tối đa 04 thân nhân được hưởng trợ cấp tuất hằng tháng. Theo khoản 1 Điều này, mỗi người được 50% mức tham chiếu. '
     f'Như vậy, tối đa 4 người được hưởng tuất hằng tháng, mỗi người {vnd(0.5 * REFERENCE_LEVEL)} một tháng. Con được hưởng đến khi đủ 18 tuổi, vợ chồng và cha mẹ phải đủ tuổi nghỉ hưu.'),
    # ---- Lương hưu ----
    ((r'lương hưu', r'(?:chuyển|đổi|dời|dọn|vào|ra)[^.?!]{0,35}(?:ở với|sống|sinh sống|ở (?:luôn|hẳn))'), _OFF + r'|nước ngoài|(?:sang|qua) (?:mỹ|úc|nhật|hàn|đức|pháp|canada|anh)|công ty|\bchết\b|\bđóng\b',
     f'Theo Điều 82 {LAW}, người hưởng lương hưu đổi nơi nhận do chuyển nơi cư trú thì gửi văn bản cho cơ quan bảo hiểm xã hội đang chi trả. Trong 5 ngày làm việc được giải quyết. '
     'Như vậy, bạn không phải làm lại hồ sơ hưu, chỉ gửi văn bản đề nghị đổi nơi nhận cho cơ quan bảo hiểm xã hội đang trả lương hưu. Đang nhận qua tài khoản ngân hàng thì vẫn nhận bình thường.'),
    ((r'lương hưu|tiền hưu', r'nước ngoài|(?:sang|qua) (?:mỹ|úc|nhật|hàn|đức|pháp|canada|anh)', r'\bcắt\b|\bdừng\b|\bmất\b'), _OFF + r'|định cư|làm việc|lao động|trốn|trái phép|không (?:khai )?báo',
     f'Theo khoản 1 Điều 75 {LAW}, lương hưu chỉ bị tạm dừng khi xuất cảnh trái phép, bị Tòa án tuyên bố mất tích hoặc không xác minh được thông tin người hưởng. '
     'Như vậy, không bị cắt, ra nước ngoài hợp pháp thì vẫn được nhận lương hưu. Bạn nhận qua tài khoản ngân hàng, hoặc ủy quyền có chứng thực cho người nhà nhận thay, mỗi văn bản dùng tối đa 12 tháng.'),
    ((r'bộ đội|nghĩa vụ quân sự|đi lính|công an nghĩa vụ', r'\bsổ\b|vssid', r'không (?:thấy|có|ghi|hiện)|chưa (?:thấy|có|ghi)|thiếu|\bsót\b'), _OFF,
     f'Theo điểm đ khoản 1 Điều 2 {LAW}, hạ sĩ quan, binh sĩ phục vụ có thời hạn thuộc diện đóng bảo hiểm xã hội bắt buộc, đơn vị quân đội đóng. '
     'Như vậy, thời gian đi nghĩa vụ phải được ghi vào sổ và cộng với thời gian đi làm. Bạn mang quyết định xuất ngũ đến cơ quan bảo hiểm xã hội đề nghị bổ sung, thiếu giấy tờ thì liên hệ đơn vị cũ.'),
    # ---- Tai nạn lao động ----
    ((r'ngã|té|tai nạn|đụng xe|va quẹt', r'ăn (?:trưa|cơm|sáng|tối)|uống (?:nước|cà phê)', r'ngoài (?:quán|tiệm|công ty)|ra quán|quán ăn|tiệm ăn', r'tai nạn lao động'), _OFF,
     f'Theo khoản 1 Điều 45 {SAFETY}, tai nạn lúc ăn giữa ca tại nơi làm việc, trong giờ làm việc, hoặc trên đường đi làm và về nhà là tai nạn lao động. '
     'Như vậy, chưa chắc được tính, vì đi ăn ở quán ngoài công ty không phải là nơi làm việc, cũng không phải đường về nhà. Bạn báo ngay cho công ty để lập biên bản, đoàn điều tra tai nạn sẽ kết luận.'),
    ((r'\bchết\b|tử vong|thiệt mạng|\bmất\b(?! (?:sức|khả năng|\d))', r'sập|điện giật|giàn giáo|công trường|tai nạn lao động', r'chủ thầu|nhà thầu|công ty|\bchủ\b', rf'{HOW_MANY}|ít nhất|bồi thường'), _OFF + r'|(?:không|chưa|trốn) đóng|lỗi',
     f'Theo khoản 4 Điều 38 {SAFETY}, tai nạn lao động chết người mà không do lỗi hoàn toàn của người đó thì công ty bồi thường ít nhất 30 tháng tiền lương. '
     f'Như vậy, chủ thầu phải bồi thường cho gia đình ít nhất 30 tháng tiền lương. Người mất có bảo hiểm tai nạn lao động thì quỹ bảo hiểm trả thêm {vnd(36 * REFERENCE_LEVEL)}, cùng tiền mai táng và tiền tuất.'),
    # ---- Thai sản, ốm đau ----
    ((r'thai sản|tiền (?:sinh|đẻ)', r'(?:chưa|không) (?:thấy |có |được |nhận )+(?:\w+ )?(?:tiền|thai sản|trả)|chưa trả', r'nộp|công ty|hỏi ai|làm sao'), _OFF + r'|tự nguyện|\bnợ\b|phá sản|giải thể',
     f'Theo Điều 62 {LAW}, công ty phải nộp hồ sơ thai sản trong 7 ngày làm việc, rồi cơ quan bảo hiểm xã hội giải quyết trong 7 ngày làm việc. '
     'Như vậy, đúng ra khoảng 14 ngày làm việc là có tiền, nên bạn hỏi công ty đã nộp hồ sơ chưa. Công ty nộp rồi thì hỏi cơ quan bảo hiểm xã hội, công ty chưa nộp thì bạn có quyền khiếu nại.'),
    ((r'thai sản|nghỉ (?:sinh|đẻ)', r'(?:quay lại|đi làm lại|trở lại|hết (?:thời gian )?nghỉ|xong)', r'(?:hết|không còn) (?:việc|chỗ|vị trí)|cho nghỉ|có người (?:khác )?thay|chuyển (?:việc|bộ phận)|giảm lương|hạ lương'), _OFF + r'|thất nghiệp|trước khi hết',
     f'Theo Điều 140 {LABOUR}, hết thời gian nghỉ thai sản thì người lao động được bảo đảm việc làm cũ, không bị cắt giảm lương và quyền lợi. Việc cũ không còn thì công ty phải bố trí việc khác với lương không thấp hơn. '
     'Như vậy, không, công ty không được cho nghỉ vì hết việc cũ mà phải bố trí việc khác với lương không thấp hơn trước. Bạn yêu cầu bằng văn bản, công ty không làm thì nhờ công đoàn hoặc khởi kiện ra Tòa án.'),
    ((r'(?:kết hôn|cưới|lấy chồng|lấy vợ)', r'(?:cho |bị )[^.?!]{0,12}(?:nghỉ việc|thôi việc|đuổi)|sa thải|chấm dứt hợp đồng|đuổi việc'), _OFF + r'|thất nghiệp',
     f'Theo khoản 3 Điều 137 {LABOUR}, công ty không được sa thải hoặc chấm dứt hợp đồng vì lý do kết hôn, mang thai, nghỉ thai sản, nuôi con dưới 12 tháng tuổi. '
     'Như vậy, không, công ty không được cho bạn nghỉ việc vì lý do kết hôn. Bạn báo công đoàn hoặc khởi kiện ra Tòa án để được nhận lại làm việc.'),
    ((r'con (?:nhỏ )?(?:dưới|chưa đủ|chưa được) (?:12|mười hai) tháng|nuôi con (?:nhỏ|\d{1,2} tháng)|cho con bú|con (?:mới |được )?\d{1,2} tháng tuổi', r'phút|về sớm|mỗi ngày|đi muộn|một tiếng|1 tiếng|nghỉ giữa (?:giờ|ca)'), _OFF + r'|\bốm\b|bệnh|con nuôi|bao nhiêu tiền',
     f'Theo khoản 4 Điều 137 {LABOUR}, lao động nữ nuôi con dưới 12 tháng tuổi được nghỉ mỗi ngày 60 phút trong giờ làm việc và vẫn hưởng đủ lương. '
     'Như vậy, mỗi ngày người mẹ được nghỉ 60 phút mà vẫn đủ lương, đến khi con đủ 12 tháng tuổi. Muốn dồn vào đi muộn hoặc về sớm thì thỏa thuận với công ty.'),
    ((r'\bsay\b|nhậu|rượu|\bbia\b', r'\bngã\b|\bté\b|\bốm\b|nằm viện|tai nạn|nhập viện', r'ốm đau|nghỉ ốm|tiền ốm|bảo hiểm xã hội'), _OFF + r'|bảo hiểm y tế|bhyt|tai nạn lao động',
     f'Theo khoản 2 Điều 42 {LAW}, không được hưởng ốm đau khi tự gây thương tích, dùng ma túy, hoặc ốm đúng lúc đang nghỉ phép, nghỉ thai sản. Luật hiện hành không còn nêu trường hợp say rượu. '
     'Như vậy, say rượu không nằm trong các trường hợp bị loại, nên vẫn được xét hưởng ốm đau nếu không phải tự gây thương tích. Bạn cần giấy ra viện hoặc giấy nghỉ việc hưởng bảo hiểm xã hội.'),
    ((r'14 ngày', r'\bốm\b|nghỉ', r'đóng', r'có (?:phải|cần)|phải đóng|không phải'), _OFF + r'|thai sản|thất nghiệp|bảo hiểm y tế|bhyt',
     f'Theo khoản 5 Điều 33 {LAW}, tháng nào không hưởng lương từ 14 ngày làm việc trở lên thì không phải đóng bảo hiểm xã hội tháng đó, trừ khi hai bên thỏa thuận đóng. '
     'Như vậy, không, nghỉ không hưởng lương từ 14 ngày làm việc trở lên thì tháng đó không phải đóng. Riêng tháng đầu mới đi làm mà nghỉ ốm từ 14 ngày thì vẫn phải đóng.'),
    # ---- Ai phải đóng ----
    ((r'\bchủ\b', r'\bquán\b|\btiệm\b|cửa hàng|nhà hàng|hộ kinh doanh|đăng ký kinh doanh', r'kê khai', r'đóng|tham gia'), _OFF + r'|bảo hiểm y tế|bhyt|tự nguyện|(?:không|chưa)[^.?!]{0,10}kê khai|khoán|lương hưu|\d\d tuổi',
     f'Theo khoản 2 Điều 3 {DECREE}, chủ hộ có đăng ký kinh doanh nộp thuế theo phương pháp kê khai thì đóng bắt buộc từ ngày 01/7/2025. '
     'Như vậy, có, chủ hộ đăng ký kinh doanh nộp thuế kê khai phải đóng bảo hiểm xã hội bắt buộc từ ngày 01/7/2025. Đang hưởng lương hưu hoặc đã đủ tuổi nghỉ hưu thì không phải đóng.'),
    ((r'\b(?:6[2-9]|7\d) tuổi', r'chưa có lương hưu|không có lương hưu|chưa (?:được )?(?:hưởng|nhận|lãnh) lương hưu', r'hợp đồng|công ty|đi làm', r'đóng'), _OFF + r'|y tế|bhyt|tự nguyện|nước ngoài|giám đốc|chủ hộ|hưu trí xã hội',
     f'Theo khoản 1 và khoản 7 Điều 2 {LAW}, người có hợp đồng lao động từ đủ 01 tháng thì phải đóng bắt buộc, trừ người đang hưởng lương hưu, trợ cấp hằng tháng. '
     'Như vậy, có, chưa có lương hưu mà ký hợp đồng lao động từ đủ 1 tháng thì công ty vẫn phải đóng, dù đã quá tuổi nghỉ hưu. Đóng đủ 15 năm thì được làm hồ sơ hưởng lương hưu.'),
    # ---- Thất nghiệp ----
    ((_JOBLESS, r'công chức|cán bộ (?:xã|phường|nhà nước|công chức)', r'nghỉ|đóng|hưởng|được'), _OFF + r'|viên chức|đang (?:hưởng|nhận)',
     f'Theo khoản 1 Điều 31 {JOBS}, bảo hiểm thất nghiệp dành cho người làm theo hợp đồng lao động, hợp đồng làm việc và người quản lý doanh nghiệp, không có cán bộ, công chức. '
     'Như vậy, không, cán bộ, công chức không đóng bảo hiểm thất nghiệp nên nghỉ việc không có trợ cấp thất nghiệp. Thời gian đóng bảo hiểm xã hội vẫn được giữ nguyên, bạn hỏi cơ quan về chế độ thôi việc.'),
    ((_JOBLESS, r'viên chức|(?:trường|bệnh viện) công', r'nghỉ|đóng|hưởng|được'), _OFF + r'|công chức|đang (?:hưởng|nhận)|\d+ (?:năm|tháng)',
     f'Theo khoản 1 Điều 31 {JOBS}, người làm việc theo hợp đồng làm việc thuộc diện đóng bảo hiểm thất nghiệp. '
     'Như vậy, có, viên chức ký hợp đồng làm việc nên nghỉ đúng quy định là được trợ cấp thất nghiệp. Bạn cần đã đóng từ đủ 12 tháng trong 24 tháng trước khi nghỉ, và nộp hồ sơ trong 3 tháng.'),
    ((_JOBLESS, r'khuyết tật|tàn tật', r'mất việc|nghỉ việc|thôi việc|hưởng'), _OFF + r'|đang (?:hưởng|nhận)|\d+ (?:năm|tháng)|giảm',
     f'Theo Điều 38 {JOBS}, điều kiện hưởng trợ cấp thất nghiệp áp dụng chung, không phân biệt người khuyết tật. '
     'Như vậy, có, người khuyết tật mất việc được hưởng trợ cấp thất nghiệp như người khác. Bạn cần đã đóng từ đủ 12 tháng trong 24 tháng trước khi nghỉ, và nộp hồ sơ trong 3 tháng.'),
    ((_JOBLESS, r'cháy|hỏa hoạn|bão|lũ|lụt|thiên tai|dịch bệnh|động đất', r'mất việc|nghỉ|đóng cửa|cho thôi'), _OFF + r'|đang (?:hưởng|nhận)|\d+ (?:năm|tháng)',
     f'Theo Điều 38 {JOBS}, chấm dứt hợp đồng đúng luật và đã đóng thất nghiệp từ đủ 12 tháng thì được trợ cấp. Theo điểm c khoản 1 Điều 36 {LABOUR}, công ty được chấm dứt hợp đồng vì hỏa hoạn, thiên tai, dịch bệnh. '
     'Như vậy, có, mất việc vì lý do này vẫn được trợ cấp thất nghiệp nếu bạn đã đóng từ đủ 12 tháng. Bạn nộp hồ sơ trong 3 tháng kể từ ngày nghỉ.'),
    ((r'từ chối|không nhận|không chịu', r'giới thiệu', r'thất nghiệp|trợ cấp|trung tâm', r'\bcắt\b|chấm dứt|\bmất\b|bị (?:gì|sao)|có sao|\bdừng\b'), _OFF,
     f'Theo điểm d khoản 4 Điều 41 {JOBS}, sau 02 lần từ chối việc làm do trung tâm dịch vụ việc làm giới thiệu mà không có lý do chính đáng thì bị chấm dứt hưởng trợ cấp thất nghiệp. '
     'Như vậy, có, từ chối 2 lần mà không có lý do chính đáng thì bị cắt trợ cấp thất nghiệp, số tháng còn lại không được bảo lưu. Có lý do chính đáng thì bạn báo rõ với trung tâm.'),
    ((_JOBLESS, r'chạy (?:xe|grab)|xe ôm|\bgrab\b|shipper|giao hàng|làm (?:thời vụ|tự do|thêm|lặt vặt)|bán hàng (?:online|qua mạng)|việc vặt', r'\bcắt\b|thu hồi|chấm dứt|được không|bị (?:gì|sao|phạt)|có sao|có được|\bdừng\b'), _OFF + r'|có phải đóng|phải đóng|tham gia',
     f'Theo điểm a khoản 4 Điều 41 {JOBS}, đang hưởng trợ cấp thất nghiệp mà có việc làm thuộc diện đóng bảo hiểm xã hội bắt buộc thì bị chấm dứt hưởng. '
     f'Theo khoản 2 Điều 19 {JOB_DECREE}, người lao động phải báo trong 03 ngày làm việc. '
     'Như vậy, làm tự do không ký hợp đồng lao động thì không bị cắt trợ cấp. Còn ký hợp đồng lao động từ đủ 1 tháng thì phải báo trung tâm trong 3 ngày làm việc, giấu đi thì bị thu hồi tiền.'),
    ((_JOBLESS, r'(?:hết|mất) (?:quyền|hạn)|không (?:đến |đi )?(?:lấy|nhận|lãnh)|quá hạn', r'\btiền\b', r'bao lâu|khi nào|mấy tháng|có mất|thì sao'), _OFF + r'|nghỉ việc|nộp hồ sơ',
     f'Theo khoản 4 Điều 8 {JOB_DECREE}, quá 03 tháng kể từ ngày hết thời hạn hưởng ghi trong quyết định mà không đến nhận tiền và không báo thì số tháng chưa nhận được bảo lưu. '
     'Như vậy, bạn có 3 tháng kể từ ngày hết thời hạn hưởng trợ cấp để đến nhận tiền. Quá hạn thì không nhận được tiền đợt này, nhưng số tháng đó được cộng vào lần hưởng sau.'),
    # ---- Thẻ bảo hiểm y tế ----
    ((_CARD, r'(?:đang |đã )có thẻ|công ty (?:đóng|mua)|đóng (?:ở|qua) công ty|thẻ[^.?!]{0,15}công ty', r'hộ gia đình', r'\bnữa\b|có (?:phải|cần)|phải mua|thêm'), _OFF + r'|nghỉ việc|\bcon\b|\bvợ\b|\bchồng\b|bố|mẹ',
     f'Theo khoản 5 Điều 13 {HEALTH}, người thuộc nhiều đối tượng thì đóng bảo hiểm y tế theo đối tượng đầu tiên, người đi làm công ty là nhóm đứng đầu. '
     'Như vậy, không, bạn đã đóng qua công ty thì không phải mua thêm theo hộ gia đình, mỗi người chỉ có một mã số thẻ. Người khác trong nhà chưa có thẻ thì mới mua theo hộ gia đình.'),
    ((r'\bở trọ\b|\btrọ\b|tạm trú|thuê nhà|nhà thuê', _CARD, r'\bmua\b|đóng|tham gia'), _OFF + rf'|{HOW_MANY}|khám|công ty (?:có|đóng)',
     f'Theo khoản 7 Điều 2 {HEALTH}, hộ gia đình tham gia bảo hiểm y tế là những người cùng đăng ký thường trú hoặc cùng đăng ký tạm trú tại một chỗ ở hợp pháp. '
     'Như vậy, có, đã đăng ký tạm trú ở chỗ trọ thì bạn được mua bảo hiểm y tế hộ gia đình tại đó. Chưa đăng ký tạm trú thì làm thủ tục này trước.'),
    ((r'đóng (?:bảo hiểm xã hội|bhxh)', r'bảo hiểm y tế|bhyt', r'khỏi|không cần|có cần|khỏi phải|không phải mua|có phải mua'), _OFF + r'|\bnợ\b|nghỉ việc|\bcon\b|\bvợ\b|\bchồng\b',
     f'Theo Điều 12 {HEALTH}, người đi làm có hợp đồng thì công ty và người lao động cùng đóng bảo hiểm y tế, người còn lại đóng theo hộ gia đình. '
     'Như vậy, đi làm công ty thì đã có luôn thẻ bảo hiểm y tế, không phải mua riêng. Còn đóng bảo hiểm xã hội tự nguyện thì chưa có thẻ, bạn phải mua thêm bảo hiểm y tế theo hộ gia đình.'),
    ((_CARD, r'(?:dùng|xài|sử dụng|đi)[^.?!]{0,12}(?:chung|nhờ|ké)|(?:dùng|xài|lấy) thẻ[^.?!]{0,20}của (?:chồng|vợ|con|bố|mẹ|chị|anh|em|bạn)'), _OFF + r'|bị (?:gì|phạt|sao)|mượn',
     f'Theo Điều 16 {HEALTH}, thẻ bảo hiểm y tế cấp cho từng người, mỗi người chỉ có một mã số. '
     'Như vậy, không, thẻ của ai người đó dùng, vợ chồng cũng không dùng chung được. Người không đi làm thì mua bảo hiểm y tế theo hộ gia đình, người thứ hai trong hộ chỉ đóng bằng 70% người thứ nhất.'),
    ((_CARD, r'\bmượn\b|dùng thẻ (?:của )?người khác|đưa thẻ cho', r'bị|phạt|được không|có sao|sao'), _OFF + r'|tiền phạt|phạt (?:bao nhiêu|mấy)',
     f'Theo khoản 2 Điều 20 {HEALTH}, thẻ bị tạm giữ khi người đi khám dùng thẻ của người khác, người có thẻ phải đến nhận lại và nộp phạt. Theo khoản 2 Điều 37 Luật này, không được cho người khác mượn thẻ. '
     'Như vậy, không được cho mượn, thẻ sẽ bị tạm giữ và người cho mượn phải nộp phạt mới được nhận lại. Người nhà chưa có thẻ thì mua theo hộ gia đình, đừng dùng nhờ thẻ của nhau.'),
    ((_CARD, r'(?:\bsai\b|nhầm|lệch|không khớp|không đúng)[^.?!]{0,30}(?:năm sinh|ngày sinh|tên|giới tính|căn cước|thông tin)|(?:năm sinh|ngày sinh|tên|thông tin)[^.?!]{0,12}(?:\bsai\b|nhầm|không khớp)', r'thẻ'), _OFF + r'|sổ bảo hiểm xã hội',
     f'Theo Điều 19 {HEALTH}, thẻ ghi thông tin không đúng thì được đổi trong 7 ngày làm việc. Trong thời gian chờ đổi, người có thẻ vẫn được hưởng quyền lợi. '
     'Như vậy, bạn nộp đơn đề nghị đổi thẻ cho cơ quan bảo hiểm xã hội, 7 ngày làm việc là có thẻ mới, trong lúc chờ vẫn được hưởng bảo hiểm y tế. Lần khám đã tự trả tiền thì giữ hóa đơn, giấy ra viện để đề nghị thanh toán lại.'),
    ((r'(?:đang |còn )?(?:nằm viện|điều trị|chữa bệnh|nằm)', r'thẻ[^.?!]{0,20}hết (?:hạn|giá trị|hiệu lực)|hết hạn[^.?!]{0,10}thẻ'), _OFF + r'|5 năm|nghỉ việc',
     f'Theo khoản 4 Điều 50 {HEALTH_DECREE}, thẻ hết hạn khi đang điều trị thì quỹ vẫn thanh toán cho đến khi ra viện, tối đa 15 ngày kể từ ngày thẻ hết hạn. '
     'Như vậy, có, bảo hiểm y tế vẫn trả tiếp đến khi ra viện, nhưng tối đa 15 ngày kể từ ngày thẻ hết hạn. Bạn đóng nối tiếp ngay để không bị gián đoạn.'),
    ((r'hiến (?:thận|gan|tạng|mô|giác mạc|bộ phận)', _CARD, r'có được|được (?:cấp|hưởng)|phần trăm|%|miễn phí'), _OFF,
     f'Theo điểm m khoản 3 Điều 12 {HEALTH}, người đã hiến bộ phận cơ thể được ngân sách nhà nước đóng bảo hiểm y tế. Nhóm này không nằm trong diện 100% hay 95% tại khoản 1 Điều 22 Luật này. '
     'Như vậy, có, người đã hiến thận, hiến gan được cấp thẻ bảo hiểm y tế miễn phí, mức hưởng là 80% khi khám đúng quy định. Bạn nộp giấy ra viện có ghi việc hiến để được cấp thẻ.'),
    ((r'cận nghèo', _CARD, r'hỗ trợ|được giảm|\bmua\b|đóng'), _OFF + r'|viện phí|khám|nằm viện|tự nguyện|hưu trí|học sinh|sinh viên|bảo hiểm xã hội',
     f'Theo khoản 6 Điều 6 {HEALTH_DECREE}, người thuộc hộ cận nghèo được Nhà nước hỗ trợ tối thiểu 70% mức đóng bảo hiểm y tế, ở các xã nghèo thì 100%. '
     'Như vậy, hộ cận nghèo được Nhà nước hỗ trợ ít nhất 70% tiền đóng bảo hiểm y tế, sống ở xã nghèo thì được hỗ trợ toàn bộ. Địa phương có thể hỗ trợ thêm, bạn hỏi Ủy ban nhân dân cấp xã.'),
    ((r'học sinh|sinh viên', _CARD, r'(?:nhà nước|ngân sách)[^.?!]{0,12}(?:hỗ trợ|giảm|cho)|được hỗ trợ|hỗ trợ (?:bao nhiêu|mấy|phần)'), _OFF + r'|viện phí|khám|nằm viện|nghèo|tháng|năm cuối',
     f'Theo khoản 6 Điều 6 {HEALTH_DECREE}, học sinh, sinh viên được Nhà nước hỗ trợ tối thiểu 50% mức đóng bảo hiểm y tế. '
     'Như vậy, học sinh, sinh viên được Nhà nước hỗ trợ ít nhất 50% tiền đóng bảo hiểm y tế, gia đình chỉ đóng phần còn lại. Hộ nghèo, cận nghèo thì hưởng theo mức hỗ trợ cao hơn.'),
    # ---- Khám chữa bệnh ----
    ((r'du lịch|đi chơi|về quê chơi|nghỉ mát', r'\bốm\b|bệnh|khám|nằm viện|đau', _CARD), _OFF + r'|nước ngoài|công tác',
     f'Theo khoản 4 Điều 22 {HEALTH}, khám khác nơi đăng ký vẫn được 100% mức hưởng ở cơ sở cấp ban đầu, hoặc khi nằm nội trú ở cơ sở cấp cơ bản. Theo khoản 5 Điều này, cấp cứu thì ở đâu cũng được hưởng đủ. '
     f'Như vậy, có, thẻ dùng được trên cả nước. Cấp cứu, khám trạm y tế hoặc nằm nội trú ở bệnh viện cấp cơ bản thì được trả đủ mức hưởng, còn khám ngoại trú ở bệnh viện lớn thì trả ít hơn hoặc không trả.'),
    ((r'cấp cứu', r'\btư\b|tư nhân|không (?:ký|có)[^.?!]{0,10}hợp đồng|quốc tế', r'đòi|lấy lại|hoàn|thanh toán|được (?:trả|hưởng)|có được|bảo hiểm (?:y tế )?(?:có )?trả'), _OFF + r'|nước ngoài',
     f'Theo điểm a khoản 2 Điều 31 {HEALTH}, khám chữa bệnh ở nơi không có hợp đồng bảo hiểm y tế thì cơ quan bảo hiểm xã hội thanh toán trực tiếp cho người bệnh. '
     'Như vậy, có, bạn trả tiền trước rồi nộp hồ sơ cho cơ quan bảo hiểm xã hội để được thanh toán lại theo mức hưởng của thẻ. Bạn giữ giấy ra viện, đơn thuốc và hóa đơn.'),
    ((r'đòi lại|thanh toán (?:lại|trực tiếp)|hoàn (?:lại|trả)|lấy lại', r'viện phí|tiền (?:khám|viện|thuốc)|bảo hiểm y tế|bhyt', rf'bao lâu|{HOW_MANY} ngày|khi nào'), _OFF + r'|đóng thừa',
     f'Theo khoản 3 Điều 56 {HEALTH_DECREE}, hồ sơ thanh toán trực tiếp hợp lệ thì cơ quan bảo hiểm xã hội giám định và trả tiền trong 25 ngày kể từ ngày nhận đủ hồ sơ. '
     'Như vậy, 25 ngày kể từ ngày nộp đủ hồ sơ hợp lệ là có tiền. Hồ sơ thiếu thì trong 5 ngày làm việc bạn sẽ được báo bằng văn bản để bổ sung.'),
    ((r'(?:tự |lên |vào |ra )[^.?!]{0,15}(?:chợ rẫy|bạch mai|việt đức|trung ương|tuyến trên|tuyến cuối|bệnh viện k)', r'nằm viện|nội trú|nhập viện|\bmổ\b|điều trị', r'(?:không|chưa)[^.?!]{0,10}(?:giấy|chuyển)|tự (?:lên|đi|vào|ra)|trái tuyến|vượt tuyến', rf'{HOW_MANY}|phần trăm|%|được trả|có được'), _OFF + r'|cấp cứu|ung thư|hiểm nghèo|nghèo|đột quỵ|chạy thận',
     f'Theo điểm g khoản 4 Điều 22 {HEALTH}, tự vào nằm nội trú ở bệnh viện cấp chuyên sâu thì được trả 40% mức hưởng của thẻ. '
     'Như vậy, bạn được trả 40% mức hưởng khi nằm nội trú, thẻ 80% thì thực nhận 32% chi phí. Khám ngoại trú ở đó thì phải tự trả. Cấp cứu, hoặc mắc bệnh hiểm nghèo trong danh mục của Bộ Y tế, thì được hưởng đủ.'),
    ((r'ung thư|u ác|chạy thận|bệnh hiếm|hiểm nghèo|suy thận|lọc máu', r'(?:lên )?thẳng|vượt tuyến|tuyến trên|tuyến trung ương|bệnh viện (?:k|lớn)', r'(?:không|khỏi|có) (?:cần|phải)|không có giấy|giấy chuyển'), _OFF,
     f'Theo điểm a khoản 4 Điều 22 {HEALTH}, một số bệnh hiểm nghèo do Bộ Y tế quy định được hưởng 100% mức hưởng tại cơ sở cấp chuyên sâu dù không có giấy chuyển. Danh mục kèm {CARE} có ung thư và lọc máu. '
     'Như vậy, không cần giấy chuyển, đã được chẩn đoán xác định mắc bệnh trong danh mục thì lên thẳng bệnh viện chuyên sâu vẫn hưởng đủ mức của thẻ. Bạn mang theo giấy tờ có kết quả chẩn đoán.'),
    ((r'giấy (?:chuyển (?:viện|tuyến|bệnh viện)|chuyển)|phiếu chuyển', rf'{HOW_MANY} (?:ngày|lâu|tháng)|bao lâu|hiệu lực|giá trị|hết hạn'), _OFF + r'|cấp cứu|sinh hoạt|bệnh (?:mạn|mãn)|cả năm|1 năm|một năm',
     f'Theo khoản 1 Điều 12 {CARE}, phiếu chuyển cơ sở khám chữa bệnh có giá trị sử dụng trong 10 ngày làm việc kể từ ngày ký. '
     'Như vậy, giấy chuyển viện dùng được trong 10 ngày làm việc kể từ ngày ký. Để quá hạn thì bạn phải xin lại giấy mới. Bệnh thuộc Phụ lục III của Thông tư này thì giấy dùng được 1 năm.'),
    ((r'chủ nhật|thứ bảy|cuối tuần|ngày (?:nghỉ|lễ)|ngoài giờ|buổi tối|\btết\b', r'\bkhám\b|chữa bệnh|đi viện', _CARD), _OFF + r'|\blương\b|chênh lệch',
     f'Theo Điều 46 {HEALTH_DECREE}, khám ngoài giờ, ngày nghỉ, ngày lễ ở nơi có tổ chức khám bảo hiểm y tế thì vẫn được quỹ thanh toán trong phạm vi và mức hưởng. '
     'Như vậy, có, khám ngày nghỉ vẫn được hưởng bảo hiểm y tế nếu bệnh viện có tổ chức khám bảo hiểm hôm đó. Bạn hỏi trước, vì có nơi thu thêm phần ngoài phạm vi bảo hiểm và phải báo trước cho bạn.'),
    ((r'(?:giường|phòng|khám|dịch vụ)[^.?!]{0,10}(?:dịch vụ|theo yêu cầu|tự chọn|vip)', _CARD, _PAID), _OFF + r'|dịch vụ công',
     f'Theo khoản 1 Điều 20 {HEALTH_DECREE}, khám theo yêu cầu thì quỹ bảo hiểm y tế vẫn trả phần thuộc phạm vi và mức hưởng của thẻ, người bệnh tự trả phần chênh lệch. '
     'Như vậy, bảo hiểm y tế chỉ trả phần theo giá bảo hiểm và mức hưởng của thẻ, phần chênh lệch của giường dịch vụ thì bạn tự trả. Bạn hỏi bệnh viện mức chênh trước khi đăng ký.'),
    ((r'chạy thận|lọc máu|đục (?:thủy|thuỷ) tinh thể|cườm|ruột thừa|sỏi (?:thận|mật)|thoát vị|tim mạch|đặt stent|gãy (?:tay|chân|xương)|bó bột|truyền máu|tiểu đường|huyết áp', _CARD, _PAID), _OFF + rf'|{HOW_MANY}|phần trăm|%|giấy chuyển|thẳng|nước ngoài|thẩm mỹ|một lần|tư nhân|bệnh viện tư',
     f'Theo điểm a khoản 1 Điều 21 {HEALTH}, quỹ bảo hiểm y tế trả chi phí khám bệnh, chữa bệnh. Các trường hợp không được hưởng nêu tại Điều 23 Luật này, không có trường hợp này. '
     'Như vậy, có, bảo hiểm y tế trả theo mức hưởng của thẻ khi khám đúng quy định, đa số người là 80%. Thuốc hoặc vật tư ngoài danh mục và phần làm theo yêu cầu thì bạn tự trả.'),
    ((r'nhổ răng|răng khôn|trám răng|sâu răng|chữa răng|tủy răng|lấy cao răng|trồng răng|răng sứ|răng giả|niềng răng', _CARD), _OFF + rf'|{HOW_MANY}',
     f'Theo khoản 8 và khoản 6 Điều 23 {HEALTH}, bảo hiểm y tế không trả tiền răng giả và dịch vụ thẩm mỹ. Khám và chữa bệnh về răng thì theo khoản 1 Điều 21 Luật này vẫn thuộc phạm vi được hưởng. '
     'Như vậy, nhổ răng, chữa răng vì bệnh và do bác sĩ chỉ định thì được trả theo mức hưởng của thẻ. Trồng răng giả, niềng răng, làm răng thẩm mỹ thì không được trả.'),
    ((r'(?:người|đi) (?:nuôi|chăm|trông)[^.?!]{0,10}(?:bệnh|ốm)|người nhà|người chăm sóc', r'tiền ăn|ăn uống|chỗ ở|đi lại|tiền xe', _CARD), _OFF,
     f'Theo khoản 1 Điều 21 {HEALTH}, quỹ bảo hiểm y tế chỉ trả chi phí khám, chữa bệnh của người bệnh và chi phí vận chuyển trong một số trường hợp chuyển viện. '
     'Như vậy, không, tiền ăn ở, đi lại của người nuôi bệnh không được bảo hiểm y tế trả. Thẻ chỉ dùng cho chi phí khám, chữa của chính người bệnh.'),
    ((r'xét nghiệm|khám (?:sức khỏe|tổng quát)|kiểm tra sức khỏe', r'không (?:có )?bệnh|tổng quát|tự đi|sức khỏe', _CARD, _PAID), _OFF + r'|định kỳ|sàng lọc|xin việc|thai|ung thư|công ty',
     f'Theo khoản 3 Điều 23 {HEALTH}, khám sức khỏe không được bảo hiểm y tế trả, trừ khám sức khỏe định kỳ và khám sàng lọc theo lộ trình của Nhà nước. '
     'Như vậy, không, tự đi xét nghiệm, khám tổng quát khi không có bệnh thì bạn tự trả tiền. Có triệu chứng và được bác sĩ chỉ định xét nghiệm để chẩn đoán thì được trả theo mức hưởng của thẻ.'),
    ((r'(?:5|năm) năm liên tục', r'(?:6|sáu) (?:tháng|lần)[^.?!]{0,10}(?:lương|mức)|cùng chi trả|quá (?:6|sáu)', r'được gì|thế nào|bao nhiêu|có (?:được|lợi)|hưởng|sao'), r'triệu|gián đoạn|ngắt|ngưng|ngừng',
     f'Theo điểm d khoản 1 Điều 22 {HEALTH}, tham gia 5 năm liên tục và số tiền cùng chi trả trong năm quá 6 lần mức tham chiếu thì được trả 100%. '
     f'Như vậy, từ lúc phần bạn cùng trả trong năm vượt {vnd(6 * REFERENCE_LEVEL)} thì được bảo hiểm y tế trả 100% đến hết ngày 31/12 năm đó. Bệnh viện tra được số tiền này trên hệ thống, bạn giữ biên lai để đối chiếu khi cần.'),
    # ---- Tự nguyện ----
    ((r'tự nguyện', r'(?:mỗi|một|1|theo|cả) (?:năm|quý)|(?:3|6|12|ba|sáu) tháng (?:một|1) lần|(?:đóng|nộp) (?:gộp|dồn|trước)', r'đóng|nộp', r'được không|có được|có cho'), _OFF + r'|y tế|bhyt|\brút\b|thiếu|lương hưu|đóng thêm',
     f'Theo khoản 2 Điều 36 {LAW}, người đóng tự nguyện được chọn đóng hằng tháng, 03 tháng, 06 tháng hoặc 12 tháng một lần, hoặc đóng một lần cho nhiều năm về sau. '
     'Như vậy, có, bạn được chọn đóng 12 tháng một lần. Cũng có thể đóng hằng tháng, 3 tháng, 6 tháng một lần, hoặc đóng luôn cho nhiều năm về sau với số tiền thấp hơn.'),
    ((r'tự nguyện', r'(?:đi làm|vào làm|xin vào|làm)[^.?!]{0,10}(?:công ty|xí nghiệp|nhà máy)|ký hợp đồng', r'loại nào|thế nào|ra sao|đóng (?:gì|cái nào|bên nào)|có phải|tiếp|cả hai|có được'), _OFF + r'|y tế|bhyt|\brút\b|thai sản|nghỉ (?:việc|làm)|thôi việc|lương hưu',
     f'Theo khoản 1 và khoản 4 Điều 2 {LAW}, người làm theo hợp đồng lao động từ đủ 01 tháng phải đóng bắt buộc, còn tự nguyện chỉ dành cho người không thuộc diện bắt buộc. '
     'Như vậy, vào công ty thì bạn chuyển sang đóng bắt buộc và dừng đóng tự nguyện, hai khoảng thời gian được cộng lại. Đã đóng trước nhiều tháng thì được hoàn lại phần chưa dùng tới.'),
    ((r'tự nguyện', r'bao lâu|mấy năm|bao nhiêu năm', r'lương hưu|về hưu|nghỉ hưu|hưởng hưu'), _OFF + r'|\d+ năm|\d\d tuổi|bắt buộc|công ty',
     f'Theo Điều 98 {LAW}, người đóng tự nguyện được hưởng lương hưu khi đủ tuổi nghỉ hưu và đã đóng từ đủ 15 năm trở lên. '
     'Như vậy, đóng tự nguyện đủ 15 năm và đủ tuổi nghỉ hưu thì được lương hưu. Đến tuổi mà còn thiếu thì được đóng một lần cho phần còn thiếu.'),
    ((r'tự nguyện', r'đóng bù|nộp bù|đóng lại|truy đóng|đóng (?:thêm )?cho (?:những )?tháng', r'quên|thiếu|không đóng|bỏ|\bsót\b|trễ|chậm'), _OFF + r'|y tế|bhyt|\d+ năm|đủ tuổi',
     f'Theo khoản 3 Điều 36 {LAW}, đóng tự nguyện hằng tháng thì phải đóng ngay trong tháng đó, đóng 3 tháng một lần thì đóng trong 3 tháng. '
     'Như vậy, không, tháng đã qua hạn mà chưa đóng thì không đóng bù được, tháng đó coi như chưa tham gia. Bạn đóng tiếp từ tháng này, thời gian đã đóng trước đó vẫn được cộng.'),
    # ---- Bộ luật Lao động ----
    ((r'nghỉ việc|thôi việc|nghỉ làm|chấm dứt hợp đồng', r'(?:trả|thanh toán)[^.?!]{0,15}(?:lương|tiền)|quyết toán', r'(?:trong )?(?:bao nhiêu|mấy) ngày|bao lâu|khi nào|hạn'), _OFF + r'|thất nghiệp|bảo hiểm|trợ cấp',
     f'Theo khoản 1 Điều 48 {LABOUR}, trong 14 ngày làm việc kể từ ngày chấm dứt hợp đồng, hai bên phải thanh toán hết các khoản tiền. Một số trường hợp như công ty giải thể, tái cơ cấu được kéo dài nhưng không quá 30 ngày. '
     'Như vậy, công ty phải trả hết lương trong 14 ngày làm việc kể từ ngày bạn nghỉ. Quá hạn mà chưa trả thì bạn gửi yêu cầu bằng văn bản, rồi khiếu nại đến cơ quan lao động hoặc khởi kiện.'),
    ((r'trợ cấp thôi việc', r'tính|thế nào|bao nhiêu|ra sao|mấy tháng|được không|có được'), _OFF + r'|\d+ (?:năm|tháng)|thất nghiệp|công chức|viên chức|mất việc',
     f'Theo khoản 1 Điều 46 {LABOUR}, làm từ đủ 12 tháng thì mỗi năm làm việc được trợ cấp thôi việc một nửa tháng tiền lương. Theo khoản 2 Điều này, trừ đi thời gian đã đóng bảo hiểm thất nghiệp. '
     'Như vậy, mỗi năm làm việc được nửa tháng lương, nhưng chỉ tính thời gian chưa đóng bảo hiểm thất nghiệp. Lương để tính là bình quân 6 tháng trước khi nghỉ. Đóng bảo hiểm thất nghiệp đủ rồi thì hưởng trợ cấp thất nghiệp thay.'),
    ((r'sa thải|đuổi việc|bị đuổi|kỷ luật|ăn cắp|trộm', r'\bmất\b|còn không|có được giữ', r'(?:tiền |số năm |thời gian )?(?:bảo hiểm|đã đóng|đóng)'), _OFF + r'|bảo hiểm y tế|bhyt|mất việc',
     f'Theo Điều 71 {LAW}, nghỉ việc mà chưa hưởng lương hưu, chưa rút một lần thì được bảo lưu thời gian đóng bảo hiểm xã hội. Luật không trừ trường hợp bị sa thải. '
     'Như vậy, không mất, bị sa thải thì toàn bộ thời gian đã đóng bảo hiểm xã hội vẫn được giữ và cộng tiếp khi đi làm chỗ khác. Đã đóng thất nghiệp từ đủ 12 tháng thì vẫn được nộp hồ sơ trợ cấp thất nghiệp.'),
    ((r'phá sản|giải thể|đóng cửa|không còn', r'công ty|doanh nghiệp|xí nghiệp|nhà máy', r'\bmất\b|còn không|có sao|được giữ', r'(?:tiền |số năm |thời gian )?(?:bảo hiểm|đã đóng|đóng)'), _OFF + r'|bảo hiểm y tế|bhyt|mất (?:việc|bao|mấy)|xác nhận|thai|\bnợ\b|thất nghiệp|\bsổ\b',
     f'Theo Điều 71 {LAW}, nghỉ việc mà chưa hưởng lương hưu, chưa rút một lần thì được bảo lưu thời gian đóng bảo hiểm xã hội. '
     'Như vậy, không mất, tiền bảo hiểm nằm ở quỹ bảo hiểm xã hội chứ không ở công ty, nên những năm đã đóng vẫn được giữ. Bạn kiểm tra trên VssID, tháng nào công ty còn nợ thì đề nghị cơ quan bảo hiểm xã hội xử lý.'),
    ((r'chuyển[^.?!]{0,25}(?:việc|công việc|vị trí|bộ phận)|(?:việc|công việc|vị trí) khác', r'lương', r'thấp hơn|giảm|ít hơn|hạ'), _OFF + r'|đóng bảo hiểm|thai|\bsinh\b',
     f'Theo khoản 1 và khoản 3 Điều 29 {LABOUR}, công ty được tạm chuyển người lao động làm việc khác không quá 60 ngày làm việc cộng dồn trong một năm. Lương việc mới thấp hơn thì giữ lương cũ 30 ngày làm việc, sau đó ít nhất bằng 85% lương cũ. '
     'Như vậy, công ty chỉ được tạm chuyển tối đa 60 ngày làm việc trong một năm, và lương ít nhất bằng 85% lương cũ. Quá 60 ngày thì phải được bạn đồng ý bằng văn bản.'),
    ((r'nghĩa vụ quân sự|đi bộ đội|đi lính|xuất ngũ', r'nhận lại|quay lại|trở lại|giữ (?:chỗ|việc)|còn việc|làm lại', r'công ty|chỗ cũ|chủ'), _OFF + r'|bảo hiểm',
     f'Theo Điều 31 {LABOUR}, trong 15 ngày kể từ ngày hết thời hạn tạm hoãn hợp đồng, người lao động phải có mặt và công ty phải nhận lại nếu hợp đồng còn thời hạn. Đi nghĩa vụ quân sự là một trường hợp tạm hoãn theo Điều 30 Bộ luật này. '
     'Như vậy, có, công ty phải nhận lại bạn nếu hợp đồng lao động còn thời hạn. Bạn phải có mặt tại công ty trong 15 ngày kể từ ngày hết tạm hoãn.'),
    ((r'(?:9|10|11|12|13|14|chín|mười|mười một|mười hai) (?:tiếng|giờ)[^.?!]{0,12}(?:ngày|/ngày|mỗi ngày)|mỗi ngày[^.?!]{0,10}(?:9|10|11|12|13|14) (?:tiếng|giờ)', r'luật|được không|có đúng|có được|sai|quy định'), _OFF + r'|bảo hiểm|mang thai|có thai|phần trăm',
     f'Theo Điều 105 {LABOUR}, giờ làm việc bình thường không quá 8 giờ một ngày và 48 giờ một tuần. Công ty quy định giờ làm theo tuần thì không quá 10 giờ một ngày. Theo Điều 107 Bộ luật này, làm thêm phải được người lao động đồng ý. '
     'Như vậy, bình thường chỉ được làm 8 giờ một ngày, tối đa 10 giờ nếu công ty tính theo tuần và cả tuần không quá 48 giờ. Phần vượt là làm thêm giờ, phải được bạn đồng ý và trả lương cao hơn.'),
)

# Câu nào cũng nêu tuổi 75, 78 nên phải xét trước dữ kiện chung về tuổi hưởng (social_pension_fact).
_SOCIAL_ROWS = (
    ((_SOCIAL_PENSION, r'(?:chưa|không) (?:kịp )?(?:làm|nộp|có|xin)[^.?!]{0,20}(?:hồ sơ|đơn|đề nghị|thủ tục)', _DEAD, r'mai táng|chôn cất|được (?:gì|tiền)'), _OFF,
     f'Theo khoản 1 Điều 5 {SOCIAL}, người đang hưởng, hoặc đã có văn bản đề nghị và đủ điều kiện mà chưa có quyết định, khi chết thì được hỗ trợ chi phí mai táng. '
     'Như vậy, không, vì người mất chưa nộp văn bản đề nghị hưởng trợ cấp hưu trí xã hội nên không có khoản mai táng này. Nếu người mất từng đóng bảo hiểm xã hội thì gia đình xem thêm chế độ tử tuất.'),
    ((_SOCIAL_PENSION, r'truy lĩnh|truy lãnh|truy nhận|nhận bù|trả bù|lãnh bù|những tháng trước'), _OFF + r'|\bchết\b|lương hưu',
     f'Theo khoản 1 Điều 4 {SOCIAL}, thời gian hưởng trợ cấp hưu trí xã hội tính từ tháng Chủ tịch Ủy ban nhân dân cấp xã ký quyết định. '
     'Như vậy, không được truy lĩnh những tháng trước khi có quyết định, dù đã đủ tuổi từ lâu. Bạn nộp văn bản đề nghị ở Ủy ban nhân dân cấp xã càng sớm càng tốt.'),
    ((_SOCIAL_PENSION, r'(?:tính|hưởng|nhận|bắt đầu|lãnh)[^.?!]{0,15}từ (?:tháng|ngày|khi|lúc|bao giờ)|từ tháng nào'), _OFF + r'|\bchết\b|lương hưu|từ (?:đủ )?\d',
     f'Theo khoản 1 Điều 4 {SOCIAL}, thời gian hưởng trợ cấp hưu trí xã hội tính từ tháng Chủ tịch Ủy ban nhân dân cấp xã ký quyết định. '
     'Như vậy, tính từ tháng có quyết định, không tính lùi về tháng đủ tuổi. Bạn nộp văn bản đề nghị ở Ủy ban nhân dân cấp xã ngay khi đủ tuổi.'),
    ((_SOCIAL_PENSION, r'(?:chuyển|đổi|dời|dọn)[^.?!]{0,25}(?:xã|phường|tỉnh|nơi|chỗ|nhà|ở)'), _OFF + r'|\bchết\b',
     f'Theo khoản 2 Điều 4 {SOCIAL}, người hưởng đổi nơi cư trú thì đề nghị nhận trợ cấp ở nơi cư trú mới, xã mới chi trả tiếp từ tháng nơi cũ thôi chi trả. '
     'Như vậy, bạn nhận tiếp ở xã nơi ở mới, không bị mất tháng nào. Bạn làm văn bản đề nghị theo Mẫu số 01 gửi Ủy ban nhân dân cấp xã.'),
)


def social_pension_rule(text: str) -> str | None:
    return _said(text, _SOCIAL_ROWS)


def _beliefs(text: str) -> str | None:
    return _said(text, _BELIEFS)


def _rows(text: str) -> str | None:
    return _said(text, _SAID)


def _loss_and_lump(text: str) -> str | None:
    """Giám định suy giảm mấy phần trăm mà hỏi rút một lần: mốc 81% (điểm d khoản 1 Điều 70)."""
    loss = re.search(r'(?:suy giảm|mất sức|giám định|khuyết tật)[^.?!\d]{0,30}(\d{2,3}) ?(?:%|phần trăm)', text, re.I)
    if not (loss and _has(_ONCE, text) and _has(r'được không|có được|\bngay\b|được (?:rút|nhận)', text)) or _has(_OFF + r'|tai nạn lao động|bệnh nghề nghiệp|\bchết\b', text):
        return None
    rate = int(loss[1])
    said = (f'có, suy giảm {rate}% là từ 81% trở lên nên được rút một lần ngay, không phải chờ đủ 12 tháng. Bạn đã dừng đóng thì nộp sổ, đơn đề nghị và biên bản giám định y khoa'
            if rate >= 81 else f'không, suy giảm {rate}% là chưa đủ 81% nên không được rút ngay theo diện này. Muốn rút thì phải nghỉ việc đủ 12 tháng, đã đóng trước ngày 01/7/2025 và chưa đủ 20 năm đóng')
    return f'Theo điểm d khoản 1 Điều 70 {LAW}, người suy giảm khả năng lao động từ 81% trở lên đã dừng đóng thì được hưởng bảo hiểm xã hội một lần. Như vậy, {said}.'


def _survivor(text: str) -> str | None:
    """Con mấy tuổi, con khuyết tật, cha mẹ già có được tuất hằng tháng không (khoản 2 Điều 86)."""
    if not (_has(r'\btuất\b', text) and _has(r'được không|có được|được (?:hưởng |nhận )?tuất|có (?:hưởng|nhận)|\bkhông$', text)) or _has(_OFF + r'|tự nguyện|một lần|chọn|đang (?:hưởng|nhận)|hưu trí xã hội', text):
        return None
    need = ' Người mất phải đã đóng bắt buộc từ đủ 15 năm, đang hưởng lương hưu, hoặc mất do tai nạn lao động.'
    pay = f'mỗi tháng {vnd(0.5 * REFERENCE_LEVEL)}'
    loss = re.search(r'(\d{2,3}) ?(?:%|phần trăm)', text)
    if _has(r'\bcon\b|\bcháu\b', text) and loss and _has(r'suy giảm|khuyết tật|mất (?:\d{2,3} ?(?:%|phần trăm) )?sức|tàn tật|bại (?:não|liệt)|tâm thần', text):
        enough = int(loss[1]) >= 81
        said = f'có, con suy giảm từ 81% trở lên thì được hưởng tuất hằng tháng, không giới hạn tuổi, {pay}' if enough else f'không, con đã đủ 18 tuổi thì phải suy giảm từ 81% trở lên mới được, mức {loss[1]}% là chưa đủ'
        return f'Theo điểm b khoản 2 Điều 86 {LAW}, con bị suy giảm khả năng lao động từ 81% trở lên được hưởng trợ cấp tuất hằng tháng. Như vậy, {said}.{need if enough else ""}'
    age = re.search(r'(?:\bcon\b|\bcháu\b|\btôi\b|\bem\b|\bbé\b)[^.?!\d]{0,25}(\d{1,2}) tuổi', text, re.I)
    parent = re.search(r'\b(?:mẹ|bố|cha|ba|má)\b(?: già| đẻ| ruột| tôi| vợ| chồng)*[^.?!\d]{0,12}(\d{2}) tuổi', text, re.I)
    if parent and _has(r'\bcon\b[^.?!]{0,15}(?:\bmất\b|\bchết\b)|\b(?:anh|chị|em) (?:trai |gái )?(?:tôi )?(?:\bmất\b|chết)', text):
        return (f'Theo điểm d khoản 2 Điều 86 {LAW}, cha mẹ đủ tuổi nghỉ hưu mà người mất đang có nghĩa vụ nuôi dưỡng thì được hưởng trợ cấp tuất hằng tháng. Theo khoản 3 Điều này, người đã có lương hưu hoặc thu nhập từ mức tham chiếu trở lên thì không được. '
                f'Như vậy, có, cha mẹ đã đủ tuổi, không có lương hưu và được con nuôi dưỡng thì được tuất hằng tháng, {pay}.{need}') if int(parent[1]) >= 62 else None
    if not (age and _has(r'\b(?:bố|mẹ|cha|ba|má)\b', text)):
        return None
    years = int(age[1])
    said = f'có, {years} tuổi thì được hưởng tuất hằng tháng đến khi đủ 18 tuổi, {pay}' if years < 18 else f'không, con đã {years} tuổi thì không được tuất hằng tháng nữa dù còn đi học, trừ khi suy giảm khả năng lao động từ 81%'
    return f'Theo điểm a khoản 2 Điều 86 {LAW}, con của người mất được hưởng trợ cấp tuất hằng tháng đến khi đủ 18 tuổi. Như vậy, {said}.{need if years < 18 else " Gia đình có thể nhận tuất một lần."}'


def _wants_to_retire_now(text: str) -> str | None:
    """Đủ năm đóng, chưa đủ tuổi mà hỏi nghỉ hưu ngay được không: nói kết luận trước (Điều 64, Điều 65 Luật BHXH; Nghị định 135)."""
    age, paid = re.search(r'\b(4\d|5\d|6[01]) tuổi', text), re.search(r'đóng[^.?!\d]{0,12}(\d{2}) năm', text, re.I)
    man, woman = _has(r'\bnam\b|\bbố\b|\bchồng\b|\bông\b|\banh\b', text), _has(r'\bnữ\b|\bmẹ\b|\bvợ\b|\bbà\b|\bchị\b', text)
    if not (age and paid and man != woman and _has(r'(?:nghỉ|về|hưởng|nhận|lãnh) (?:lương )?hưu', text) and _has(r'được (?:nghỉ|về|hưởng|không|chưa)|có được|được luôn', text)) or \
            _has(_OFF + r'|nặng nhọc|độc hại|suy giảm|hầm lò|tháng tuổi|quân|công an|giáo viên|trước tuổi|sớm|\brút\b|một lần|bao giờ|khi nào|bao nhiêu|mấy|\bnếu\b|tự nguyện', text):
        return None
    sex, now = 'nam' if man else 'nu', date.today().year
    years, months = retirement_age(sex, now)
    if int(age[1]) >= years or int(paid[1]) < 15:
        return None
    need = f'{years} tuổi' + (f' {months} tháng' if months else '')
    # Không biết tháng sinh nên là khoảng năm.
    early, late = (retire_year(sex, int(age[1]), now, months=known) for known in (11, 0))
    when = f'khoảng năm {early}' if early == late else f'năm {early} hoặc năm {late}, tùy tháng sinh,'
    return (f'Theo Điều 64 {LAW}, muốn có lương hưu thì phải đủ tuổi nghỉ hưu và đóng từ đủ 15 năm, đóng nhiều năm cũng không thay cho tuổi. '
            f'Như vậy, chưa được, năm {date.today().year} lao động {"nam" if man else "nữ"} phải đủ {need}, mà người này mới {age[1]} tuổi. Đến {when} mới đủ tuổi. '
            'Chỉ được nghỉ sớm khi suy giảm khả năng lao động từ 61%, hoặc làm nghề nặng nhọc, độc hại từ đủ 15 năm.')


_DAY = r'(\d{1,2})/(\d{1,2})(?:/(20\d\d))?'


def _father_by_date(text: str) -> str | None:
    """"Vợ sinh 1/10 mà 5/12 mới xin nghỉ": đếm ngày rồi so với hạn 60 ngày (khoản 3 Điều 53)."""
    found = re.search(rf'\b(?:sinh|đẻ)\b[^.?!\d]{{0,15}}{_DAY}[^.?!]*?(?:mới |xin |bắt đầu |thì |đi )*{_DAY}', text, re.I)
    if not (found and _has(r'\bchồng\b|\bbố\b|\bcha\b', text) and _has(r'\bnghỉ\b', text)) or _has(r'triệu|\bmất\b|chết|dưỡng sức', text):
        return None
    try:
        born = date(int(found[3] or 2025), int(found[2]), int(found[1]))
        leave = date(int(found[6] or born.year), int(found[5]), int(found[4]))
        leave = leave if leave >= born else leave.replace(year=leave.year + 1)
    except ValueError:
        return None
    days = (leave - born).days
    if days > 200:
        return None
    said = (f'có, tính ra mới {days} ngày kể từ ngày vợ sinh nên còn trong hạn, chồng được nghỉ và được trả tiền' if days <= 60 else
            f'không, tính ra đã {days} ngày kể từ ngày vợ sinh, quá hạn 60 ngày nên chồng không còn được nghỉ hưởng thai sản')
    return f'Theo khoản 3 Điều 53 {LAW}, chồng phải bắt đầu nghỉ thai sản trong 60 ngày kể từ ngày vợ sinh con. Như vậy, {said}.'


def _father_by_child_age(text: str) -> str | None:
    child = re.search(r'\bcon\b[^.?!\d]{0,12}(\d) tháng( rưỡi)?', text, re.I)
    if not (child and _has(r'\bchồng\b|\bbố\b|\bcha\b', text) and _has(r'nghỉ[^.?!]{0,10}thai sản|nghỉ[^.?!]{0,8}(?:vợ )?(?:sinh|đẻ)', text) and _has(r'được không|có được|còn được', text)) or _has(r'triệu|\bmất\b|chết|đóng|con nuôi|\bốm\b', text):
        return None
    days = int(child[1]) * 30 + (15 if child[2] else 0)
    if 55 <= days <= 60:
        return None
    age = f'{child[1]} tháng{child[2] or ""}'
    said = (f'có, con mới {age} thì vẫn trong hạn 60 ngày nên chồng còn được nghỉ' if days < 60 else f'không, con đã {age} là quá 60 ngày kể từ ngày vợ sinh nên chồng không còn được nghỉ hưởng thai sản')
    return f'Theo khoản 3 Điều 53 {LAW}, chồng phải bắt đầu nghỉ thai sản trong 60 ngày kể từ ngày vợ sinh con. Như vậy, {said}.'


def _joblessness_months(text: str) -> str | None:
    """Hỏi cho nhiều mức thời gian đóng cùng lúc: 12 đến 36 tháng được 3 tháng, thêm đủ 12 tháng thì thêm 1, tối đa 12 (khoản 2 Điều 39)."""
    years = [int(year) for year in re.findall(r'(\d{1,2}) năm', text)]
    if not (_has(_JOBLESS, text) and 2 <= len(years) <= 3 and len(set(years)) == len(years) and _has(rf'{HOW_MANY} tháng', text)) or _has(_OFF + r'|rồi|sau đó|tiếp|đã (?:hưởng|nhận)|bảo lưu', text):
        return None
    each = ', '.join(f'đóng {year} năm được {min(12, max(3, year))} tháng' for year in years)
    return (f'Theo khoản 2 Điều 39 {JOBS}, đóng từ đủ 12 đến 36 tháng thì được 3 tháng trợ cấp, sau đó cứ đóng thêm đủ 12 tháng thì thêm 1 tháng, tối đa 12 tháng. '
            f'Như vậy, {each}. Bạn phải nộp hồ sơ trong 3 tháng kể từ ngày nghỉ việc.')


def _short_contract(text: str) -> str | None:
    """Hợp đồng ngắn có phải đóng bảo hiểm thất nghiệp không: mốc đủ 01 tháng (điểm a khoản 1 Điều 31)."""
    term = re.search(r'hợp đồng[^.?!\d]{0,25}(\d{1,2}|một|hai|ba) (tháng|tuần|ngày)', text, re.I)
    if not (term and _has(_JOBLESS, text) and _has(r'\bđóng\b|tham gia', text) and _has(r'có (?:phải|được|đóng)|được không|phải đóng', text)) or _has(_OFF + r'|thử việc|\brồi\b|trợ cấp|hưởng', text):
        return None
    number = {'một': 1, 'hai': 2, 'ba': 3}.get(term[1].lower()) or int(term[1])
    enough = number * {'tháng': 30, 'tuần': 7, 'ngày': 1}[term[2].lower()] >= 30
    said = f'có, hợp đồng {term[1]} {term[2]} là từ đủ 1 tháng trở lên nên phải đóng bảo hiểm thất nghiệp, cùng lúc với bảo hiểm xã hội bắt buộc' if enough else f'không, hợp đồng {term[1]} {term[2]} là dưới 1 tháng nên chưa phải đóng bảo hiểm thất nghiệp'
    return f'Theo điểm a khoản 1 Điều 31 {JOBS}, người làm theo hợp đồng lao động từ đủ 01 tháng trở lên phải tham gia bảo hiểm thất nghiệp. Như vậy, {said}.'


# Hỏi đúng ngày, đúng tuổi, đúng mức: xét cùng các quy tắc của asked_rules.
DAILY_FIRST = (*EXACT_FIRST, *PEOPLE_FIRST, *LABOUR_FIRST, _beliefs, _wants_to_retire_now, _father_by_date, _father_by_child_age, _joblessness_months)
_DAILY_RULES = (social_pension_rule, _loss_and_lump, _survivor, _short_contract, _rows, *PEOPLE_RULES, *LABOUR_RULES, *EXACT_RULES)


def daily_rule_fact(text: str) -> str | None:
    """Quy định trả lời đúng điều được hỏi, chỉ dùng khi chưa có dữ kiện nào nói ra kết quả."""
    return next((fact for rule in _DAILY_RULES if (fact := rule(text))), None)
