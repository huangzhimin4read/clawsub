#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕下载助手 V2 - 实时搜索版本
不缓存索引，每次根据用户输入实时搜索文件夹
支持容错确认机制
"""

import os
import re
from pathlib import Path
from typing import List, Optional, Tuple
from difflib import SequenceMatcher

from video_parser import VideoFilenameParser, VideoInfo
from subhd_downloader import SubHDDownloader, SubtitleInfo
from smb_client import NASMBClient


class RealtimeSubtitleAssistant:
    """实时字幕助手"""
    
    VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m2ts', '.ts', '.iso'}
    
    def __init__(self):
        self.parser = VideoFilenameParser()
        self.downloader = SubHDDownloader('./subtitles')
        
        # SMB 客户端（用于 Public/Multimedia/TS451）
        self.smb_client = NASMBClient('192.168.10.10', 'admin', 'Jiangxiu9799!')
        
        # 挂载点路径
        self.mounted_paths = {
            'movie': '/mnt/nas/movie',
            'tvshow': '/mnt/nas/tvshow',
            '4k': '/mnt/nas/4k',
            'movies_cn': '/mnt/nas/movies_cn'
        }
    
    def find_video(self, query: str) -> List[Tuple[str, str, VideoInfo]]:
        """
        根据用户输入实时搜索视频文件
        支持模糊匹配
        
        Returns:
            [(path, filename, video_info), ...]
        """
        results = []
        query_lower = query.lower().replace(' ', '').replace('.', '')
        
        # 1. 搜索已挂载的文件夹
        for folder_name, folder_path in self.mounted_paths.items():
            if not os.path.exists(folder_path):
                continue
            
            for root, dirs, files in os.walk(folder_path):
                # 跳过回收站
                dirs[:] = [d for d in dirs if not d.startswith('@')]
                
                for filename in files:
                    ext = Path(filename).suffix.lower()
                    if ext not in self.VIDEO_EXTENSIONS:
                        continue
                    
                    filepath = os.path.join(root, filename)
                    info = self.parser.parse(filename)
                    
                    # 多维度匹配
                    match_score = self._calculate_match_score(query, filename, info)
                    
                    if match_score > 0.5:  # 相似度阈值
                        results.append((filepath, filename, info, match_score))
        
        # 2. 搜索 Public（通过 SMB）
        try:
            public_videos = self.smb_client.scan_share('Public', max_depth=2)
            for v in public_videos:
                match_score = self._calculate_match_score(query, v.filename, v.info)
                if match_score > 0.5:
                    full_path = f"//192.168.10.10/Public/{v.path}"
                    results.append((full_path, v.filename, v.info, match_score))
        except Exception as e:
            print(f"⚠️ Public 扫描失败: {e}")
        
        # 按匹配分数排序
        results.sort(key=lambda x: x[3], reverse=True)
        
        # 去掉分数，返回标准格式
        return [(r[0], r[1], r[2]) for r in results]
    
    def _calculate_match_score(self, query: str, filename: str, info: VideoInfo) -> float:
        """计算查询与视频的匹配分数 (0-1)"""
        scores = []
        query_lower = query.lower()
        filename_lower = filename.lower()
        title_lower = info.title.lower() if info.title else ""
        
        # 1. 文件名完全包含查询
        if query_lower in filename_lower:
            scores.append(0.9)
        
        # 2. 标题完全包含查询
        if query_lower in title_lower:
            scores.append(0.95)
        
        # 3. 模糊匹配（处理拼写差异）
        title_ratio = SequenceMatcher(None, query_lower, title_lower).ratio()
        filename_ratio = SequenceMatcher(None, query_lower, filename_lower).ratio()
        scores.append(max(title_ratio, filename_ratio) * 0.8)
        
        # 4. 年份匹配（如果查询中包含年份）
        year_match = re.search(r'\b(19\d{2}|20\d{2})\b', query)
        if year_match and info.year:
            query_year = int(year_match.group(1))
            if query_year == info.year:
                scores.append(1.0)
            elif abs(query_year - info.year) <= 1:
                scores.append(0.7)
        
        # 5. 中文关键词匹配
        # 提取查询中的中文字符
        chinese_chars = re.findall(r'[\u4e00-\u9fff]+', query)
        for chars in chinese_chars:
            if chars in filename:
                scores.append(1.0)
        
        return max(scores) if scores else 0.0
    
    def is_chinese_content(self, filename: str, folder: str = None) -> bool:
        """判断是否为中文内容（不需要字幕）"""
        # 1. 文件夹名为 movies_cn
        if folder and 'cn' in folder.lower():
            return True
        
        # 2. 文件名包含大量中文字符
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', filename)
        if len(chinese_chars) >= 4:  # 4个以上汉字认为是中文内容
            return True
        
        # 3. 常见中文电影标识
        chinese_indicators = ['国语', '中字', '中文', '国产', '港片', '台片']
        if any(ind in filename for ind in chinese_indicators):
            return True
        
        return False
    
    def interactive_download(self):
        """交互式下载流程"""
        print("🎬 字幕下载助手")
        print("=" * 60)
        print("输入电影/剧集名称，我会帮你找到并下载字幕")
        print("输入 'quit' 退出")
        print("=" * 60)
        
        while True:
            print()
            query = input("🔍 请输入片名（或部分名称）: ").strip()
            
            if query.lower() in ['quit', 'exit', 'q']:
                break
            
            if not query:
                continue
            
            # 实时搜索
            print(f"\n⏳ 正在搜索 '{query}'...")
            results = self.find_video(query)
            
            if not results:
                print("❌ 未找到匹配的视频")
                print("💡 提示: 可以尝试输入英文片名、年份或部分关键词")
                continue
            
            # 显示结果
            print(f"\n📋 找到 {len(results)} 个可能匹配:\n")
            for i, (path, filename, info) in enumerate(results[:10], 1):
                folder = Path(path).parent.name
                year_str = f"({info.year})" if info.year else ""
                cn_mark = "🇨🇳" if self.is_chinese_content(filename, folder) else ""
                
                print(f"[{i}] {filename[:50]}... {year_str} {cn_mark}")
                print(f"    位置: {folder}")
                if info.resolution:
                    print(f"    规格: {info.resolution} {info.source or ''}")
            
            # 选择处理
            choice = input("\n请选择编号查看详情，或输入 's' 重新搜索: ").strip()
            
            if choice.lower() == 's':
                continue
            
            try:
                idx = int(choice) - 1
                if idx < 0 or idx >= len(results[:10]):
                    print("❌ 无效选择")
                    continue
                
                selected_path, selected_filename, selected_info = results[idx]
                
                # 显示详细信息并确认
                print("\n" + "=" * 60)
                print("📽️ 影片详情")
                print("=" * 60)
                print(f"文件名: {selected_filename}")
                print(f"完整路径: {selected_path}")
                print(f"解析标题: {selected_info.title}")
                print(f"年份: {selected_info.year}")
                print(f"分辨率: {selected_info.resolution}")
                print(f"来源: {selected_info.source}")
                print(f"编码: {selected_info.codec}")
                print(f"发布组: {selected_info.group}")
                
                # 检查是否需要字幕
                folder = Path(selected_path).parent.name
                if self.is_chinese_content(selected_filename, folder):
                    print("\n🇨🇳 这是中文内容，通常不需要字幕")
                    confirm = input("是否仍要搜索字幕? (y/n): ").strip().lower()
                    if confirm != 'y':
                        continue
                
                # 确认搜索
                search_query = selected_info.get_search_query()
                print(f"\n🔍 将使用搜索词: '{search_query}'")
                confirm = input("确认搜索字幕? (y/n/skip): ").strip().lower()
                
                if confirm == 'skip':
                    continue
                if confirm != 'y':
                    # 让用户修改搜索词
                    custom_query = input("请输入更准确的搜索词: ").strip()
                    if custom_query:
                        search_query = custom_query
                    else:
                        continue
                
                # 搜索字幕
                self._search_and_download(selected_path, selected_filename, selected_info, search_query)
                
            except ValueError:
                print("❌ 请输入数字")
    
    def _search_and_download(self, video_path: str, filename: str, info: VideoInfo, search_query: str):
        """搜索并下载字幕"""
        print(f"\n🔍 在 SubHD 搜索字幕...")
        
        video_info_dict = {
            'resolution': info.resolution,
            'source': info.source,
            'codec': info.codec,
            'group': info.group
        }
        
        subtitles = self.downloader.search(search_query, video_info_dict)
        
        if not subtitles:
            print("❌ 未找到字幕")
            # 尝试用更简单的搜索词
            simple_query = info.title
            if info.year:
                simple_query += f" {info.year}"
            
            print(f"\n💡 尝试简化搜索: '{simple_query}'")
            confirm = input("是否继续搜索? (y/n): ").strip().lower()
            if confirm == 'y':
                subtitles = self.downloader.search(simple_query, video_info_dict)
            
            if not subtitles:
                print("❌ 仍未找到字幕")
                return
        
        # 显示字幕选项
        print(f"\n📋 找到 {len(subtitles)} 个字幕:\n")
        for i, sub in enumerate(subtitles[:10], 1):
            score = sub.get_score(['简体,英语', '繁体,英语', '双语', '简体中文'])
            match_mark = "🎯" if sub.source_match else "  "
            print(f"{match_mark}[{i}] {sub.title[:45]}...")
            print(f"      语言: {', '.join(sub.langs)}")
            print(f"      格式: {sub.format} | 评分: {score}")
        
        # 选择下载
        choice = input(f"\n请选择字幕编号 (1-{min(len(subtitles), 10)})，或输入 'skip' 跳过: ").strip()
        
        if choice.lower() == 'skip':
            return
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < min(len(subtitles), 10):
                selected = subtitles[idx]
                
                # 下载
                video_stem = Path(filename).stem
                zip_path = self.downloader.download(selected, output_name=video_stem)
                
                if zip_path:
                    print(f"\n✅ 字幕已下载到: {zip_path}")
                    print(f"💡 请手动将字幕复制到视频目录并重命名为:")
                    print(f"   {Path(filename).stem}.ass 或 .srt")
            else:
                print("❌ 无效选择")
        except ValueError:
            print("❌ 请输入数字")


def main():
    assistant = RealtimeSubtitleAssistant()
    assistant.interactive_download()


if __name__ == '__main__':
    main()
