"""Robot bắt đầu phát sau khoảng một giây âm thanh thay vì chờ gần ba giây."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


class AudioPrimeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'Cần g++ để kiểm tra host')
    def test_starts_after_one_second_or_the_whole_short_clip(self):
        code = '''
#include <cassert>
#include "audio_prime.h"
int main() {
  assert(audioPrimeBytes(480000) == 49152);  // Khoảng 1 giây ở 24 kHz, 16 bit.
  assert(audioPrimeBytes(49152) == 49152);
  assert(audioPrimeBytes(9600) == 9600);     // Câu ngắn: đủ câu là phát.
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            source, program = Path(tmp)/'prime.cpp', Path(tmp)/'prime'
            source.write_text(code)
            build = subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-I', str(ROOT/'Emily'), '-o',
                                    str(program), str(source)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            self.assertEqual(subprocess.run([str(program)]).returncode, 0)

    def test_speaker_uses_it(self):
        self.assertIn('ring->used() >= audioPrimeBytes(total) || ended', (ROOT/'Emily/audio_out.h').read_text())


if __name__ == '__main__':
    unittest.main()
