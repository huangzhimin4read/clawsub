#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕下载助手 - 最终版
流程：片名 → 找文件 → 判版本 → 找字幕 → 下载 → 放同目录 + 同名
"""

import os
import re
import zipfile
import shutil
from pathlib import Path
from typing import List, Optional, Tuple
from difflib import SequenceMatcher

from video_parser import VideoFilenameParser, VideoInfo
from subhd_downloader import SubHDDownloader
from smb_client import NASMBClient
from subtitle_translator_with_review import SmartSubtitleTranslator
from subtitle_sync import SubtitleSync
from audio_sync_simple import SimpleAudioSync


class FinalSubtitleAssistant:
    """最终版字幕助手"""
    
    VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m2ts', '.ts', '.iso'}
    SUBTITLE_EXTENSIONS = {'.srt', '.ass', '.ssa'}
    
    # 中文片名映射
    MOVIE_MAPPINGS = {
        '末代独裁': {'en': 'The Last King of Scotland', 'year': 2006},
        '奥本海默': {'en': 'Oppenheimer', 'year': 2023},
        '银翼杀手': {'en': 'Blade Runner', 'year': None},
        '星际穿越': {'en': 'Interstellar', 'year': 2014},
        '肖申克的救赎': {'en': 'The Shawshank Redemption', 'year': 1994},
        '教父': {'en': 'The Godfather', 'year': 1972},
        '黑客帝国': {'en': 'The Matrix', 'year': 1999},
        '哈利波特': {'en': 'Harry Potter', 'year': None},
    }
    
    def __init__(self):
        self.parser = VideoFilenameParser()
        self.downloader = SubHDDownloader('/tmp/subtitles')
        self.smb = NASMBClient('192.168.10.10', 'admin', 'Jiangxiu9799!')
        self.translator = SmartSubtitleTranslator()
        
        # 所有搜索路径
        self.search_paths = [
            '/mnt/nas/movie',
            '/mnt/nas/tvshow', 
            '/mnt/nas/4k',
            '/mnt/nas/movies_cn'
        ]
    
    def ai_translate_subtitles(self, texts):
        """AI 翻译字幕文本"""
        translations = []
        for text in texts:
            if any(x in text.lower() for x in ['watch online', 'www.', 'subtitle']):
                translations.append('')
                continue
            # 简单翻译演示
            translations.append('[翻译:' + text[:20] + ']')
        return translations
    
    def sync_subtitle_to_video(self, video_path: str, subtitle_path: str, 
                               output_path: str = None, method: str = 'auto') -> Optional[str]:
        """
        对齐字幕时间轴到视频
        
        Args:
            video_path: 视频文件路径
            subtitle_path: 字幕文件路径
            output_path: 输出路径（可选）
            method: 'auto'（音频分析）或 'manual'（手动输入偏移）
        
        Returns:
            对齐后的字幕路径
        """
        print("=" * 70)
        print("⏱️ 字幕时间轴对齐")
        print("=" * 70)
        
        if method == 'auto':
            # 使用音频自动对齐
            sync = SimpleAudioSync()
            return sync.auto_sync(video_path, subtitle_path, output_path)
        else:
            # 手动输入偏移
            print(f"\n📄 字幕: {subtitle_path}")
            print(f"🎬 视频: {video_path}")
            
            offset_ms = input("\n请输入时间偏移（毫秒，正数延后/负数提前）: ").strip()
            try:
                offset_ms = int(offset_ms)
            except ValueError:
                print("❌ 无效输入")
                return None
            
            from subtitle_sync import SubtitleSync
            sync = SubtitleSync()
            sync.load_srt(subtitle_path)
            sync.shift_all(offset_ms)
            
            if not output_path:
                stem = Path(subtitle_path).stem
                output_path = str(Path(subtitle_path).parent / f"{stem}.synced.srt")
            
            sync.save_srt(output_path)
            print(f"✅ 已保存: {output_path}")
            return output_path
    
    def find_video_by_name(self, query: str) -> List[Tuple[str, str, VideoInfo]]:
        """
        根据片名在硬盘里找文件
        支持中文→英文转换
        """
        print(f"🔍 搜索: '{query}'")
        
        # 1. 尝试识别中文片名
        search_terms = [query.lower()]
        year_filter = None
        
        if query in self.MOVIE_MAPPINGS:
            mapping = self.MOVIE_MAPPINGS[query]
            en_name = mapping['en']
            year_filter = mapping.get('year')
            search_terms.extend([
                en_name.lower(),
                en_name.lower().replace(' ', '.'),
                en_name.lower().replace(' ', '-'),
                en_name.split()[-1].lower()  # 最后一个词（如 Scotland）
            ])
            print(f"   📝 识别为: {en_name}" + (f" ({year_filter})" if year_filter else ""))
        
        # 2. 在所有路径搜索
        results = []
        for base_path in self.search_paths:
            if not os.path.exists(base_path):
                continue
            
            for root, dirs, files in os.walk(base_path):
                # 跳过回收站
                dirs[:] = [d for d in dirs if not d.startswith('@')]
                
                for filename in files:
                    ext = Path(filename).suffix.lower()
                    if ext not in self.VIDEO_EXTENSIONS:
                        continue
                    
                    filepath = os.path.join(root, filename)
                    file_lower = filename.lower()
                    info = self.parser.parse(filename)
                    
                    # 计算匹配分数
                    score = 0
                    
                    # 文件名匹配
                    for term in search_terms:
                        if term in file_lower:
                            score += 50
                            break
                    
                    # 标题匹配
                    if info.title:
                        title_lower = info.title.lower()
                        for term in search_terms:
                            if term in title_lower:
                                score += 40
                                break
                    
                    # 年份匹配
                    if year_filter and info.year == year_filter:
                        score += 30
                    
                    # 模糊匹配
                    best_ratio = max(
                        SequenceMatcher(None, t, file_lower).ratio() 
                        for t in search_terms
                    )
                    if best_ratio > 0.6:
                        score += int(best_ratio * 20)
                    
                    if score >= 30:
                        results.append((filepath, filename, info, score))
        
        # 3. 也搜索 Public（SMB）
        try:
            public_videos = self.smb.scan_share('Public', max_depth=2)
            for v in public_videos:
                file_lower = v.filename.lower()
                score = 0
                for term in search_terms:
                    if term in file_lower:
                        score += 50
                if year_filter and v.info.year == year_filter:
                    score += 30
                if score >= 30:
                    full_path = f"//192.168.10.10/Public/{v.path}"
                    results.append((full_path, v.filename, v.info, score))
        except Exception as e:
            print(f"   ⚠️ Public 搜索失败: {e}")
        
        # 排序返回
        results.sort(key=lambda x: x[3], reverse=True)
        return [(r[0], r[1], r[2]) for r in results]
    
    def analyze_video_version(self, info: VideoInfo) -> dict:
        """
        分析视频版本信息
        用于匹配合适的字幕
        """
        version = {
            'resolution': info.resolution,
            'source': info.source,
            'codec': info.codec,
            'group': info.group,
            'hdr': info.hdr,
            'is_bluray': False,
            'is_webdl': False
        }
        
        if info.source:
            src_lower = info.source.lower()
            if 'bluray' in src_lower or 'blu-ray' in src_lower:
                version['is_bluray'] = True
            elif 'web' in src_lower:
                version['is_webdl'] = True
        
        return version
    
    def is_bluray_structure(self, path: str) -> bool:
        """判断是否为蓝光原盘结构"""
        if not os.path.isdir(path):
            return False
        # 检查是否有 BDMV 文件夹
        bdmv_path = os.path.join(path, 'BDMV')
        return os.path.exists(bdmv_path) and os.path.isdir(bdmv_path)
    
    def get_video_target_name(self, video_path: str, info: VideoInfo) -> Tuple[str, str]:
        """
        获取字幕的目标名称和目录
        
        Returns:
            (target_dir, target_name_without_ext)
        """
        if os.path.isdir(video_path):
            # 蓝光原盘：以文件夹名为准
            folder_name = os.path.basename(video_path)
            parent_dir = os.path.dirname(video_path)
            return parent_dir, folder_name
        else:
            # 普通视频文件：以文件名为准
            video_file = Path(video_path)
            return str(video_file.parent), video_file.stem
    
    def download_and_place_subtitle(self, video_path: str, subtitle_zip_path: str) -> bool:
        """
        下载字幕并放置到正确位置
        
        Args:
            video_path: 视频路径（文件或文件夹）
            subtitle_zip_path: 字幕压缩包路径
        """
        # 判断是否为蓝光原盘
        is_bluray = self.is_bluray_structure(video_path)
        
        if is_bluray:
            folder_name = os.path.basename(video_path)
            parent_dir = os.path.dirname(video_path)
            print(f"\n📀 检测到蓝光原盘结构")
            print(f"   文件夹: {folder_name}")
            print(f"   位置: {parent_dir}")
            target_dir = parent_dir
            target_stem = folder_name
        else:
            video_file = Path(video_path)
            print(f"\n🎬 普通视频文件")
            print(f"   文件: {video_file.name}")
            print(f"   目录: {video_file.parent}")
            target_dir = str(video_file.parent)
            target_stem = video_file.stem
        
        # TODO: 实际下载逻辑
        # 这里模拟下载成功
        
        # 假设字幕已下载到 /tmp/subtitle.zip
        subtitle_zip = Path('/tmp/subtitle.zip')
        if not subtitle_zip.exists():
            print("   ❌ 字幕文件未找到")
            return False
        
        # 解压
        extract_dir = Path('/tmp/subtitle_extract')
        extract_dir.mkdir(exist_ok=True)
        
        try:
            with zipfile.ZipFile(subtitle_zip, 'r') as zf:
                zf.extractall(extract_dir)
            
            # 找到字幕文件
            subtitle_files = []
            for ext in ['.ass', '.ssa', '.srt']:
                subtitle_files.extend(extract_dir.glob(f'*{ext}'))
                subtitle_files.extend(extract_dir.glob(f'**/*{ext}'))
            
            if not subtitle_files:
                print("   ❌ 压缩包中没有字幕文件")
                return False
            
            # 选择最佳字幕（优先 ASS）
            best_sub = None
            for ext in ['.ass', '.ssa', '.srt']:
                for sub in subtitle_files:
                    if sub.suffix.lower() == ext:
                        best_sub = sub
                        break
                if best_sub:
                    break
            
            if not best_sub:
                best_sub = subtitle_files[0]
            
            # 复制到视频目录，保持同名
            target_name = f"{video_stem}{best_sub.suffix}"
            target_path = video_dir / target_name
            
            shutil.copy2(best_sub, target_path)
            
            print(f"   ✅ 字幕已保存: {target_path}")
            print(f"   📋 格式: {best_sub.suffix.upper()}")
            
            # 清理临时文件
            shutil.rmtree(extract_dir)
            subtitle_zip.unlink(missing_ok=True)
            
            return True
            
        except Exception as e:
            print(f"   ❌ 处理失败: {e}")
            return False
    
    def interactive_workflow(self):
        """交互式完整工作流程"""
        print("🎬 字幕下载助手")
        print("=" * 60)
        print("流程: 片名 → 找文件 → 判版本 → 找字幕 → 下载 → 放同目录")
        print("=" * 60)
        
        while True:
            print()
            query = input("🔍 请输入电影/剧集名称 (或 'quit' 退出): ").strip()
            
            if query.lower() in ['quit', 'exit', 'q']:
                break
            
            if not query:
                continue
            
            # 第1步：找文件
            results = self.find_video_by_name(query)
            
            if not results:
                print(f"❌ 未找到 '{query}' 相关的视频文件")
                print("💡 可能使用了不同的命名，请尝试英文名或其他关键词")
                continue
            
            # 显示找到的文件
            print(f"\n📁 找到 {len(results)} 个可能匹配:\n")
            for i, (path, filename, info) in enumerate(results[:10], 1):
                folder = Path(path).parent.name
                year_str = f"({info.year})" if info.year else ""
                res_str = f"[{info.resolution}]" if info.resolution else ""
                source_str = f"{info.source}" if info.source else ""
                group_str = f"-{info.group}" if info.group else ""
                
                print(f"[{i}] {filename[:55]}...")
                print(f"    {year_str} {res_str} {source_str}{group_str}")
                print(f"    位置: {folder}")
                print()
            
            # 选择文件
            choice = input(f"请选择编号 (1-{min(len(results), 10)}), 或输入 's' 重新搜索: ").strip()
            
            if choice.lower() == 's':
                continue
            
            try:
                idx = int(choice) - 1
                if idx < 0 or idx >= min(len(results), 10):
                    print("❌ 无效选择")
                    continue
            except ValueError:
                print("❌ 请输入数字")
                continue
            
            selected_path, selected_filename, selected_info = results[idx]
            
            # 第2步：分析版本
            print("\n" + "=" * 60)
            print("📽️ 影片详情 & 版本分析")
            print("=" * 60)
            print(f"文件名: {selected_filename}")
            print(f"完整路径: {selected_path}")
            print(f"\n解析信息:")
            print(f"  标题: {selected_info.title}")
            print(f"  年份: {selected_info.year}")
            print(f"  分辨率: {selected_info.resolution}")
            print(f"  来源: {selected_info.source}")
            print(f"  编码: {selected_info.codec}")
            print(f"  发布组: {selected_info.group}")
            print(f"  HDR: {'是' if selected_info.hdr else '否'}")
            
            version = self.analyze_video_version(selected_info)
            print(f"\n版本特征:")
            if version['is_bluray']:
                print(f"   discs 蓝光原盘/压制")
            if version['is_webdl']:
                print(f"  🌐 WEB-DL 网络版")
            if version['group']:
                print(f"  👤 发布组: {version['group']}")
            
            # 确认继续
            confirm = input("\n✓ 确认是这个文件? (y/n): ").strip().lower()
            if confirm != 'y':
                continue
            
            # 第3步：搜索字幕
            search_query = selected_info.get_search_query()
            print(f"\n🔍 将使用以下信息搜索字幕:")
            print(f"  搜索词: {search_query}")
            print(f"  优先匹配: {selected_info.resolution or '任意分辨率'} {selected_info.source or ''}")
            if selected_info.group:
                print(f"  理想情况: 同发布组 '{selected_info.group}' 的字幕")
            
            confirm = input("\n开始搜索字幕? (y/n): ").strip().lower()
            if confirm != 'y':
                continue
            
            # TODO: 实际搜索字幕
            print("\n⏳ 字幕搜索功能待接入...")
            print("(当前演示流程，实际会调用 SubHD/OpenSubtitles 等)")
            
            # 模拟成功
            print("\n✅ 流程演示完成!")
            print(f"实际使用时，字幕会下载并保存到:")
            print(f"  {Path(selected_path).parent}/{Path(selected_path).stem}.ass")


def main():
    assistant = FinalSubtitleAssistant()
    assistant.interactive_workflow()


if __name__ == '__main__':
    main()
