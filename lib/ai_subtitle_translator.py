#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 字幕翻译器
使用 AI 直接翻译英文字幕为中英双语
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


class AISubtitleTranslator:
    """AI 字幕翻译器"""
    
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
                index = lines[0]
                timecode = lines[1]
                text = '\n'.join(lines[2:])
                entries.append(SubtitleEntry(index, timecode, text))
        
        return entries
    
    def should_translate(self, text: str) -> bool:
        """判断是否需要翻译"""
        # 跳过纯音效/音乐标记
        if re.match(r'^\s*[\[\(\<].*[\]\)\>]\s*$', text):
            return False
        # 跳过多行都是标记的
        lines = text.split('\n')
        if all(re.match(r'^\s*[\[\(\<].*[\]\)\>]\s*$', line) for line in lines):
            return False
        return True
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        批量翻译文本
        
        这是由主程序调用的接口，实际使用 AI 翻译
        """
        # 占位符 - 主程序会重写这个方法
        return [f"[翻译:{t[:20]}...]" for t in texts]
    
    def translate_entries(self, entries: List[SubtitleEntry], progress_callback=None) -> List[SubtitleEntry]:
        """翻译所有条目"""
        print("🔄 准备翻译字幕...")
        
        # 收集需要翻译的文本
        to_translate = []
        indices = []
        
        for i, entry in enumerate(entries):
            if self.should_translate(entry.text):
                to_translate.append(entry.text)
                indices.append(i)
        
        print(f"   共 {len(entries)} 条字幕，需翻译 {len(to_translate)} 条")
        
        if not to_translate:
            return entries
        
        # 批量翻译（每10条一批，避免太长）
        batch_size = 10
        translated_count = 0
        
        for batch_start in range(0, len(to_translate), batch_size):
            batch_end = min(batch_start + batch_size, len(to_translate))
            batch_texts = to_translate[batch_start:batch_end]
            batch_indices = indices[batch_start:batch_end]
            
            # 调用翻译
            translations = self.translate_batch(batch_texts)
            
            # 回填结果
            for idx, translation in zip(batch_indices, translations):
                entries[idx].translated = translation
            
            translated_count += len(batch_texts)
            if progress_callback:
                progress_callback(translated_count, len(to_translate))
        
        print(f"✅ 翻译完成")
        return entries
    
    def create_bilingual_srt(self, entries: List[SubtitleEntry]) -> str:
        """生成中英双语 SRT"""
        output_blocks = []
        
        for entry in entries:
            block = f"{entry.index}\n{entry.timecode}\n{entry.get_bilingual_text()}"
            output_blocks.append(block)
        
        return '\n\n'.join(output_blocks)
    
    def translate_file(self, input_path: str, output_path: str = None, 
                       translator_func=None) -> str:
        """
        翻译字幕文件
        
        Args:
            input_path: 输入的英文字幕文件路径
            output_path: 输出的双语字幕文件路径（可选）
            translator_func: 外部翻译函数，接收英文列表返回中文列表
        
        Returns:
            输出文件路径
        """
        input_file = Path(input_path)
        
        if not output_path:
            stem = input_file.stem
            output_path = str(input_file.parent / f"{stem}.bilingual.srt")
        
        print(f"📖 读取字幕: {input_path}")
        
        # 读取文件
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 解析
        entries = self.parse_srt(content)
        print(f"   共 {len(entries)} 条字幕")
        
        # 如果有外部翻译函数，使用它
        if translator_func:
            self.translate_batch = translator_func
        
        # 翻译
        def show_progress(current, total):
            print(f"   进度: {current}/{total}")
        
        entries = self.translate_entries(entries, show_progress)
        
        # 生成双语字幕
        bilingual_content = self.create_bilingual_srt(entries)
        
        # 保存
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(bilingual_content)
        
        print(f"✅ 双语字幕已保存: {output_path}")
        return output_path


# 示例翻译函数（实际由主程序提供）
def example_ai_translate(texts: List[str]) -> List[str]:
    """示例 AI 翻译函数"""
    results = []
    for text in texts:
        # 这里应该调用实际的 AI 翻译
        # 现在用简单规则演示
        if "hello" in text.lower():
            results.append("你好")
        elif "thank" in text.lower():
            results.append("谢谢")
        elif "love" in text.lower():
            results.append("我爱你")
        else:
            results.append(f"[翻译:{text[:15]}...]")
    return results


if __name__ == '__main__':
    # 测试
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
    
    sample_path = '/tmp/test_english.srt'
    with open(sample_path, 'w', encoding='utf-8') as f:
        f.write(sample_srt)
    
    print("=" * 60)
    print("🧪 AI 字幕翻译测试")
    print("=" * 60)
    
    translator = AISubtitleTranslator()
    output = translator.translate_file(sample_path, translator_func=example_ai_translate)
    
    print("\n📄 生成的双语字幕:")
    with open(output, 'r', encoding='utf-8') as f:
        print(f.read())
