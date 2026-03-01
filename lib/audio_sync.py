#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音频驱动的字幕自动对齐
通过分析视频音轨和字幕时间，自动计算最佳同步参数
"""

import os
import subprocess
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class AudioSegment:
    """音频片段"""
    start_time: float
    end_time: float
    energy: float  # 能量/音量
    is_speech: bool


@dataclass
class SubtitleSegment:
    """字幕片段"""
    start_time: float
    end_time: float
    text: str
    has_dialogue: bool  # 是否包含对话（非音效）


class AudioSubtitleSync:
    """音频-字幕同步器"""
    
    def __init__(self):
        self.has_ffmpeg = self._check_ffmpeg()
    
    def _check_ffmpeg(self) -> bool:
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except:
            return False
    
    def extract_audio_profile(self, video_path: str, sample_rate: int = 100) -> List[AudioSegment]:
        """
        提取音频特征轮廓
        
        Args:
            video_path: 视频路径
            sample_rate: 每秒采样点数（如100=每10ms一个点）
        
        Returns:
            音频片段列表
        """
        print("🎵 分析视频音轨...")
        
        # 提取音频为原始PCM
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
        
        # 读取音频数据
        import wave
        with wave.open(temp_wav, 'rb') as wav:
            n_channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            framerate = wav.getframerate()
            n_frames = wav.getnframes()
            
            # 读取所有帧
            raw_data = wav.readframes(n_frames)
            audio_data = np.frombuffer(raw_data, dtype=np.int16)
        
        # 清理临时文件
        os.remove(temp_wav)
        
        # 计算能量轮廓
        window_size = int(framerate / sample_rate)  # 每100ms一个窗口
        segments = []
        
        for i in range(0, len(audio_data), window_size):
            window = audio_data[i:i+window_size]
            if len(window) == 0:
                continue
            
            # 计算 RMS 能量
            energy = np.sqrt(np.mean(window.astype(np.float32) ** 2))
            
            # 简单的语音检测阈值
            is_speech = energy > 500  # 阈值可调
            
            start_time = i / framerate
            end_time = (i + len(window)) / framerate
            
            segments.append(AudioSegment(start_time, end_time, energy, is_speech))
        
        print(f"   ✅ 分析了 {len(segments)} 个音频片段")
        return segments
    
    def parse_subtitle_profile(self, srt_path: str) -> List[SubtitleSegment]:
        """解析字幕时间轮廓"""
        print("📖 解析字幕...")
        
        import re
        
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        segments = []
        blocks = re.split(r'\n\s*\n', content.strip())
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) >= 3:
                timecode = lines[1]
                text = '\n'.join(lines[2:])
                
                # 解析时间码
                match = re.match(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})', timecode)
                if match:
                    h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, match.groups())
                    start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
                    end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
                    
                    # 判断是否是对话（非音效）
                    has_dialogue = not bool(re.match(r'^\s*[\[\(\<].*[\]\)\>]\s*$', text))
                    
                    segments.append(SubtitleSegment(start, end, text, has_dialogue))
        
        print(f"   ✅ 解析了 {len(segments)} 条字幕")
        return segments
    
    def find_best_offset(self, audio_segments: List[AudioSegment], 
                         subtitle_segments: List[SubtitleSegment],
                         search_range: Tuple[float, float] = (-30, 30),
                         step: float = 0.5) -> Tuple[float, float]:
        """
        寻找最佳时间偏移
        
        策略：对比语音活动区域和字幕对话区域的重叠度
        
        Args:
            audio_segments: 音频特征
            subtitle_segments: 字幕特征
            search_range: 搜索范围（秒）
            step: 搜索步长（秒）
        
        Returns:
            (最佳偏移量, 匹配分数)
        """
        print(f"🔍 搜索最佳同步点...")
        print(f"   范围: {search_range[0]}s ~ {search_range[1]}s")
        print(f"   步长: {step}s")
        
        # 创建音频语音活动图
        audio_duration = max(seg.end_time for seg in audio_segments)
        audio_vad = np.zeros(int(audio_duration * 10))  # 100ms分辨率
        
        for seg in audio_segments:
            if seg.is_speech:
                start_idx = int(seg.start_time * 10)
                end_idx = int(seg.end_time * 10)
                audio_vad[start_idx:end_idx] = 1
        
        # 创建字幕对话活动图
        sub_duration = max(seg.end_time for seg in subtitle_segments)
        sub_vad = np.zeros(int(sub_duration * 10))
        
        for seg in subtitle_segments:
            if seg.has_dialogue:
                start_idx = int(seg.start_time * 10)
                end_idx = int(seg.end_time * 10)
                sub_vad[start_idx:end_idx] = 1
        
        # 搜索最佳偏移
        best_offset = 0
        best_score = -1
        
        offset = search_range[0]
        while offset <= search_range[1]:
            score = self._calculate_overlap_score(audio_vad, sub_vad, offset)
            
            if score > best_score:
                best_score = score
                best_offset = offset
            
            offset += step
        
        print(f"   ✅ 最佳偏移: {best_offset:.2f}s (匹配度: {best_score:.2%})")
        return best_offset, best_score
    
    def _calculate_overlap_score(self, audio_vad: np.ndarray, sub_vad: np.ndarray, offset: float) -> float:
        """计算重叠匹配分数"""
        offset_idx = int(offset * 10)
        
        # 对齐两个数组
        if offset_idx >= 0:
            aligned_audio = audio_vad[offset_idx:]
            aligned_sub = sub_vad[:len(aligned_audio)]
        else:
            aligned_sub = sub_vad[-offset_idx:]
            aligned_audio = audio_vad[:len(aligned_sub)]
        
        min_len = min(len(aligned_audio), len(aligned_sub))
        if min_len == 0:
            return 0
        
        aligned_audio = aligned_audio[:min_len]
        aligned_sub = aligned_sub[:min_len]
        
        # 计算匹配度：语音和字幕同时出现的比例
        both_active = np.sum((aligned_audio == 1) & (aligned_sub == 1))
        either_active = np.sum((aligned_audio == 1) | (aligned_sub == 1))
        
        if either_active == 0:
            return 0
        
        return both_active / either_active
    
    def auto_sync(self, video_path: str, subtitle_path: str, output_path: str = None) -> Optional[str]:
        """
        自动同步字幕
        
        完整流程：
        1. 分析视频音轨
        2. 解析字幕时间
        3. 计算最佳偏移
        4. 应用偏移并保存
        """
        print("=" * 70)
        print("🎬 音频驱动字幕自动对齐")
        print("=" * 70)
        
        # 1. 提取音频特征
        audio_segments = self.extract_audio_profile(video_path)
        if not audio_segments:
            return None
        
        # 2. 解析字幕
        subtitle_segments = self.parse_subtitle_profile(subtitle_path)
        if not subtitle_segments:
            return None
        
        # 3. 寻找最佳偏移
        offset, score = self.find_best_offset(audio_segments, subtitle_segments)
        
        if score < 0.3:
            print(f"⚠️ 匹配度较低 ({score:.2%})，建议手动检查")
        
        # 4. 应用偏移
        print(f"\n⏱️ 应用偏移: {offset:.2f}s")
        
        from subtitle_sync import SubtitleSync
        sync = SubtitleSync()
        sync.load_srt(subtitle_path)
        sync.shift_all(int(offset * 1000))
        
        # 5. 保存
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
    """测试"""
    sync = AudioSubtitleSync()
    
    print("📋 依赖检查:")
    print(f"   FFmpeg: {'✅' if sync.has_ffmpeg else '❌'}")
    
    if sync.has_ffmpeg:
        print("\n✅ 可以使用音频同步功能")
        print("\n使用方法:")
        print("   sync = AudioSubtitleSync()")
        print("   sync.auto_sync('video.mkv', 'subtitle.srt')")


if __name__ == '__main__':
    main()
