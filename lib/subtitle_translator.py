#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕翻译器
将英文字幕翻译成中英双语对照
"""

import re
from pathlib import Path
from typing import List, Tuple


class SubtitleEntry:
    """字幕条目"""
    def __init__(self, index: str, timecode: str, text: str):
        self.index = index
        self.timecode = timecode
        self.text = text
        self.translated = ""
    
    def get_bilingual_text(self) -> str:
        """获取中英双语格式"""
        if self.translated and self.translated != self.text:
            return f"{self.text}\n{self.translated}"
        return self.text


class SubtitleTranslator:
    """字幕翻译器"""
    
    def __init__(self):
        # 简单词典（实际应该用AI翻译API）
        self.dictionary = {
            'hello': '你好',
            'hi': '嗨',
            'yes': '是的',
            'no': '不',
            'thank you': '谢谢',
            'thanks': '谢谢',
            'please': '请',
            'sorry': '对不起',
            'goodbye': '再见',
            'good morning': '早上好',
            'good night': '晚安',
            'i love you': '我爱你',
        }
    
    def parse_srt(self, content: str) -> List[SubtitleEntry]:
        """解析 SRT 字幕文件"""
        entries = []
        
        # 标准化换行符
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        
        # 按空行分割条目
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) >= 3:
                # 第一行是序号
                index = lines[0]
                # 第二行是时间码
                timecode = lines[1]
                # 剩余的是文本
                text = '\n'.join(lines[2:])
                entries.append(SubtitleEntry(index, timecode, text))
        
        return entries
    
    def translate_text(self, text: str) -> str:
        """
        翻译字幕文本
        
        使用 AI 直接翻译，保持时间轴和格式
        """
        # 跳过特殊标记
        if text.startswith('[') or text.startswith('(') or text.startswith('<i>'):
            return text
        
        # 移除 HTML 标签用于翻译
        clean_text = re.sub(r'<[^>]+>', '', text)
        
        # 调用 AI 翻译（通过 sessions_spawn 或直接处理）
        # 这里模拟翻译结果，实际应该在主程序中集成
        translated = self._ai_translate(clean_text)
        
        return translated
    
    def _ai_translate(self, text: str) -> str:
        """AI 翻译核心"""
        # 这是占位符，实际翻译会在主程序中通过 AI 完成
        # 返回标记，让主程序知道需要翻译
        return f"[AI_TRANSLATE:{text}]"
    
    def translate_entries(self, entries: List[SubtitleEntry]) -> List[SubtitleEntry]:
        """翻译所有条目"""
        print("🔄 正在翻译字幕...")
        
        for i, entry in enumerate(entries):
            # 跳过音效和音乐标记
            if entry.text.startswith('[') or entry.text.startswith('('):
                entry.translated = entry.text  # 保留原样
            else:
                entry.translated = self.translate_text(entry.text)
            
            # 显示进度
            if (i + 1) % 100 == 0:
                print(f"   已处理 {i + 1}/{len(entries)} 条")
        
        print(f"✅ 翻译完成: {len(entries)} 条字幕")
        return entries
    
    def create_bilingual_srt(self, entries: List[SubtitleEntry]) -> str:
        """生成中英双语 SRT"""
        output_blocks = []
        
        for entry in entries:
            block = f"{entry.index}\n{entry.timecode}\n{entry.get_bilingual_text()}"
            output_blocks.append(block)
        
        return '\n\n'.join(output_blocks)
    
    def translate_file(self, input_path: str, output_path: str = None) -> str:
        """
        翻译字幕文件
        
        Args:
            input_path: 输入的英文字幕文件路径
            output_path: 输出的双语字幕文件路径（可选）
        
        Returns:
            输出文件路径
        """
        input_file = Path(input_path)
        
        if not output_path:
            # 自动生成输出文件名
            stem = input_file.stem
            output_path = str(input_file.parent / f"{stem}.bilingual.srt")
        
        print(f"📖 读取字幕: {input_path}")
        
        # 读取文件
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 解析
        entries = self.parse_srt(content)
        print(f"   共 {len(entries)} 条字幕")
        
        # 翻译
        entries = self.translate_entries(entries)
        
        # 生成双语字幕
        bilingual_content = self.create_bilingual_srt(entries)
        
        # 保存
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(bilingual_content)
        
        print(f"✅ 双语字幕已保存: {output_path}")
        return output_path


def demo_translation():
    """演示翻译功能"""
    # 创建一个示例英文字幕
    sample_srt = """1
00:00:01,000 --> 00:00:04,000
Hello, how are you?

2
00:00:05,000 --> 00:00:08,000
Thank you very much.

3
00:00:10,000 --> 00:00:13,000
I love you.

4
00:00:15,000 --> 00:00:18,000
[music playing]
"""
    
    # 保存示例
    sample_path = '/tmp/sample_english.srt'
    with open(sample_path, 'w', encoding='utf-8') as f:
        f.write(sample_srt)
    
    print("=" * 60)
    print("🧪 字幕翻译功能测试")
    print("=" * 60)
    
    print("\n📄 原始英文字幕:")
    print(sample_srt)
    
    # 翻译
    translator = SubtitleTranslator()
    output_path = translator.translate_file(sample_path)
    
    print("\n📄 生成的中英双语字幕:")
    with open(output_path, 'r', encoding='utf-8') as f:
        print(f.read())


if __name__ == '__main__':
    demo_translation()
