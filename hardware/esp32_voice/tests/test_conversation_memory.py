import unittest

from conversation_memory import ConversationMemory


class ConversationMemoryTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.memory = ConversationMemory(window_s=120, clock=lambda: self.now)

    def test_returns_recent_turns_in_order(self):
        self.memory.add('robot', 'câu cũ', 'đáp cũ')
        self.now = 100
        self.memory.add('robot', 'câu mới', 'đáp mới')
        self.assertEqual(self.memory.get('robot'), [('câu cũ', 'đáp cũ'), ('câu mới', 'đáp mới')])
        self.now = 121
        self.assertEqual(self.memory.get('robot'), [('câu mới', 'đáp mới')])

    def test_keeps_only_max_turns(self):
        for i in range(5):
            self.memory.add('robot', str(i), str(i))
        self.assertEqual(self.memory.get('robot'), [('2', '2'), ('3', '3'), ('4', '4')])

    def test_memory_expires_after_window(self):
        self.memory.add('robot', 'câu hỏi', 'trả lời')
        self.now = 121
        self.assertEqual(self.memory.get('robot'), [])

    def test_sessions_are_isolated(self):
        self.memory.add('alice', 'câu A', 'đáp A')
        self.memory.add('bob', 'câu B', 'đáp B')
        self.assertEqual(self.memory.get('alice'), [('câu A', 'đáp A')])
        self.assertEqual(self.memory.get('bob'), [('câu B', 'đáp B')])
        self.assertEqual(self.memory.get('robot'), [])

    def test_get_returns_a_copy(self):
        self.memory.add('robot', 'hỏi', 'đáp')
        self.memory.get('robot').clear()
        self.assertEqual(self.memory.get('robot'), [('hỏi', 'đáp')])

    def test_replace_keeps_last_three(self):
        self.memory.add('web-1-2', 'cũ', 'cũ')
        self.memory.replace('web-1-2', [(str(i), 'đáp ' + str(i)) for i in range(5)])
        self.assertEqual(self.memory.get('web-1-2'), [('2', 'đáp 2'), ('3', 'đáp 3'), ('4', 'đáp 4')])
        self.memory.replace('web-1-2', [])
        self.assertEqual(self.memory.get('web-1-2'), [])

    def test_window_is_30_minutes(self):
        memory = ConversationMemory(clock=lambda: self.now)
        memory.add('robot-a', 'hỏi', 'đáp')
        self.now = 29 * 60
        self.assertEqual(memory.get('robot-a'), [('hỏi', 'đáp')])
        self.now = 31 * 60
        self.assertEqual(memory.get('robot-a'), [])


class GlobalPruneTests(unittest.TestCase):
    def test_expired_sessions_are_dropped_when_others_are_used(self):
        now = [0.0]
        memory = ConversationMemory(window_s=1800, clock=lambda: now[0])
        for index in range(100):
            memory.add(f'cu-{index}', 'Hỏi', 'Đáp')
        now[0] = 1801.0
        memory.add('moi', 'Hỏi', 'Đáp')
        self.assertEqual(memory.session_count(), 1)

    def test_live_sessions_survive_the_sweep(self):
        now = [0.0]
        memory = ConversationMemory(window_s=1800, clock=lambda: now[0])
        memory.add('cu', 'Hỏi', 'Đáp')
        now[0] = 1000.0
        memory.add('con-song', 'Hỏi', 'Đáp')
        now[0] = 1801.0
        memory.get('khac')
        self.assertEqual(memory.session_count(), 1)
        self.assertEqual(memory.get('con-song'), [('Hỏi', 'Đáp')])
class WholeConversationTests(unittest.TestCase):
    """Nhớ trọn cuộc trò chuyện (23/12): ba lượt gần nhất để hiểu câu nối tiếp, còn lời đã khai thì giữ hết cuộc."""
    def setUp(self):
        self.now = 0
        self.memory = ConversationMemory(clock=lambda: self.now)

    def test_every_turn_of_the_conversation_is_kept(self):
        for turn in range(12):
            self.memory.add('a', f'câu {turn}', f'đáp {turn}')
            self.now += 600
        self.assertEqual(len(self.memory.told('a')), 12)
        self.assertEqual(self.memory.told('a')[0], ('câu 0', 'đáp 0'))
        self.assertLessEqual(len(self.memory.get('a')), 3)
        self.assertEqual(self.memory.told('b'), [])

    def test_a_silent_conversation_is_forgotten(self):
        self.memory.add('a', 'tôi là nam', 'đáp')
        self.now = 1801
        self.assertEqual(self.memory.told('a'), [])

    def test_a_refused_turn_still_counts_as_said(self):
        self.memory.add('a', 'câu đầu', 'đáp đầu')
        token, _, _ = self.memory.begin_calc('a')
        self.assertEqual(token.told, (('câu đầu', 'đáp đầu'),))
        self.memory.finish_calc('a', token, 'viết lại', None, None, utterance='tôi đóng 18 năm')
        self.assertEqual(self.memory.told('a')[-1], ('tôi đóng 18 năm', ''))
        self.assertEqual(len(self.memory.get('a')), 1)

    def test_history_sent_by_the_web_is_kept_whole_and_can_be_emptied(self):
        self.memory.replace('w', [(f'câu {turn}', f'đáp {turn}') for turn in range(8)])
        self.assertEqual(len(self.memory.told('w')), 8)
        self.assertEqual(len(self.memory.get('w')), 3)
        self.memory.replace('w', [])
        self.assertEqual(self.memory.told('w'), [])


