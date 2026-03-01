#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕时间轴对齐工具
解决字幕和视频不同步的问题
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class SubtitleEntry:
    """字幕条目"""
    index: int
    start_time: float  # 秒
    end_time: float    # 秒
    text: str
    
    def shift_time(self, offset_ms: int):
        """平移时间轴（毫秒）"""
        offset_sec = offset_ms / 1000.0
        self.start_time += offset_sec
        self.end_time += offset_sec
        # 确保不为负
        if self.start_time < 0:
            self.start_time = 0
        if self.end_time < 0:
            self.end_time = 0
    
    def scale_time(self, ratio: float):
        """缩放时间轴（用于帧率转换）"""
        self.start_time *= ratio
        self.end_time *= ratio
    
    def to_srt_format(self) -> str:
        """转换为 SRT 格式"""
        start = self._format_time(self.start_time)
        end = self._format_time(self.end_time)
        return f"{self.index}\n{start} --> {end}\n{self.text}\n"
    
    def _format_time(self, seconds: float) -> str:
        """格式化为 SRT 时间码"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


class SubtitleSync:
    """字幕同步工具"""
    
    def __init__(self):
        self.entries: List[SubtitleEntry] = []
    
    def load_srt(self, srt_path: str):
        """加载 SRT 文件"""
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        self.entries = self._parse_srt(content)
        print(f"📖 已加载: {len(self.entries)} 条字幕")
    
    def _parse_srt(self, content: str) -> List[SubtitleEntry]:
        """解析 SRT 内容"""
        entries = []
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) >= 3:
                try:
                    index = int(lines[0])
                    timecode = lines[1]
                    text = '\n'.join(lines[2:])
                    
                    # 解析时间码
                    start, end = self._parse_timecode(timecode)
                    
                    entries.append(SubtitleEntry(index, start, end, text))
                except:
                    continue
        
        return entries
    
    def _parse_timecode(self, timecode: str) -> Tuple[float, float]:
        """解析时间码字符串"""
        # 格式: 00:01:23,456 --> 00:01:26,789
        match = re.match(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})', timecode)
        if match:
            h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, match.groups())
            start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
            end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
            return start, end
        return 0, 0
    
    def shift_all(self, offset_ms: int):
        """
        整体平移时间轴
        
        Args:
            offset_ms: 偏移量（毫秒），正数延后，负数提前
        """
        direction = "延后" if offset_ms > 0 else "提前"
        print(f"⏱️ 整体平移: {abs(offset_ms)}ms ({direction})")
        
        for entry in self.entries:
            entry.shift_time(offset_ms)
        
        print(f"   ✅ 已调整 {len(self.entries)} 条字幕")
    
    def align_by_two_points(self, sub_time1: float, video_time1: float, 
                            sub_time2: float, video_time2: float):
        """
        通过两个对齐点精确同步
        
        适用于：字幕整体偏移 + 速度差异（如帧率不同）
        
        Args:
            sub_time1: 字幕中第一个对齐点的时间（秒）
            video_time1: 视频中对应的实际时间（秒）
            sub_time2: 字幕中第二个对齐点的时间（秒）
            video_time2: 视频中对应的实际时间（秒）
        """
        print(f"🔧 双点对齐:")
        print(f"   点1: 字幕 {sub_time1:.3f}s → 视频 {video_time1:.3f}s")
        print(f"   点2: 字幕 {sub_time2:.3f}s → 视频 {video_time2:.3f}s")
        
        # 计算缩放比例
        sub_duration = sub_time2 - sub_time1
        video_duration = video_time2 - video_time1
        
        if sub_duration <= 0 or video_duration <= 0:
            print("   ❌ 时间点无效")
            return
        
        ratio = video_duration / sub_duration
        print(f"   时间轴缩放比例: {ratio:.4f}")
        
        # 先缩放
        for entry in self.entries:
            # 相对于第一个点的缩放
            relative_start = entry.start_time - sub_time1
            relative_end = entry.end_time - sub_time1
            
            entry.start_time = video_time1 + relative_start * ratio
            entry.end_time = video_time1 + relative_end * ratio
        
        print(f"   ✅ 已调整 {len(self.entries)} 条字幕")
    
    def save_srt(self, output_path: str):
        """保存为 SRT 文件"""
        # 重新编号
        for i, entry in enumerate(self.entries, 1):
            entry.index = i
        
        with open(output_path, 'w', encoding='utf-8') as f:
            for entry in self.entries:
                f.write(entry.to_srt_format())
                f.write('\n')
        
        print(f"💾 已保存: {output_path}")
    
    def interactive_sync(self):
        """交互式同步调整"""
        print("=" * 60)
        print("⏱️ 字幕时间轴对齐工具")
        print("=" * 60)
        
        while True:
            print("\n选项:")
            print("1. 整体平移（如：延后 2.5 秒）")
            print("2. 双点对齐（精确同步）")
            print("3. 预览前10条")
            print("4. 保存并退出")
            print("0. 放弃修改")
            
            choice = input("\n请选择: ").strip()
            
            if choice == '1':
                offset = input("输入偏移量（毫秒，正数延后/负数提前）: ").strip()
                try:
                    self.shift_all(int(offset))
                except ValueError:
                    print("❌ 请输入数字")
            
            elif choice == '2':
                print("\n输入两个对齐点:")
                try:
                    sub1 = float(input("字幕时间点1 (秒): "))
                    video1 = float(input("视频对应时间1 (秒): "))
                    sub2 = float(input("字幕时间点2 (秒): "))
                    video2 = float(input("视频对应时间2 (秒): "))
                    self.align_by_two_points(sub1, video1, sub2, video2)
                except ValueError:
                    print("❌ 请输入有效数字")
            
            elif choice == '3':
                print("\n📝 前10条字幕:")
                for entry in self.entries[:10]:
                    print(f"   [{entry.index}] {entry._format_time(entry.start_time)} - {entry.text[:40]}...")
            
            elif choice == '4':
                return True
            
            elif choice == '0':
                return False


def main():
    """测试"""
    # 创建一个示例字幕
    sample_srt = """1
00:00:01,000 --> 00:00:04,000
Hello world!

2
00:00:05,000 --> 00:00:08,000
This is a test.

3
00:00:10,000 --> 00:00:13,000
Third line here.
"""
    
    sample_path = '/tmp/test_sync.srt'
    with open(sample_path, 'w', encoding='utf-8') as f:
        f.write(sample_srt)
    
    print("=" * 60)
    print("🧪 字幕同步测试")
    print("=" * 60)
    
    sync = SubtitleSync()
    sync.load_srt(sample_path)
    
    print("\n原始字幕:")
    for entry in sync.entries:
        print(f"   [{entry.index}] {entry._format_time(entry.start_time)} - {entry.text}")
    
    # 测试平移
    print("\n⏱️ 测试平移 +2.5秒:")
    sync.shift_all(2500)
    for entry in sync.entries:
        print(f"   [{entry.index}] {entry._format_time(entry.start_time)} - {entry.text}")
    
    # 保存
    output_path = '/tmp/test_sync_adjusted.srt'
    sync.save_srt(output_path)
    
    print(f"\n✅ 已保存到: {output_path}")


if __name__ == '__main__':
    main()
