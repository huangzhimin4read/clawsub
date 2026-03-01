#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动字幕生成器
当找不到任何字幕时，从视频中提取音频 → 语音识别 → AI翻译 → 生成字幕
"""

import os
import re
import json
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SubtitleSegment:
    """字幕片段"""
    start_time: float  # 开始时间（秒）
    end_time: float    # 结束时间（秒）
    original_text: str # 原文
    translated_text: str = ""  # 译文
    
    def to_srt_format(self, index: int) -> str:
        """转换为 SRT 格式"""
        start = self._format_time(self.start_time)
        end = self._format_time(self.end_time)
        
        if self.translated_text:
            text = f"{self.original_text}\n{self.translated_text}"
        else:
            text = self.original_text
        
        return f"{index}\n{start} --> {end}\n{text}\n"
    
    def _format_time(self, seconds: float) -> str:
        """格式化为 SRT 时间码"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


class AutoSubtitleGenerator:
    """自动字幕生成器"""
    
    def __init__(self, output_dir: str = './generated_subtitles'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # 检查依赖
        self.has_ffmpeg = self._check_ffmpeg()
        self.has_whisper = self._check_whisper()
    
    def _check_ffmpeg(self) -> bool:
        """检查是否安装了 ffmpeg"""
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    def _check_whisper(self) -> bool:
        """检查是否安装了 whisper（支持 whisper.cpp）"""
        # 检查 whisper.cpp
        whisper_cpp = Path.home() / '.local/src/whisper.cpp/build/bin/whisper-cli'
        if whisper_cpp.exists():
            return True
        
        # 检查 openai-whisper Python 包
        try:
            import whisper
            return True
        except ImportError:
            pass
        
        # 检查命令行工具
        try:
            subprocess.run(['whisper', '--help'], capture_output=True, check=True)
            return True
        except:
            pass
        
        return False
    
    def extract_audio(self, video_path: str, output_wav: str = None) -> Optional[str]:
        """
        从视频中提取音频
        
        Args:
            video_path: 视频文件路径
            output_wav: 输出音频路径（可选）
        
        Returns:
            音频文件路径
        """
        if not self.has_ffmpeg:
            print("❌ 未安装 ffmpeg，无法提取音频")
            return None
        
        if not output_wav:
            video_name = Path(video_path).stem
            output_wav = str(self.output_dir / f"{video_name}.wav")
        
        print(f"🎵 提取音频...")
        print(f"   视频: {video_path}")
        
        try:
            # 提取音频为 WAV 格式（16kHz，单声道，适合语音识别）
            cmd = [
                'ffmpeg', '-i', video_path,
                '-vn',  # 不处理视频
                '-acodec', 'pcm_s16le',  # PCM 16位编码
                '-ar', '16000',  # 采样率 16kHz
                '-ac', '1',  # 单声道
                '-y',  # 覆盖已存在文件
                output_wav
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"   ✅ 音频已保存: {output_wav}")
                return output_wav
            else:
                print(f"   ❌ 提取失败: {result.stderr[:200]}")
                return None
                
        except Exception as e:
            print(f"   ❌ 错误: {e}")
            return None
    
    def transcribe_audio(self, audio_path: str, model_size: str = 'base') -> List[SubtitleSegment]:
        """
        使用 Whisper 识别音频
        优先使用 whisper.cpp，其次使用 openai-whisper
        """
        # 优先尝试 whisper.cpp
        whisper_cpp = Path.home() / '.local/src/whisper.cpp/build/bin/whisper-cli'
        if whisper_cpp.exists():
            return self._transcribe_with_cpp(audio_path, model_size)
        
        # 尝试 openai-whisper Python 包
        try:
            import whisper
            return self._transcribe_with_python(audio_path, model_size)
        except ImportError:
            pass
        
        print("❌ 未找到可用的 Whisper")
        print("   已安装的版本: whisper.cpp (C++)")
        print("   但可能缺少模型文件")
        return []
    
    def _transcribe_with_cpp(self, audio_path: str, model_size: str) -> List[SubtitleSegment]:
        """使用 whisper.cpp 识别"""
        print(f"🎯 语音识别 (使用 whisper.cpp {model_size} 模型)...")
        
        whisper_cpp = Path.home() / '.local/src/whisper.cpp/build/bin/whisper-cli'
        model_path = Path.home() / f'.local/src/whisper.cpp/models/ggml-{model_size}.bin'
        
        if not model_path.exists():
            print(f"   ⚠️ 模型文件不存在: {model_path}")
            print(f"   请下载模型: make download-ggml-model-{model_size}")
            return []
        
        output_json = str(Path(audio_path).with_suffix('.json'))
        
        try:
            cmd = [
                str(whisper_cpp),
                '-m', str(model_path),
                '-f', audio_path,
                '-oj',  # 输出 JSON
                '--language', 'en',
                '--output-file', str(Path(audio_path).with_suffix(''))
            ]
            
            print(f"   识别中...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            
            if result.returncode != 0:
                print(f"   ❌ 识别失败: {result.stderr[:200]}")
                return []
            
            # 读取 JSON 结果
            with open(output_json, 'r') as f:
                data = json.load(f)
            
            # 转换为字幕片段
            segments = []
            for seg in data.get('transcription', []):
                subtitle_seg = SubtitleSegment(
                    start_time=seg.get('offsets', {}).get('from', 0) / 1000.0,
                    end_time=seg.get('offsets', {}).get('to', 0) / 1000.0,
                    original_text=seg.get('text', '').strip()
                )
                segments.append(subtitle_seg)
            
            # 清理临时文件
            if os.path.exists(output_json):
                os.remove(output_json)
            
            print(f"   ✅ 识别完成: {len(segments)} 段")
            return segments
            
        except Exception as e:
            print(f"   ❌ 错误: {e}")
            return []
    
    def _transcribe_with_python(self, audio_path: str, model_size: str) -> List[SubtitleSegment]:
        """使用 openai-whisper Python 包识别"""
        print(f"🎯 语音识别 (使用 Python Whisper {model_size} 模型)...")
        
        try:
            import whisper
            
            print(f"   加载模型...")
            model = whisper.load_model(model_size)
            
            print(f"   识别中...")
            result = model.transcribe(audio_path, verbose=False)
            
            segments = []
            for seg in result['segments']:
                subtitle_seg = SubtitleSegment(
                    start_time=seg['start'],
                    end_time=seg['end'],
                    original_text=seg['text'].strip()
                )
                segments.append(subtitle_seg)
            
            print(f"   ✅ 识别完成: {len(segments)} 段")
            return segments
            
        except Exception as e:
            print(f"   ❌ 识别失败: {e}")
            return []
    
    def translate_segments(self, segments: List[SubtitleSegment]) -> List[SubtitleSegment]:
        """
        翻译字幕片段
        
        这里应该调用 AI 翻译，现在用简化版演示
        """
        print(f"🔄 翻译字幕...")
        
        for i, seg in enumerate(segments):
            # 实际应该调用 AI 翻译
            # 现在用标记演示
            seg.translated_text = f"[AI翻译:{seg.original_text[:20]}...]"
            
            if (i + 1) % 50 == 0:
                print(f"   已翻译 {i + 1}/{len(segments)}")
        
        print(f"   ✅ 翻译完成")
        return segments
    
    def generate_srt(self, segments: List[SubtitleSegment], output_path: str):
        """生成 SRT 文件"""
        print(f"📝 生成字幕文件...")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, seg in enumerate(segments, 1):
                f.write(seg.to_srt_format(i))
                f.write('\n')
        
        print(f"   ✅ 字幕已保存: {output_path}")
    
    def generate_subtitle(self, video_path: str, model_size: str = 'base') -> Optional[str]:
        """
        完整流程：提取音频 → 识别 → 翻译 → 生成字幕
        
        Args:
            video_path: 视频文件路径
            model_size: Whisper 模型大小
        
        Returns:
            生成的字幕文件路径
        """
        print("=" * 70)
        print("🎬 自动生成字幕")
        print("=" * 70)
        
        video_file = Path(video_path)
        output_srt = str(self.output_dir / f"{video_file.stem}.auto.srt")
        
        # 1. 提取音频
        audio_path = self.extract_audio(video_path)
        if not audio_path:
            return None
        
        # 2. 语音识别
        segments = self.transcribe_audio(audio_path, model_size)
        if not segments:
            return None
        
        # 3. 翻译
        segments = self.translate_segments(segments)
        
        # 4. 生成字幕文件
        self.generate_srt(segments, output_srt)
        
        # 5. 清理临时音频文件
        if os.path.exists(audio_path):
            os.remove(audio_path)
            print(f"🧹 清理临时音频文件")
        
        print("=" * 70)
        print(f"✅ 字幕生成完成!")
        print(f"📁 位置: {output_srt}")
        print("=" * 70)
        
        return output_srt


def main():
    """测试"""
    generator = AutoSubtitleGenerator()
    
    print("\n📋 依赖检查:")
    print(f"   FFmpeg: {'✅' if generator.has_ffmpeg else '❌'}")
    print(f"   Whisper: {'✅' if generator.has_whisper else '❌'}")
    
    if not generator.has_ffmpeg:
        print("\n💡 安装 FFmpeg:")
        print("   sudo apt-get install ffmpeg")
    
    if not generator.has_whisper:
        print("\n💡 安装 Whisper:")
        print("   pip install openai-whisper")
    
    if generator.has_ffmpeg and generator.has_whisper:
        print("\n✅ 所有依赖已安装，可以生成字幕!")
        print("\n使用方法:")
        print("   generator = AutoSubtitleGenerator()")
        print("   generator.generate_subtitle('/path/to/video.mkv')")


if __name__ == '__main__':
    main()
