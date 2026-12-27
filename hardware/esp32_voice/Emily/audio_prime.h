#pragma once
#include <cstddef>
#include <cstdint>

// Lượng tiếng cần có trước khi loa bắt đầu. Mạng tải nhanh khoảng gấp đôi tốc độ phát, nên một giây là đủ
// bù lúc Wi-Fi chậm; chờ nửa bộ đệm (2,7 giây tiếng) làm mỗi lần phát trễ thêm gần một giây.
constexpr size_t AUDIO_PRIME = 49152;
constexpr size_t audioPrimeBytes(uint32_t total) { return total < AUDIO_PRIME ? total : AUDIO_PRIME; }
