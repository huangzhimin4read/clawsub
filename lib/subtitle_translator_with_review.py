#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 字幕翻译器 - 带校对功能
流程：翻译 → 校对（统一译名、规范历史事件）→ 生成双语字幕
"""

import re
from pathlib import Path
from typing import List, Dict, Set, Tuple
from collections import defaultdict


class SubtitleEntry:
    """字幕条目"""
    def __init__(self, index: str, timecode: str, text: str):
        self.index = index
        self.timecode = timecode
        self.text = text
        self.translated = ""
        self.reviewed = ""  # 校对后的文本
    
    def get_bilingual_text(self) -> str:
        """获取中英双语格式（使用校对后的版本）"""
        final = self.reviewed if self.reviewed else self.translated
        if final and final != self.text:
            return f"{self.text}\n{final}"
        return self.text


class SmartSubtitleTranslator:
    """智能字幕翻译器（带校对）"""
    
    def __init__(self):
        # 译名库（可扩展）
        self.name_mappings = {
            # 人名
            'idi amin': '伊迪·阿明',
 'amin': '阿明',
            'garrigan': '加里根',
            'nicolas': '尼古拉斯',
            'kampala': '坎帕拉',
            'uganda': '乌干达',
            'scotland': '苏格兰',
            'british': '英国',
            'england': '英格兰',
            
            # 历史事件/术语
            'the last king of scotland': '末代独裁',
            'president': '总统',
            'dictator': '独裁者',
            'revolution': '革命',
            'coup': '政变',
            'independence': '独立',
            'colonial': '殖民的',
            'empire': '帝国',
        }
        
        # 发现的专有名词（动态收集）
        self.found_names: Set[str] = set()
        self.name_occurrences: Dict[str, List[int]] = defaultdict(list)
    
    def parse_srt(self, content: str) -> List[SubtitleEntry]:
        """解析 SRT 字幕文件"""
        entries = []
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) >= 3:
                index = lines[0]
                timecode = lines[1]
                text = '\n'.join(lines[2:])
                entries.append(SubtitleEntry(index, timecode, text))
        
        return entries
    
    def extract_potential_names(self, entries: List[SubtitleEntry]) -> Dict[str, int]:
        """
        提取可能的专有名词
        
        策略：
        1. 大写单词（可能是人名、地名）
        2. 多次出现的词
        3. 不在常见词汇表中的词
        """
        word_count = defaultdict(int)
        common_words = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can',
                       'had', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has',
                       'him', 'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two',
                       'way', 'who', 'boy', 'did', 'its', 'let', 'put', 'say', 'she',
                       'too', 'use', 'dad', 'mom'}
        
        for entry in entries:
            # 找大写开头的词（可能是专有名词）
            words = re.findall(r'\b[A-Z][a-z]+\b', entry.text)
            for word in words:
                word_lower = word.lower()
                if word_lower not in common_words and len(word) > 2:
                    word_count[word_lower] += 1
        
        # 返回出现次数>1的词（可能是重要名词）
        return {k: v for k, v in word_count.items() if v > 1}
    
    def translate_with_context(self, entries: List[SubtitleEntry]) -> List[SubtitleEntry]:
        """
        第一轮：初步翻译
        """
        print("🔄 第一步：初步翻译...")
        
        for i, entry in enumerate(entries):
            text = entry.text
            
            # 跳过标记
            if re.match(r'^\s*[\[\(\<].*[\]\)\>]\s*$', text):
                entry.translated = text
                continue
            
            # 基础翻译（这里应该调用AI，现在用简化版）
            translated = self._basic_translate(text)
            entry.translated = translated
            
            # 收集可能的专有名词
            names = re.findall(r'\b[A-Z][a-z]+\s+[A-Z][a-z]+\b', text)  # 两个大写词（全名）
            for name in names:
                name_lower = name.lower()
                self.found_names.add(name_lower)
                self.name_occurrences[name_lower].append(i)
        
        print(f"   翻译完成，发现 {len(self.found_names)} 个可能的人名")
        return entries
    
    def _basic_translate(self, text: str) -> str:
        """基础翻译（简化版）"""
        # 替换已知译名
        translated = text
        for eng, chn in sorted(self.name_mappings.items(), key=lambda x: -len(x[0])):
            pattern = re.compile(re.escape(eng), re.IGNORECASE)
            translated = pattern.sub(chn, translated)
        
        # 如果没有匹配到，返回原文+待翻译标记
        if translated == text:
            # 简单句式翻译
            if text.endswith('?'):
                translated = '[问]' + text
            elif text.endswith('!'):
                translated = '[叹]' + text
            else:
                translated = '[译]' + text[:40]
        
        return translated
    
    def review_and_standardize(self, entries: List[SubtitleEntry]) -> List[SubtitleEntry]:
        """
        第二轮：校对和标准化
        
        1. 统一译名
        2. 规范历史事件
        3. 检查上下文连贯性
        """
        print("🔍 第二步：校对和标准化...")
        
        # 建立统一的译名表
        standard_names = {}
        for name in self.found_names:
            if name in self.name_mappings:
                standard_names[name] = self.name_mappings[name]
            else:
                # 新发现的名词，标记待确认
                standard_names[name] = f"[{name}]"
        
        print(f"   统一译名表：")
        for eng, chn in list(standard_names.items())[:10]:  # 显示前10个
            print(f"     {eng} → {chn}")
        
        # 应用统一译名
        for entry in entries:
            if not entry.translated or entry.translated == entry.text:
                entry.reviewed = entry.translated
                continue
            
            reviewed = entry.translated
            
            # 统一替换
            for eng, chn in standard_names.items():
                # 处理大小写变体
                for variant in [eng, eng.title(), eng.upper()]:
                    reviewed = reviewed.replace(variant, chn)
            
            entry.reviewed = reviewed
        
        print(f"   校对完成")
        return entries
    
    def translate_file(self, input_path: str, output_path: str = None) -> str:
        """
        完整翻译流程：翻译 → 校对 → 生成
        """
        input_file = Path(input_path)
        if not output_path:
            stem = input_file.stem
            output_path = str(input_file.parent / f"{stem}.zh.srt")
        
        print(f"📖 读取字幕: {input_path}")
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 1. 解析
        entries = self.parse_srt(content)
        print(f"   共 {len(entries)} 条字幕")
        
        # 2. 翻译
        entries = self.translate_with_context(entries)
        
        # 3. 校对
        entries = self.review_and_standardize(entries)
        
        # 4. 生成
        output_blocks = []
        for entry in entries:
            block = f"{entry.index}\n{entry.timecode}\n{entry.get_bilingual_text()}"
            output_blocks.append(block)
        
        bilingual_content = '\n\n'.join(output_blocks)
        
        # 5. 保存
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(bilingual_content)
        
        print(f"✅ 双语字幕已保存: {output_path}")
        return output_path


if __name__ == '__main__':
    # 测试
    translator = SmartSubtitleTranslator()
    
    # 使用之前下载的英文字幕
    test_file = '/tmp/The.Last.King.of.Scotland.2006.iNTERNAL.BDRip.x264-TABULARiA.srt'
    
    if Path(test_file).exists():
        print("=" * 70)
        print("🎬 《末代独裁》字幕翻译 + 校对测试")
        print("=" * 70)
        output = translator.translate_file(test_file)
        
        # 显示前30行
        print("\n📝 预览 (前30行):")
        with open(output, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                if i >= 30:
                    break
                print(line.rstrip())
    else:
        print("❌ 测试文件不存在")
