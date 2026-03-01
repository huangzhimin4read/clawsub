#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音频驱动的字幕自动对齐（简化版，无numpy依赖）
通过分析视频音轨和字幕时间，自动计算最佳同步参数
"""

import os
import re
import subprocess
import wave
import math
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class AudioSegment:
    """音频片段"""
    start_time: float
    end_time: float
    energy: float
    is_speech: bool


@dataclass 
class SubtitleSegment:
    """字幕片段"""
    start_time: float
    end_time: float
    text: str
    has_dialogue: bool


class SimpleAudioSync:
    """简化的音频-字幕同步器"""
    
    def __init__(self):
        self.has_ffmpeg = self._check_ffmpeg()
    
    def _check_ffmpeg(self) -> bool:
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except:
            return False
    
    def extract_audio_energy(self, video_path: str) -> List[AudioSegment]:
        """提取音频能量特征"""
        print("🎵 分析视频音轨...")
        
        temp_wav = '/tmp/sync_analysis.wav'
        cmd = [
            'ffmpeg', '-i', video_path,
            '-vn', '-ar', '16000', '-ac', '1',
            '-c:a', 'pcm_s16le', '-y', temp_wav
        ]
        
        try:
            subprocess.run(cmd, capture_output=True, check=True)
        except:
            print("   ❌ 音频提取失败")
            return []
        
        # 读取音频
        with wave.open(temp_wav, 'rb') as wav:
            framerate = wav.getframerate()
            n_frames = wav.getnframes()
            raw_data = wav.readframes(n_frames)
            
            # 转换为整数数组
            audio_data = []
            for i in range(0, len(raw_data), 2):
                value = int.from_bytes(raw_data[i:i+2], byteorder='little', signed=True)
                audio_data.append(value)
        
        os.remove(temp_wav)
        
        # 计算能量轮廓（每100ms一个窗口）
        window_size = int(framerate * 0.1)  # 100ms
        segments = []
        
        for i in range(0, len(audio_data), window_size):
            window = audio_data[i:i+window_size]
            if not window:
                continue
            
            # 计算 RMS 能量
            sum_squares = sum(x * x for x in window)
            energy = math.sqrt(sum_squares / len(window))
            
            # 语音检测阈值
            is_speech = energy > 500
            
            start_time = i / framerate
            end_time = (i + len(window)) / framerate
            
            segments.append(AudioSegment(start_time, end_time, energy, is_speech))
        
        print(f"   ✅ 分析了 {len(segments)} 个音频片段")
        return segments
    
    def parse_subtitle(self, srt_path: str) -> List[SubtitleSegment]:
        """解析字幕"""
        print("📖 解析字幕...")
        
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        segments = []
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) >= 3:
                timecode = lines[1]
                text = '\n'.join(lines[2:])
                
                match = re.match(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})', timecode)
                if match:
                    h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, match.groups())
                    start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
                    end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
                    
                    has_dialogue = not bool(re.match(r'^\s*[\[\(\<].*[\]\)\>]\s*$', text))
                    segments.append(SubtitleSegment(start, end, text, has_dialogue))
        
        print(f"   ✅ 解析了 {len(segments)} 条字幕")
        return segments
    
    def find_best_offset(self, audio_segments: List[AudioSegment], 
                         subtitle_segments: List[SubtitleSegment]) -> Tuple[float, float]:
        """寻找最佳偏移"""
        print(f"🔍 搜索最佳同步点...")
        
        # 创建简单的活动图（100ms分辨率）
        max_time = max(
            max((s.end_time for s in audio_segments), default=0),
            max((s.end_time for s in subtitle_segments), default=0)
        )
        
        resolution = 100  # 100ms
        length = int(max_time * 10) + 100
        
        # 音频语音活动
        audio_vad = [0] * length
        for seg in audio_segments:
            if seg.is_speech:
                start_idx = int(seg.start_time * 10)
                end_idx = int(seg.end_time * 10)
                for i in range(start_idx, min(end_idx, length)):
                    audio_vad[i] = 1
        
        # 字幕对话活动
        sub_vad = [0] * length
        for seg in subtitle_segments:
            if seg.has_dialogue:
                start_idx = int(seg.start_time * 10)
                end_idx = int(seg.end_time * 10)
                for i in range(start_idx, min(end_idx, length)):
                    sub_vad[i] = 1
        
        # 搜索最佳偏移
        best_offset = 0
        best_score = -1
        
        for offset_sec in range(-30, 31):  # -30s to +30s
            offset_idx = offset_sec * 10
            score = self._calculate_match(audio_vad, sub_vad, offset_idx)
            
            if score > best_score:
                best_score = score
                best_offset = offset_sec
        
        # 精细化搜索（0.5s步长）
        fine_start = best_offset - 0.5
        fine_end = best_offset + 0.5
        
        for offset_sec in [fine_start + i * 0.1 for i in range(11)]:
            offset_idx = int(offset_sec * 10)
            score = self._calculate_match(audio_vad, sub_vad, offset_idx)
            
            if score > best_score:
                best_score = score
                best_offset = offset_sec
        
        print(f"   ✅ 最佳偏移: {best_offset:.2f}s (匹配度: {best_score:.2%})")
        return best_offset, best_score
    
    def _calculate_match(self, audio_vad: List[int], sub_vad: List[int], offset_idx: int) -> float:
        """计算匹配分数"""
        if offset_idx >= 0:
            aligned_audio = audio_vad[offset_idx:]
            aligned_sub = sub_vad[:len(aligned_audio)]
        else:
            aligned_sub = sub_vad[-offset_idx:]
            aligned_audio = audio_vad[:len(aligned_sub)]
        
        min_len = min(len(aligned_audio), len(aligned_sub))
        if min_len == 0:
            return 0
        
        both_active = sum(1 for i in range(min_len) if aligned_audio[i] == 1 and aligned_sub[i] == 1)
        either_active = sum(1 for i in range(min_len) if aligned_audio[i] == 1 or aligned_sub[i] == 1)
        
        if either_active == 0:
            return 0
        
        return both_active / either_active
    
    def auto_sync(self, video_path: str, subtitle_path: str, output_path: str = None) -> Optional[str]:
        """自动同步字幕"""
        print("=" * 70)
        print("🎬 音频驱动字幕自动对齐")
        print("=" * 70)
        
        # 分析音轨
        audio_segments = self.extract_audio_energy(video_path)
        if not audio_segments:
            return None
        
        # 解析字幕
        subtitle_segments = self.parse_subtitle(subtitle_path)
        if not subtitle_segments:
            return None
        
        # 找最佳偏移
        offset, score = self.find_best_offset(audio_segments, subtitle_segments)
        
        if score < 0.3:
            print(f"⚠️ 匹配度较低 ({score:.2%})，建议手动检查")
        
        # 应用偏移
        print(f"\n⏱️ 应用偏移: {offset:.2f}s")
        
        from subtitle_sync import SubtitleSync
        sync = SubtitleSync()
        sync.load_srt(subtitle_path)
        sync.shift_all(int(offset * 1000))
        
        # 保存
        if not output_path:
            stem = Path(subtitle_path).stem
            output_path = str(Path(subtitle_path).parent / f"{stem}.synced.srt")
        
        sync.save_srt(output_path)
        
        print("=" * 70)
        print(f"✅ 同步完成!")
        print(f"📁 已保存: {output_path}")
        print("=" * 70)
        
        return output_path


def main():
    sync = SimpleAudioSync()
    
    print("📋 依赖检查:")
    print(f"   FFmpeg: {'✅' if sync.has_ffmpeg else '❌'}")
    
    if sync.has_ffmpeg:
        print("\n✅ 可以使用音频同步功能")


if __name__ == '__main__':
    main()
