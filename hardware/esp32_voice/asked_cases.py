"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 5 của đợt hỏi rộng (23/12): khiếu nại, tử tuất, bộ đội, thẻ khi nghỉ việc,
tuổi và năm đóng khi muốn về hưu ngay. Dạng hàng của _SAID giống asked_life: mẫu phải có, mẫu không được có, câu dữ kiện."""
import re

from asked_life import _DEAD, _JOBLESS, _ONCE, _SICK_KIN, DECREE, HEALTH, HOW_MANY, JOBS, LAW, SAFETY, _has, _said
from money import REFERENCE_LEVEL, money_mentions, normalize, vnd

LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
HEALTH_DECREE = 'Nghị định số 188/2025/NĐ-CP'
_CAN = r'được không|có được|được chưa|có thể|được (?:nữa|hưởng|nhận|tính|cộng) (?:không|chưa)|có (?:bị|phải)|\bkhông$'
_BORN = r'\bsinh\b|\bđẻ\b|thai sản'
_PENSION = r'lương hưu|(?:nghỉ|về) hưu|\btính hưu\b'

_SAID = (
    # ---- Thất nghiệp ----
    ((r'cắt giảm|thu hẹp|giảm biên chế|tái cơ cấu|khó khăn|lý do kinh tế|thay đổi (?:cơ cấu|công nghệ)', r'công ty|doanh nghiệp|chủ|xưởng', rf'{HOW_MANY} (?:tháng|tiền)|bồi thường|đền bù'), r'triệu|\bnợ\b|đóng',
     f'Theo khoản 1 Điều 47 {LABOUR}, công ty trả trợ cấp mất việc làm cho người đã làm từ đủ 12 tháng, mỗi năm làm việc 01 tháng tiền lương, ít nhất 02 tháng. '
     'Theo khoản 2 Điều này, thời gian đã đóng bảo hiểm thất nghiệp được trừ ra. '
     'Như vậy, công ty phải trả trợ cấp mất việc làm mỗi năm 1 tháng lương, ít nhất 2 tháng lương. Chỉ tính thời gian chưa đóng bảo hiểm thất nghiệp, phần đã đóng thì bạn nhận trợ cấp thất nghiệp.'),
    ((_JOBLESS, r'(?:công ty|xưởng|nhà máy|chỗ làm|văn phòng)[^.?!]{0,15}(?:chuyển|dời)|theo (?:chồng|vợ|gia đình)|nhà xa|chuyển nhà|về quê', r'nghỉ|thôi việc', _CAN), r'triệu|chuyển (?:nơi )?hưởng|\d+ (?:năm|tháng)|đang (?:hưởng|nhận|lãnh)|tự ý|nghỉ ngang|không báo|\bnộp\b|hồ sơ',
     f'Theo Điều 38 {JOBS}, nghỉ việc đúng luật, đã đóng thất nghiệp từ đủ 12 tháng trong 24 tháng trước đó thì được hưởng trợ cấp thất nghiệp. Luật không xét lý do nghỉ. '
     'Như vậy, có, nghỉ vì lý do này vẫn được trợ cấp thất nghiệp nếu bạn đã đóng từ đủ 12 tháng. Bạn nhớ báo trước cho công ty, rồi nộp hồ sơ trong 3 tháng kể từ ngày nghỉ.'),
    ((_JOBLESS, r'khiếu nại|không đồng ý|khởi kiện|(?<!điều )\bkiện\b'), r'triệu|công ty (?:trốn|nợ|không đóng)',
     f'Theo khoản 2 Điều 51 {JOBS}, khiếu nại lần đầu gửi đến cơ quan bảo hiểm xã hội hoặc tổ chức dịch vụ việc làm công đã ra quyết định. Cũng có thể khởi kiện tại Tòa án. '
     'Như vậy, bạn khiếu nại lần đầu tại chính nơi đã từ chối hồ sơ, là trung tâm dịch vụ việc làm hoặc cơ quan bảo hiểm xã hội. Không đồng ý với kết quả thì khiếu nại lần hai hoặc khởi kiện ra Tòa án.'),
    ((_JOBLESS, r'(?:công ty|chủ|doanh nghiệp|đơn vị)[^.?!]{0,20}(?:\bnợ\b|chậm đóng|trốn đóng|(?:không|chưa) đóng)', _CAN + r'|\bsao\b|thế nào'), r'triệu|khiếu nại|\bkiện\b|bị phạt|xử phạt|tố cáo|(?:nợ|không trả|chậm) lương|không báo|nghỉ ngang|nghỉ luôn',
     f'Theo khoản 7 Điều 33 {JOBS}, công ty phải đóng đủ bảo hiểm thất nghiệp khi người lao động nghỉ việc. Không đóng đủ thì công ty phải trả khoản tiền bằng chế độ mà người lao động được hưởng. '
     'Như vậy, bạn vẫn không mất quyền lợi, công ty phải đóng đủ số còn nợ để bạn làm hồ sơ. Nếu không đóng thì công ty phải trả cho bạn khoản tiền bằng trợ cấp thất nghiệp. Bạn nộp hồ sơ trong 3 tháng, đừng chờ công ty.'),
    ((_JOBLESS, r'(?:nợ|không trả|chậm trả|chậm|quỵt) lương', r'nghỉ', _CAN), r'triệu|đang (?:hưởng|nhận)',
     f'Theo điểm b khoản 2 Điều 35 {LABOUR}, không được trả đủ lương hoặc bị trả lương không đúng hạn thì được nghỉ việc mà không cần báo trước. '
     f'Theo Điều 38 {JOBS}, nghỉ đúng luật và đã đóng thất nghiệp từ đủ 12 tháng thì được trợ cấp thất nghiệp. '
     'Như vậy, có, công ty nợ lương thì bạn nghỉ không cần báo trước vẫn đúng luật, nên vẫn được trợ cấp thất nghiệp nếu đã đóng từ đủ 12 tháng. Bạn giữ bằng chứng nợ lương và nộp hồ sơ trong 3 tháng.'),
    # ---- Rút một lần ----
    ((_ONCE, r'ung thư|bại liệt|xơ gan|lao nặng|\baids\b|\bhiv\b', _SICK_KIN), r'triệu|định cư|(?:vợ|chồng|bố|mẹ) (?:tôi |em )?(?:muốn|có được|được) rút',
     f'Theo điểm c khoản 1 Điều 70 {LAW}, chính người lao động mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS mới được rút một lần theo diện bệnh nặng. '
     'Như vậy, không, người thân mắc bệnh thì bạn không được rút một lần theo diện này. Muốn rút thì phải nghỉ việc đủ 12 tháng, đã đóng trước ngày 01/7/2025 và chưa đủ 20 năm đóng.'),
    ((_ONCE, r'suy thận|chạy thận|tiểu đường|đái tháo đường|bệnh tim|suy tim|tai biến|đột quỵ|tâm thần|bệnh nặng|hiểm nghèo'), r'triệu|định cư|ung thư|\d+ ?%|\bmất\b|chết',
     f'Theo điểm c và điểm d khoản 1 Điều 70 {LAW}, được rút ngay khi mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS, hoặc suy giảm khả năng lao động từ 81% trở lên. '
     'Như vậy, bệnh này không có trong danh sách được rút ngay, nên phải giám định suy giảm khả năng lao động từ 81% trở lên thì mới được rút ngay. Không đạt mức đó thì phải nghỉ việc đủ 12 tháng.'),
    ((_ONCE, r'xuất khẩu lao động|đi làm (?:việc )?ở (?:nhật|hàn|đài loan|đức|nước ngoài)|đi (?:nhật|hàn|đài loan|đức)|du học|đi lao động'), r'triệu|định cư|người (?:nhật|hàn)|về nước',
     f'Theo điểm b khoản 1 Điều 70 {LAW}, chỉ người ra nước ngoài để định cư mới được rút một lần theo diện này. '
     'Như vậy, không, đi làm hoặc đi học có thời hạn ở nước ngoài không phải là định cư nên không được rút ngay. Thời gian đã đóng được bảo lưu, về nước đóng tiếp thì cộng dồn.'),
    ((_ONCE, r'thường trú|tạm trú|về quê|(?:nơi|tỉnh) (?:khác|khai sinh|công ty)|đúng nơi|ở đâu'), r'triệu|định cư',
     f'Theo khoản 2 Điều 79 {LAW}, người lao động đủ điều kiện thì nộp hồ sơ hưởng một lần cho cơ quan bảo hiểm xã hội. Luật không bắt buộc phải về nơi đăng ký thường trú. '
     'Như vậy, bạn nộp hồ sơ tại cơ quan bảo hiểm xã hội thuận tiện cho bạn, không bắt buộc về nơi thường trú. Hồ sơ gồm sổ bảo hiểm xã hội và đơn đề nghị.'),
    ((_ONCE, r'thẻ|bảo hiểm y tế|bhyt', r'\bmất\b|còn|cắt|thu hồi|dùng được'), r'triệu|định cư',
     f'Theo khoản 3 Điều 70 {LAW}, khoản hưởng một lần chỉ tính trên thời gian đóng bảo hiểm xã hội, không liên quan đến bảo hiểm y tế. '
     'Như vậy, không, rút một lần không làm mất thẻ bảo hiểm y tế. Thẻ còn dùng hay không tùy bạn có còn đóng bảo hiểm y tế không, nghỉ việc rồi thì mua theo hộ gia đình.'),
    # ---- Thẻ bảo hiểm y tế ----
    ((r'nghỉ việc|nghỉ làm|thôi việc|chấm dứt hợp đồng|thất nghiệp', r'thẻ', r'(?:còn|hết)[^.?!]{0,20}(?:dùng|hạn|giá trị|hiệu lực|xài|khám)|(?:dùng|hạn|giá trị|xài)[^.?!]{0,20}(?:khi nào|bao lâu|bao giờ|ngày nào)|bị (?:cắt|khóa)'), r'triệu|thai sản|\bsinh\b|\bốm\b|đang (?:hưởng|nhận|lãnh)|5 năm|không lương',
     f'Theo điểm c khoản 4 Điều 16 {HEALTH}, thẻ không còn giá trị khi người có tên trong thẻ không tiếp tục tham gia bảo hiểm y tế. '
     'Như vậy, nghỉ việc, công ty báo giảm và ngừng đóng thì thẻ hết giá trị. Hưởng trợ cấp thất nghiệp thì được cấp thẻ, còn không thì bạn mua theo hộ gia đình. Đừng để ngắt quá 90 ngày kẻo mất thời gian 5 năm liên tục.'),
    ((r'(?:vssid|vneid|ứng dụng|điện thoại)[^.?!]{0,20}(?:lỗi|hỏng|không (?:mở|vào|dùng))|không (?:mở|vào|dùng|đăng nhập) được|mất điện thoại|hết pin|quên (?:mang |đem )?điện thoại|không (?:mang|đem|có) (?:theo )?điện thoại|không có (?:vssid|vneid)', r'khám|\bviện\b|chữa bệnh'), r'triệu|chưa (?:mua|đóng)|không (?:mua|đóng)|trẻ|\d tuổi',
     f'Theo khoản 1 Điều 37 {HEALTH_DECREE}, đi khám chỉ cần xuất trình căn cước hoặc căn cước công dân, hoặc tài khoản VNeID mức độ 2, hoặc thẻ bảo hiểm y tế bản giấy, bản điện tử. '
     'Như vậy, bạn mang căn cước hoặc căn cước công dân gắn chip đi khám là được, bệnh viện tra được thẻ từ số căn cước. Có thẻ giấy thì mang thẻ giấy kèm giấy tờ tùy thân.'),
    ((r'năm cuối|ra trường|tốt nghiệp', r'sinh viên|đại học|cao đẳng', r'thẻ|bảo hiểm y tế|bhyt'), r'triệu|đi làm rồi',
     f'Theo điểm b khoản 8 Điều 13 {HEALTH_DECREE}, sinh viên năm cuối đóng bảo hiểm y tế từ ngày 01/01 đến ngày cuối của tháng kết thúc khóa học. Nhà nước khuyến khích đóng đến hết ngày 31/12 và vẫn hỗ trợ mức đóng. '
     'Như vậy, thẻ dùng đến hết tháng kết thúc khóa học, còn nếu đã đóng cả năm thì đến hết ngày 31/12. Hết thẻ mà chưa đi làm thì mua tiếp theo hộ gia đình.'),
    # ---- Thai sản ----
    ((r'mang thai hộ', _CAN, _BORN), r'nhờ mang thai|người nhờ|\d+ tháng|được nghỉ|nghỉ (?:mấy|bao)',
     f'Theo khoản 3 Điều 54 {LAW}, lao động nữ mang thai hộ khi sinh con mà đủ điều kiện đóng thì được hưởng trợ cấp thai sản như người sinh con. '
     'Như vậy, có, người mang thai hộ được hưởng thai sản nếu đã đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh. Bạn nộp giấy chứng sinh hoặc giấy khai sinh của con cho công ty.'),
    ((r'thai sản|nghỉ (?:sinh|đẻ)', r'phá sản|giải thể|đóng cửa|bỏ trốn|ngừng hoạt động|không còn công ty'), r'triệu|đóng[^.?!]{0,20}\d+ tháng',
     f'Theo khoản 2 Điều 62 {LAW}, không còn người sử dụng lao động thì người lao động nộp hồ sơ thai sản thẳng cho cơ quan bảo hiểm xã hội. Khoản 3 Điều này cho thời hạn giải quyết 05 ngày làm việc. '
     'Như vậy, không mất, tiền thai sản do quỹ bảo hiểm xã hội trả chứ không phải công ty trả. Công ty không còn thì bạn tự nộp hồ sơ cho cơ quan bảo hiểm xã hội.'),
    ((r'thai sản|tiền (?:sinh|đẻ)', r'bao lâu|mấy ngày|khi nào|bao giờ', r'về tài khoản|có tiền|nhận (?:được )?tiền|chuyển (?:tiền|khoản)|\btrả\b'), r'triệu|tự nguyện|nộp (?:hồ sơ )?(?:trong|chậm)|\bhạn\b',
     f'Theo khoản 1 và khoản 3 Điều 62 {LAW}, công ty nộp hồ sơ trong 07 ngày làm việc. Sau đó cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc. '
     'Như vậy, khoảng 14 ngày làm việc kể từ khi bạn nộp đủ giấy cho công ty thì có tiền. Đã nghỉ việc và tự nộp cho cơ quan bảo hiểm xã hội thì chỉ 05 ngày làm việc.'),
    ((r'\bcon\b[^.?!]{0,15}(?:\bmất\b|\bchết\b)[^.?!]{0,10}(?:sau (?:khi )?sinh|ngay khi sinh)|(?:sau (?:khi )?|vừa |mới )(?:sinh|đẻ)[^.?!]{0,25}con (?:bị )?(?:mất|chết)', r'nghỉ|thai sản|chế độ|trợ cấp'), r'triệu|mẹ (?:mất|chết)',
     f'Theo khoản 1 Điều 53 {LAW}, thời gian nghỉ thai sản khi sinh con là 06 tháng theo khoản 1 Điều 139 Bộ luật Lao động. Luật hiện hành không rút ngắn thời gian này khi con mất sau sinh. '
     'Như vậy, người mẹ vẫn được nghỉ thai sản đủ 6 tháng và hưởng trợ cấp như bình thường. Bạn nộp giấy chứng sinh hoặc giấy tờ của bệnh viện cho công ty để làm hồ sơ.'),
    # ---- Lương hưu ----
    ((r'lương hưu|tiền hưu', r'(?:chuyển|đổi|dời|dọn)[^.?!]{0,25}(?:tỉnh|thành phố|quê|nơi|chỗ|nhà|ở)|về quê'), r'triệu|nước ngoài|công ty|chuyển (?:công tác|sang tự nguyện)',
     f'Theo Điều 82 {LAW}, người hưởng lương hưu đổi nơi nhận do chuyển nơi cư trú thì gửi văn bản cho cơ quan bảo hiểm xã hội đang chi trả. Trong 5 ngày làm việc được giải quyết. '
     'Như vậy, bạn gửi văn bản đề nghị đổi nơi nhận cho cơ quan bảo hiểm xã hội đang trả lương hưu, 5 ngày làm việc là được giải quyết. Đang nhận qua tài khoản ngân hàng thì vẫn nhận bình thường.'),
    ((_PENSION, r'nước ngoài|sang (?:mỹ|úc|nhật|hàn|đức|pháp|canada)', r'thăm|chơi|du lịch|tạm thời|vài tháng|\d+ (?:năm|tháng)|ở với con'), r'triệu|định cư|làm việc|lao động|\bcắt\b|\bdừng\b|\bmất\b',
     f'Theo khoản 1 Điều 75 {LAW}, lương hưu chỉ bị tạm dừng khi xuất cảnh trái phép, bị Tòa án tuyên bố mất tích hoặc không xác minh được thông tin người hưởng. '
     'Như vậy, có, ra nước ngoài hợp pháp thì vẫn được nhận lương hưu. Bạn nhận qua tài khoản ngân hàng, hoặc ủy quyền có chứng thực cho người nhà nhận thay, mỗi văn bản dùng tối đa 12 tháng.'),
    ((r'chưa (?:đủ|đến|tới) tuổi|trẻ tuổi|còn trẻ', r'đủ (?:20|25|30|35) năm|đóng (?:được |đủ )?(?:\w+ ){0,3}\d{2} năm', r'(?:về|nghỉ|hưởng|nhận|lãnh)[^.?!]{0,10}(?:lương )?hưu', _CAN), r'triệu|suy giảm|nặng nhọc|độc hại|hầm lò|\brút\b|một lần',
     f'Theo khoản 1 Điều 64 {LAW}, muốn có lương hưu phải đủ tuổi nghỉ hưu và đóng từ đủ 15 năm, đóng nhiều năm cũng không thay cho tuổi. '
     'Như vậy, không, đủ năm đóng mà chưa đủ tuổi thì chưa được lương hưu. Chỉ được nghỉ sớm khi suy giảm khả năng lao động từ 61%, hoặc làm nghề nặng nhọc, độc hại từ đủ 15 năm.'),
    ((r'đủ tuổi|hết tuổi|nghỉ hưu rồi|(?:đang|đã) (?:hưởng|nhận|lãnh|lĩnh|có) lương hưu|về hưu rồi', r'làm (?:tiếp|thêm|việc|lại)|đi làm|giữ lại', r'vừa[^.?!]{0,25}vừa|(?:cả )?(?:hai|2) khoản|cả lương|lương hưu[^.?!]{0,20}(?:và|với|lẫn) lương|có (?:được )?(?:nhận|hưởng) cả lương hưu'), r'triệu|\d+ năm|tự nguyện|\bcắt\b',
     f'Theo khoản 2 Điều 149 {LABOUR}, người đang hưởng lương hưu mà làm việc theo hợp đồng lao động mới thì được hưởng cả lương hưu và tiền lương. '
     'Như vậy, có, bạn được nhận cả lương hưu và tiền lương khi làm theo hợp đồng mới. Muốn có lương hưu thì phải chấm dứt hợp đồng cũ và làm hồ sơ hưởng lương hưu trước.'),
    ((r'lương hưu', r'(?:năm|tháng) cuối|cả quá trình|toàn bộ (?:quá trình|thời gian)|bình quân (?:mấy|bao nhiêu)|tính theo lương'), r'(?:làm|ở) (?:công ty|doanh nghiệp|tư nhân|nhà nước)|triệu|(?:19|20)\d\d|\d+ năm|tự nguyện',
     f'Theo Điều 72 {LAW}, lương nhà nước đóng từ trước năm 2025 thì tính bình quân một số năm cuối, lương do công ty tự quyết định thì tính bình quân toàn bộ thời gian đóng. '
     'Như vậy, làm công ty thì lương hưu tính theo bình quân toàn bộ quá trình đóng, có điều chỉnh theo trượt giá. Làm nhà nước thì tính bình quân từ 5 đến 20 năm cuối, tùy năm bắt đầu đóng.'),
    ((r'lương hưu', r'tối thiểu|thấp nhất', r'lương cơ sở|mức tham chiếu|bao nhiêu|có đúng|quy định'), r'triệu|tự nguyện|năm đóng|đóng (?:tối thiểu|ít nhất)|(?:đóng|thời gian)[^.?!]{0,40}(?:tối thiểu|thấp nhất)|(?:mấy|bao nhiêu) năm',
     f'Theo khoản 11 Điều 141 {LAW}, người đã đóng trước ngày 01/7/2025 và đóng bắt buộc từ đủ 20 năm thì lương hưu thấp nhất bằng mức tham chiếu. '
     f'Như vậy, lương hưu thấp nhất hiện nay là {vnd(REFERENCE_LEVEL)} một tháng, bằng lương cơ sở, nhưng chỉ cho người đã đóng trước ngày 01/7/2025 và có từ đủ 20 năm đóng bắt buộc. Đóng chưa đủ 20 năm thì không có mức thấp nhất này.'),
    ((r'bộ đội|đi lính|quân ngũ', r'(?:tính|cộng)[^.?!]{0,25}(?:hưu|bảo hiểm|vào|không)|(?:thời gian|năm)[^.?!]{0,25}(?:tính|cộng)'), r'triệu|thất nghiệp|rút|\bai đóng\b|phần trăm',
     f'Theo điểm đ khoản 1 Điều 2 {LAW}, hạ sĩ quan, binh sĩ, chiến sĩ nghĩa vụ công an thuộc diện đóng bảo hiểm xã hội bắt buộc, do đơn vị đóng. '
     f'Theo khoản 2 Điều 34 {DECREE}, xuất ngũ trước ngày 15/12/1993 mà chưa nhận trợ cấp cho thời gian đó thì được cộng. '
     'Như vậy, có, thời gian đi bộ đội được cộng vào thời gian đóng để tính lương hưu. Bạn mang quyết định xuất ngũ và lý lịch quân nhân đến cơ quan bảo hiểm xã hội để kiểm tra trên sổ.'),
    ((r'thâm niên', r'lương hưu|tính hưu|nghỉ hưu|đóng bảo hiểm', r'giáo viên|thầy|cô|nhà nước|công chức|viên chức|nghề'), r'triệu|vượt khung',
     f'Theo điểm a khoản 1 Điều 31 {LAW}, tiền lương đóng bảo hiểm của người hưởng lương nhà nước gồm lương theo ngạch, bậc, phụ cấp chức vụ, phụ cấp thâm niên vượt khung và phụ cấp thâm niên nghề. '
     'Như vậy, có, phụ cấp thâm niên nghề đã đóng bảo hiểm xã hội nên được tính vào bình quân tiền lương để tính lương hưu.'),
    # ---- Tử tuất ----
    ((_DEAD, r'\bcon\b', r'\btuất\b', r'(?:đến|tới)[^.?!]{0,15}(?:tuổi|khi nào|bao giờ|năm)|bao nhiêu tuổi|mấy tuổi|bao lâu'), r'triệu|tự nguyện|một lần|\d{2,3} ?(?:%|phần trăm)|khuyết tật|bại não|tâm thần',
     f'Theo điểm a khoản 2 Điều 86 {LAW}, con của người mất được hưởng trợ cấp tuất hằng tháng đến khi đủ 18 tuổi. Theo khoản 1 Điều 87 Luật này, mỗi người được 50% mức tham chiếu. '
     f'Như vậy, con được hưởng tuất hằng tháng đến khi đủ 18 tuổi, hiện nay mỗi tháng {vnd(0.5 * REFERENCE_LEVEL)}. Người mất phải đã đóng từ đủ 15 năm, đang hưởng lương hưu, hoặc mất do tai nạn lao động.'),
    ((r'\btuất\b', r'(?:hai|ba|bốn|2|3|4|mấy|nhiều|các) (?:con|đứa|người)|cùng (?:hưởng|được|nhận)|cả (?:vợ|mẹ|nhà)', _CAN), r'triệu|tự nguyện|chọn|một lần|\d+ năm|tối đa',
     f'Theo Điều 87 {LAW}, mỗi thân nhân đủ điều kiện được 50% mức tham chiếu một tháng, một người mất thì tối đa 04 người được hưởng. Theo khoản 2 Điều 86 Luật này, con hưởng đến khi đủ 18 tuổi, vợ hoặc chồng phải đủ tuổi nghỉ hưu hoặc suy giảm từ 81%. '
     f'Như vậy, có, nhiều người cùng được hưởng tuất hằng tháng, tối đa 4 người, mỗi người {vnd(0.5 * REFERENCE_LEVEL)} một tháng. Con chưa đủ 18 tuổi thì được, còn vợ hoặc chồng phải đủ tuổi nghỉ hưu mới được.'),
    ((r'\btuất\b', rf'{HOW_MANY} (?:người|thân nhân)|tối đa'), r'triệu|tự nguyện|chọn|một lần|\d+ năm|bao nhiêu tiền',
     f'Theo khoản 2 Điều 87 {LAW}, một người mất thì tối đa 04 thân nhân được hưởng trợ cấp tuất hằng tháng. Theo khoản 1 Điều này, mỗi người được 50% mức tham chiếu. '
     f'Như vậy, tối đa 4 người thân được hưởng tuất hằng tháng, mỗi người {vnd(0.5 * REFERENCE_LEVEL)} một tháng. Con được hưởng đến khi đủ 18 tuổi, vợ hoặc chồng phải đủ tuổi nghỉ hưu.'),
    ((_DEAD, r'không (?:có|còn) (?:người )?(?:thân|thân nhân|vợ con|gia đình)|một mình|độc thân', r'ai (?:nhận|hưởng|được|lãnh)|nhận|\btuất\b|\btiền\b'), r'triệu',
     f'Theo điểm d khoản 2 Điều 88 {LAW}, không có thân nhân thì trợ cấp tuất một lần được thực hiện theo quy định của pháp luật về thừa kế. '
     f'Như vậy, tiền tuất một lần được chia cho người thừa kế theo pháp luật về thừa kế. Người đứng ra lo mai táng thì được nhận trợ cấp mai táng {vnd(10 * REFERENCE_LEVEL)}, nếu người mất đủ thời gian đóng.'),
    ((r'tự tử|tự sát|tự kết liễu', r'\btuất\b|mai táng|bảo hiểm xã hội|chế độ'), r'triệu|bảo hiểm y tế|cấp cứu',
     f'Theo Điều 85 và Điều 88 {LAW}, chế độ tử tuất xét theo thời gian đã đóng và thân nhân, không loại trừ trường hợp tự tử. '
     f'Như vậy, có, gia đình vẫn được hưởng chế độ tử tuất. Người mất đã đóng bắt buộc từ đủ 12 tháng thì có thêm trợ cấp mai táng {vnd(10 * REFERENCE_LEVEL)}. Gia đình nộp hồ sơ trong 90 ngày.'),
    ((r'hưu trí xã hội|trợ cấp (?:người (?:già|cao tuổi)|tuổi già)', _DEAD, r'mai táng|chôn cất|ma chay|được (?:gì|tiền)'), r'triệu',
     f'Theo khoản 3 Điều 22 {LAW}, người đang hưởng trợ cấp hưu trí xã hội chết thì người lo mai táng được hỗ trợ chi phí mai táng theo pháp luật về người cao tuổi. '
     'Như vậy, có, người lo mai táng được hỗ trợ chi phí mai táng. Bạn nộp tờ khai ở Ủy ban nhân dân cấp xã. Mức tiền theo Nghị định 20 năm 2021, tài liệu ở đây không ghi số tiền nên bạn hỏi luôn khi nộp.'),
    # ---- Tai nạn lao động ----
    ((r'tai nạn|điện giật|ngã|sập|té', r'\bchết\b|\bmất\b(?! (?:sức|khả năng|\d))|tử vong|qua đời', r'(?:không|chưa|trốn)[^.?!]{0,15}(?:đóng|mua|có)[^.?!]{0,15}bảo hiểm', r'công trường|công ty|nhà thầu|\bchủ\b|xưởng|lao động'), r'triệu|bảo hiểm y tế',
     f'Theo khoản 4 Điều 39 {SAFETY}, công ty không đóng bảo hiểm tai nạn lao động thì ngoài tiền bồi thường còn phải trả thay khoản tiền của quỹ bảo hiểm. Theo khoản 4 Điều 38 Luật này, tai nạn chết người thì bồi thường ít nhất 30 tháng tiền lương. '
     f'Như vậy, người thuê lao động phải bồi thường cho gia đình ít nhất 30 tháng tiền lương. Họ còn phải trả khoản {vnd(36 * REFERENCE_LEVEL)} mà lẽ ra quỹ bảo hiểm trả. Nếu tai nạn do lỗi của chính người mất thì phần bồi thường giảm còn ít nhất 40%.'),
    ((r'nghỉ trưa|giờ nghỉ(?! việc| làm| hưu)|giải lao|ăn (?:trưa|ca|giữa ca)|đi vệ sinh|tắm', r'công ty|xưởng|chỗ làm|nơi làm|nhà máy|căng tin|căn tin', r'ngã|té|tai nạn|bị thương|bỏng'), r'triệu|ở nhà|về nhà|ngoài quán',
     f'Theo điểm a khoản 1 Điều 45 {SAFETY}, tai nạn tại nơi làm việc và trong giờ làm việc được tính cả lúc nghỉ giải lao, ăn giữa ca, đi vệ sinh. '
     'Như vậy, có, bị tai nạn trong giờ nghỉ tại công ty vẫn được tính là tai nạn lao động. Suy giảm khả năng lao động từ 5% trở lên thì có trợ cấp. Bạn báo công ty lập biên bản ngay.'),
    ((r'bệnh nghề nghiệp|bụi phổi|điếc nghề', r'(?:sau khi|đã|sau) (?:nghỉ việc|nghỉ hưu|thôi việc|nghỉ làm)|nghỉ (?:việc|hưu) (?:rồi|được|\d)|không còn làm', _CAN + r'|sao|thế nào'), r'triệu|\d+ ?%',
     f'Theo khoản 2 Điều 46 {SAFETY}, đã nghỉ hưu hoặc thôi việc mà phát hiện bệnh nghề nghiệp trong thời gian quy định thì được giám định để giải quyết chế độ. '
     'Như vậy, có, bạn vẫn được giám định và hưởng chế độ bệnh nghề nghiệp nếu bệnh phát hiện trong thời gian bảo đảm của bệnh đó. Bạn khám bệnh nghề nghiệp, rồi nộp hồ sơ cho cơ quan bảo hiểm xã hội.'),
    ((r'giám định lại|tái phát', r'thương tật|tai nạn|bệnh nghề nghiệp|vết thương|suy giảm', _CAN + r'|khi nào|bao lâu'), r'triệu|bảo hiểm y tế|viện phí',
     f'Theo Điều 47 {SAFETY}, thương tật tái phát đã điều trị ổn định thì được giám định lại. Các trường hợp khác thì sau 24 tháng kể từ lần giám định trước. '
     'Như vậy, có, vết thương tái phát mà điều trị ổn định rồi thì được giám định lại ngay. Không tái phát thì phải đủ 24 tháng kể từ lần giám định trước. Tỷ lệ tăng lên thì trợ cấp được tính lại.'),
    # ---- Bộ luật Lao động ----
    ((r'người nước ngoài|lao động nước ngoài', r'(?:6[1-9]|7\d) tuổi|đủ tuổi nghỉ hưu|quá tuổi', r'đóng|tham gia'), r'triệu|bảo hiểm y tế|thất nghiệp',
     f'Theo điểm b khoản 2 Điều 2 {LAW}, người nước ngoài đã đủ tuổi nghỉ hưu khi ký hợp đồng thì không thuộc diện đóng bảo hiểm xã hội bắt buộc. '
     'Như vậy, không, người nước ngoài đã đủ tuổi nghỉ hưu lúc ký hợp đồng thì không phải đóng bảo hiểm xã hội bắt buộc. Năm 2026 tuổi nghỉ hưu là 61 tuổi 6 tháng với nam, 57 tuổi với nữ.'),
    ((r'mang thai|có thai|có bầu|\bbầu\b|nghỉ thai sản|nuôi con nhỏ|cưới', r'(?:bị |cho |đuổi)[^.?!]{0,12}(?:nghỉ việc|thôi việc|đuổi|sa thải|việc)|sa thải|chấm dứt hợp đồng|đuổi việc', _CAN), r'triệu|thất nghiệp|thai sản không|tiền|hết hạn hợp đồng|hết hợp đồng|xin nghỉ',
     f'Theo khoản 3 Điều 137 {LABOUR}, công ty không được sa thải hoặc chấm dứt hợp đồng vì lý do kết hôn, mang thai, nghỉ thai sản, nuôi con dưới 12 tháng tuổi. '
     'Như vậy, không, công ty không được cho bạn nghỉ việc vì mang thai. Bị cho nghỉ trái luật thì công ty phải nhận lại và trả lương, đóng bảo hiểm cho những ngày đó. Bạn báo công đoàn hoặc khởi kiện ra Tòa án.'),
    # ---- Ai phải đóng ----
    ((r'\b(?:6[1-9]|7\d) tuổi|quá tuổi|hết tuổi lao động|cao tuổi|đã đủ tuổi', r'đi làm|làm (?:bảo vệ|công ty|thuê|việc|tiếp)|ký hợp đồng', r'phải (?:đóng|tham gia)|có đóng|có phải'), r'tự nguyện|triệu|bảo hiểm y tế|bhyt|\d+ năm|chủ hộ|giám đốc|nước ngoài',
     f'Theo khoản 1 và khoản 7 Điều 2 {LAW}, người làm việc theo hợp đồng lao động từ đủ 01 tháng thì phải đóng bắt buộc, trừ người đang hưởng lương hưu, trợ cấp bảo hiểm xã hội hằng tháng. '
     'Như vậy, đang hưởng lương hưu thì không phải đóng, còn chưa có lương hưu mà ký hợp đồng từ đủ 1 tháng thì vẫn phải đóng. Số năm đóng này được cộng để sau này hưởng lương hưu.'),
    ((r'giám đốc|chủ tịch hội đồng|thành viên (?:góp vốn|hội đồng)|chủ doanh nghiệp|người quản lý|kiểm soát viên', r'không (?:hưởng |nhận |có |lấy |lãnh |lĩnh )*lương', r'đóng|tham gia'), r'triệu|bảo hiểm y tế|tự nguyện|tỷ lệ|phần trăm|quỹ nào|mức đóng|thất nghiệp',
     f'Theo điểm n khoản 1 Điều 2 {LAW}, người quản lý doanh nghiệp không hưởng tiền lương cũng thuộc diện đóng bảo hiểm xã hội bắt buộc. '
     f'Như vậy, có, giám đốc, kiểm soát viên và người quản lý không hưởng lương vẫn phải đóng. Mức làm căn cứ đóng do bạn chọn, thấp nhất {vnd(REFERENCE_LEVEL)}, cao nhất {vnd(20 * REFERENCE_LEVEL)}. Đã đủ tuổi nghỉ hưu thì không phải đóng.'),
    ((r'hộ kinh doanh|chủ hộ|kinh doanh', r'thuế khoán|nộp khoán|khoán thuế|(?:không|chưa)[^.?!]{0,10}kê khai', r'đóng|tham gia'), r'triệu|bảo hiểm y tế|tự nguyện',
     f'Theo khoản 2 Điều 3 {DECREE}, chủ hộ có đăng ký kinh doanh nộp thuế theo phương pháp kê khai thì đóng bắt buộc từ ngày 01/7/2025. Các chủ hộ có đăng ký kinh doanh còn lại đóng từ ngày 01/7/2029. '
     'Như vậy, chủ hộ không nộp thuế theo phương pháp kê khai thì chưa phải đóng, đến ngày 01/7/2029 mới bắt buộc. Khi chuyển sang nộp thuế kê khai thì phải đóng ngay.'),
    ((r'chậm đóng|nộp chậm|đóng chậm|đóng trễ', r'\blãi\b|nộp thêm|phải trả', rf'{HOW_MANY}|thế nào|\bsao\b'), r'triệu|bảo hiểm y tế|bhyt|trốn đóng|tự nguyện|phạt|hai|\d',
     f'Theo khoản 1 Điều 40 {LAW}, công ty chậm đóng phải đóng đủ và nộp thêm 0,03% mỗi ngày trên số tiền chậm đóng. '
     'Như vậy, công ty phải nộp thêm 0,03% mỗi ngày tính trên số tiền chậm đóng, ngoài việc đóng đủ số còn thiếu. Công ty còn có thể bị xử phạt hành chính. Người lao động không phải chịu khoản này.'),
)


def _father_later(text: str) -> str | None:
    """Vợ sinh đã lâu chồng mới xin nghỉ: ngày bắt đầu nghỉ phải trong 60 ngày từ ngày vợ sinh (khoản 3 Điều 53)."""
    after = re.search(r'\b(?:sinh|đẻ)\b[^.?!\d]{0,20}(\d{1,2}) (tháng|tuần|ngày)', text, re.I)
    if not (after and _has(r'chồng|\bbố\b|\bcha\b', text) and _has(r'mới (?:xin |được |đi )?nghỉ|nghỉ (?:muộn|sau)|còn (?:được )?nghỉ|có được nghỉ|được không', text) and _has(r'\bnghỉ\b', text)) or _has(r'\bmất\b|chết|triệu|tiền|đóng|dưỡng sức', text):
        return None
    days = int(after[1]) * {'tháng': 30, 'tuần': 7, 'ngày': 1}[after[2].lower()]
    said = (f'có, mới {after[1]} {after[2]} thì vẫn trong hạn 60 ngày nên chồng còn được nghỉ thai sản. Phải bắt đầu nghỉ trước khi hết 60 ngày kể từ ngày vợ sinh, nghỉ làm nhiều lần cũng được'
            if days <= 60 else f'không, đã {after[1]} {after[2]} là quá 60 ngày kể từ ngày vợ sinh nên chồng không còn được nghỉ hưởng thai sản')
    return (f'Theo khoản 3 Điều 53 {LAW}, chồng phải bắt đầu nghỉ thai sản trong 60 ngày kể từ ngày vợ sinh con. Như vậy, {said}.')


def _before_birth(text: str) -> str | None:
    early = re.search(r'nghỉ[^.?!\d]{0,15}trước (?:khi )?(?:sinh|đẻ)[^.?!\d]{0,10}(\d) tháng|nghỉ[^.?!\d]{0,15}(\d) tháng trước (?:khi )?(?:sinh|đẻ)', text, re.I)
    if not early or _has(r'đóng|triệu|nghỉ việc|thôi việc|chấm dứt|dưỡng thai|không lương', text):
        return None
    months = int(early[1] or early[2])
    said = (f'có, bạn được nghỉ trước khi sinh {months} tháng, và {months} tháng này tính vào 6 tháng nghỉ thai sản, sau khi sinh còn {6 - months} tháng' if months <= 2 else
            f'không, chỉ được nghỉ trước khi sinh tối đa 2 tháng. Muốn nghỉ sớm hơn thì cần giấy nghỉ dưỡng thai của bệnh viện hoặc xin nghỉ không lương')
    return f'Theo khoản 1 Điều 139 {LABOUR}, lao động nữ được nghỉ thai sản 06 tháng, trong đó nghỉ trước khi sinh không quá 02 tháng. Như vậy, {said}.'


def _old_pension_raise(text: str) -> str | None:
    """Nghỉ hưu trước năm 1995, lương hưu thấp: tăng 8% rồi xét mức 3.800.000 đồng (khoản 1, 2 Điều 2 Nghị định 162/2026)."""
    amounts = [round(amount.value) for amount in money_mentions(normalize(text))]
    since = re.search(r'(?:hưu|nghỉ)[^.?!\d]{0,15}((?:19|20)\d{2})', text, re.I)
    if not (len(amounts) == 1 and since and _has('lương hưu', text) and _has(r'tăng|điều chỉnh|bù', text)) or _has(r'\bđóng\b|rút', text):
        return None
    raised = amounts[0] if _has(r'sau (?:khi )?(?:được )?tăng 8|đã tăng 8|tăng 8% rồi', text) else round(amounts[0] * 1.08)
    rule = 'Theo khoản 2 Điều 2 Nghị định số 162/2026/NĐ-CP, người nghỉ hưu trước ngày 01/01/1995 mà sau khi tăng 8% vẫn dưới 3.800.000 đồng thì được tăng thêm. '
    if int(since[1]) >= 1995 and not _has(r'trước (?:ngày 0?1/0?1/|tháng 1/|năm )?1995', text):
        return f'{rule}Như vậy, nghỉ hưu năm {since[1]} thì chỉ được tăng 8%, thành {vnd(raised)} một tháng, không có khoản tăng thêm này.'
    if raised >= 3_800_000:
        return f'{rule}Như vậy, không, sau khi tăng 8% lương hưu đã là {vnd(raised)}, không thấp hơn 3.800.000 đồng nên không được tăng thêm nữa.'
    if raised <= 3_500_000:
        return f'{rule}Như vậy, có, sau khi tăng 8% là {vnd(raised)}, được cộng thêm 300.000 đồng nữa, thành {vnd(raised + 300_000)} một tháng.'
    return f'{rule}Như vậy, có, sau khi tăng 8% là {vnd(raised)}, được nâng tiếp lên bằng 3.800.000 đồng một tháng.'


def _woman_past_thirty(text: str) -> str | None:
    """Đã đóng đủ mức tối đa mà hỏi có nên đóng thêm: tỷ lệ không tăng nữa, chỉ thêm trợ cấp một lần (Điều 66, Điều 68)."""
    paid = re.search(r'đóng (?:được |đủ )?(\d{2}) năm', text, re.I)
    woman, man = _has(r'\bnữ\b|\bmẹ\b|\bvợ\b|\bchị\b|\bbà\b', text), _has(r'\bnam\b|\bbố\b|\bchồng\b|\bông\b', text)
    if not (paid and woman != man and _has(r'(?:nên|có (?:nên|lợi)|được lợi|cần)[^.?!]{0,15}đóng (?:thêm|tiếp|nữa)|đóng (?:thêm|tiếp|nữa)[^.?!]{0,20}(?:lợi|được gì|để làm gì|có (?:tăng|thêm))', text)) or _has(r'triệu|tuổi|bao giờ|khi nào', text):
        return None
    full = 30 if woman else 35
    years = int(paid[1])
    if years < full:
        return None
    return (f'Theo khoản 1 Điều 66 {LAW}, tỷ lệ lương hưu tối đa là 75%, {"nữ đóng đủ 30 năm" if woman else "nam đóng đủ 35 năm"} là đạt. Theo khoản 2 Điều 68 Luật này, mỗi năm đóng cao hơn được trợ cấp một lần 0,5 tháng bình quân lương đóng. '
            f'Như vậy, đóng {years} năm đã đạt tỷ lệ tối đa 75%, đóng thêm không làm tăng tỷ lệ nữa. Mỗi năm đóng thêm chỉ được trợ cấp một lần 0,5 tháng bình quân lương. Còn đang đi làm công ty thì vẫn phải đóng theo quy định.')


def _child_sick_days(text: str) -> str | None:
    """Con mấy tuổi thì được nghỉ mấy ngày khi con ốm (khoản 1 Điều 44); hỏi cho hai bé thì mỗi bé một câu."""
    child = re.search(r'\b(?:con|bé|cháu|đứa)\b[^.?!\d]{0,15}(\d{1,2}) (tuổi|tháng)', text, re.I)
    if not (child and _has(r'\bốm\b|bệnh|\bsốt\b|nằm viện|nhập viện', text) and _has(r'\bnghỉ\b|chế độ', text) and _has(rf'{HOW_MANY} ngày|bao lâu|được nghỉ', text)) or _has(r'triệu|bảo hiểm y tế|bhyt|vợ chồng|cả hai|ung thư|viện phí|\bsinh\b|(?:nghỉ|ốm|viện) \d+ ngày', text):
        return None
    age = int(child[1]) if child[2].lower() == 'tuổi' else int(child[1]) // 12
    said = (f'không, chế độ này chỉ dành cho con dưới 07 tuổi, mà con đã {child[1]} {child[2]} nên bạn không được hưởng' if age >= 7 else
            f'con {child[1]} {child[2]} ốm thì được nghỉ tối đa {20 if age < 3 else 15} ngày một năm. Mức này tính riêng cho mỗi con, theo ngày làm việc')
    return (f'Theo khoản 1 Điều 44 {LAW}, chế độ chăm con ốm dành cho con dưới 07 tuổi. Con dưới 03 tuổi thì tối đa 20 ngày một năm, từ đủ 03 tuổi đến dưới 07 tuổi thì tối đa 15 ngày. '
            f'Như vậy, {said}.')


def _overtime(text: str) -> str | None:
    """Làm thêm giờ được trả mấy lần: nói đúng ngày được hỏi trước (khoản 1, 2 Điều 98 Bộ luật Lao động)."""
    if not (_has(r'tăng ca|làm thêm|đi làm|làm (?:ca |ban |buổi )*đêm|làm (?:ngày|vào)', text) and _has(rf'mấy lần|phần trăm|{HOW_MANY}|gấp', text) and _has(r'lương|trả|tiền|cộng thêm|được thêm', text)) or _has(r'bảo hiểm|triệu|\d+ (?:nghìn|đồng)|trợ cấp|\d+ ?%', text):
        return None
    days = ((r'\btết\b|\blễ\b', 'làm thêm vào ngày lễ, tết được trả ít nhất 300% lương, chưa kể tiền lương ngày lễ của người hưởng lương ngày'),
            (r'chủ nhật|cuối tuần|ngày nghỉ|thứ bảy', 'làm thêm vào ngày nghỉ hằng tuần được trả ít nhất 200% lương'),
            (r'\bđêm\b|\bca (?:3|ba|đêm)\b', 'làm ban đêm được trả thêm ít nhất 30% lương, làm thêm giờ vào ban đêm thì cộng thêm 20% nữa'),
            (r'tăng ca|làm thêm|ngày thường', 'làm thêm giờ ngày thường được trả ít nhất 150% lương'))
    asked = [said for pattern, said in days if _has(pattern, text)][:1]
    if not asked:
        return None
    others = ', '.join(short for (_, said), short in zip((days[0], days[1], days[3]), ('ngày lễ, tết ít nhất 300%', 'ngày nghỉ hằng tuần ít nhất 200%', 'ngày thường ít nhất 150%')) if said not in asked)
    law = 'khoản 2 và khoản 3' if asked[0].startswith('làm ban đêm') else 'khoản 1'
    return (f'Theo {law} Điều 98 {LABOUR}, tiền lương làm thêm giờ và làm ban đêm tính theo tỷ lệ của tiền lương thực trả. '
            f'Như vậy, {asked[0]}. Làm thêm giờ vào {others}.')


def _rows(text: str) -> str | None:
    return _said(text, _SAID)


CASE_RULES = (_child_sick_days, _overtime, _father_later, _before_birth, _old_pension_raise, _woman_past_thirty, _rows)
