#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕下载助手 V3 - 智能版
1. 中文片名 → AI识别英文 → 硬盘搜索
2. 字幕质量评估机制（发布者信誉 + 下载量）
"""

import os
import re
from pathlib import Path
from typing import List, Optional, Tuple, Dict
from difflib import SequenceMatcher
from dataclasses import dataclass, field

from video_parser import VideoFilenameParser, VideoInfo
from subhd_downloader import SubHDDownloader, SubtitleInfo
from smb_client import NASMBClient


@dataclass
class SubtitleQuality:
    """字幕质量评估"""
    uploader_reputation: int = 0  # 发布者信誉 (0-100)
    download_count: int = 0       # 下载数量
    rating: float = 0.0           # 用户评分 (0-10)
    is_verified: bool = False     # 是否认证发布者
    format_score: int = 0         # 格式分数 (ASS=10, SSA=8, SRT=5)
    language_match: int = 0       # 语言匹配度
    
    def get_total_score(self) -> int:
        """计算综合质量分数"""
        score = 0
        # 发布者信誉权重最高
        score += self.uploader_reputation * 2
        # 下载量（每1000次下载算1分，最多20分）
        score += min(self.download_count // 1000, 20)
        # 评分（满分10分）
        score += int(self.rating)
        # 认证加分
        if self.is_verified:
            score += 15
        # 格式分数
        score += self.format_score
        # 语言匹配
        score += self.language_match
        return score


class SmartSubtitleAssistant:
    """智能字幕助手"""
    
    VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m2ts', '.ts', '.iso'}
    
    # 已知的中文片名映射（可扩展）
    MOVIE_NAME_MAPPINGS = {
        '末代独裁': {
            'english': 'The Last King of Scotland',
            'year': 2006,
            'alternative_names': ['Last King of Scotland', '苏格兰最后的国王']
        },
        '奥本海默': {
            'english': 'Oppenheimer',
            'year': 2023,
            'alternative_names': []
        },
        '银翼杀手': {
            'english': 'Blade Runner',
            'year': None,  # 有多部
            'alternative_names': ['Blade Runner 2049']
        },
        '星际穿越': {
            'english': 'Interstellar',
            'year': 2014,
            'alternative_names': []
        },
        '肖申克的救赎': {
            'english': 'The Shawshank Redemption',
            'year': 1994,
            'alternative_names': ['Shawshank']
        },
        '教父': {
            'english': 'The Godfather',
            'year': 1972,
            'alternative_names': ['Godfather']
        },
    }
    
    def __init__(self):
        self.parser = VideoFilenameParser()
        self.downloader = SubHDDownloader('./subtitles')
        self.smb_client = NASMBClient('192.168.10.10', 'admin', 'Jiangxiu9799!')
        self.nas_paths = ['/mnt/nas/movie', '/mnt/nas/tvshow', '/mnt/nas/4k', '/mnt/nas/movies_cn']
    
    def recognize_movie_name(self, chinese_name: str) -> Optional[Dict]:
        """
        识别中文片名，返回英文信息
        
        优先查表，如果没有则用AI推理
        """
        # 1. 查表
        if chinese_name in self.MOVIE_NAME_MAPPINGS:
            return self.MOVIE_NAME_MAPPINGS[chinese_name]
        
        # 2. AI 推理（简化版，实际可调用大模型API）
        # 这里用规则推断一些常见模式
        return self._infer_english_name(chinese_name)
    
    def _infer_english_name(self, chinese_name: str) -> Optional[Dict]:
        """推断英文片名（基于常见命名规则）"""
        # 可以扩展更多规则或使用AI API
        return None
    
    def find_video_in_nas(self, query: str, english_name: str = None, year: int = None) -> List[Tuple[str, str, VideoInfo]]:
        """
        在 NAS 中搜索视频文件
        
        Args:
            query: 原始查询（中文或英文）
            english_name: 英文片名
            year: 年份
        """
        results = []
        search_terms = [query.lower()]
        
        if english_name:
            search_terms.append(english_name.lower())
            # 添加变体（点分隔、空格分隔等）
            search_terms.append(english_name.lower().replace(' ', '.'))
            search_terms.append(english_name.lower().replace(' ', '-'))
        
        for nas_path in self.nas_paths:
            if not os.path.exists(nas_path):
                continue
            
            for root, dirs, files in os.walk(nas_path):
                dirs[:] = [d for d in dirs if not d.startswith('@')]
                
                for filename in files:
                    ext = Path(filename).suffix.lower()
                    if ext not in self.VIDEO_EXTENSIONS:
                        continue
                    
                    filepath = os.path.join(root, filename)
                    file_lower = filename.lower()
                    info = self.parser.parse(filename)
                    
                    # 多维度匹配
                    match_score = 0
                    
                    # 1. 文件名包含搜索词
                    for term in search_terms:
                        if term in file_lower:
                            match_score += 50
                            break
                    
                    # 2. 标题匹配
                    if info.title:
                        title_lower = info.title.lower()
                        for term in search_terms:
                            if term in title_lower:
                                match_score += 40
                                break
                    
                    # 3. 年份匹配（如果提供）
                    if year and info.year == year:
                        match_score += 30
                    elif year and info.year and abs(info.year - year) <= 1:
                        match_score += 15  # 年份相近
                    
                    # 4. 模糊匹配
                    for term in search_terms:
                        ratio = SequenceMatcher(None, term, file_lower).ratio()
                        if ratio > 0.6:
                            match_score += int(ratio * 30)
                    
                    if match_score > 30:
                        results.append((filepath, filename, info, match_score))
        
        # 按匹配分数排序
        results.sort(key=lambda x: x[3], reverse=True)
        return [(r[0], r[1], r[2]) for r in results]
    
    def evaluate_subtitle_quality(self, subtitle_info: Dict) -> SubtitleQuality:
        """
        评估字幕质量
        
        从字幕信息中提取质量指标
        """
        quality = SubtitleQuality()
        
        # 解析下载数量
        if 'download_count' in subtitle_info:
            count_str = str(subtitle_info['download_count']).replace(',', '')
            try:
                quality.download_count = int(count_str)
            except:
                pass
        
        # 解析评分
        if 'rating' in subtitle_info:
            try:
                quality.rating = float(subtitle_info['rating'])
            except:
                pass
        
        # 格式分数
        fmt = subtitle_info.get('format', 'SRT').upper()
        if fmt == 'ASS':
            quality.format_score = 10
        elif fmt == 'SSA':
            quality.format_score = 8
        else:
            quality.format_score = 5
        
        # 发布者信誉（基于名称判断）
        uploader = subtitle_info.get('uploader', '').lower()
        trusted_uploaders = ['zimuku', 'yyets', 'subhd', ' shooter']
        if any(t in uploader for t in trusted_uploaders):
            quality.uploader_reputation = 80
        elif subtitle_info.get('is_verified'):
            quality.uploader_reputation = 70
        else:
            quality.uploader_reputation = 50
        
        quality.is_verified = subtitle_info.get('is_verified', False)
        
        return quality
    
    def rank_subtitles(self, subtitles: List[Dict]) -> List[Tuple[Dict, SubtitleQuality, int]]:
        """
        对字幕进行质量排名
        
        Returns:
            [(subtitle_info, quality, total_score), ...]
        """
        ranked = []
        for sub in subtitles:
            quality = self.evaluate_subtitle_quality(sub)
            score = quality.get_total_score()
            ranked.append((sub, quality, score))
        
        # 按总分排序
        ranked.sort(key=lambda x: x[2], reverse=True)
        return ranked
    
    def process_request(self, chinese_name: str):
        """
        处理用户的字幕请求
        
        完整流程：
        1. 识别中文片名 → 英文
        2. 在硬盘搜索对应文件
        3. 搜索字幕
        4. 质量评估排序
        5. 推荐最佳字幕
        """
        print(f"\n🎬 处理请求: {chinese_name}")
        print("=" * 60)
        
        # 1. 识别片名
        movie_info = self.recognize_movie_name(chinese_name)
        
        if movie_info:
            print(f"✅ 识别到影片:")
            print(f"   英文名: {movie_info['english']}")
            if movie_info['year']:
                print(f"   年份: {movie_info['year']}")
        else:
            print(f"⚠️ 未能识别 '{chinese_name}'，将直接使用原名搜索")
            movie_info = {'english': chinese_name, 'year': None, 'alternative_names': []}
        
        # 2. 在硬盘搜索
        print(f"\n🔍 在 NAS 中搜索...")
        videos = self.find_video_in_nas(
            chinese_name, 
            movie_info['english'], 
            movie_info.get('year')
        )
        
        if videos:
            print(f"✅ 找到 {len(videos)} 个可能匹配的视频:")
            for i, (path, filename, info) in enumerate(videos[:5], 1):
                folder = Path(path).parent.name
                year_str = f"({info.year})" if info.year else ""
                print(f"   [{i}] {filename[:50]}... {year_str}")
                print(f"       位置: {folder}")
        else:
            print(f"❌ 在 NAS 中未找到 '{chinese_name}' 或 '{movie_info['english']}'")
            print(f"💡 提示: 电影可能使用了其他命名方式")
        
        # 3. 搜索字幕（即使硬盘没找到也继续，用户可能有其他来源）
        print(f"\n🔍 搜索字幕...")
        search_query = movie_info['english']
        if movie_info.get('year'):
            search_query += f" {movie_info['year']}"
        
        print(f"   使用搜索词: '{search_query}'")
        
        # TODO: 实现字幕搜索和质量评估
        print(f"\n⏳ 字幕搜索功能开发中...")
        
        return {
            'movie_info': movie_info,
            'videos_found': videos,
            'search_query': search_query
        }


def main():
    assistant = SmartSubtitleAssistant()
    
    # 测试
    result = assistant.process_request("末代独裁")
    
    print("\n" + "=" * 60)
    print("📊 结果汇总")
    print("=" * 60)
    print(f"识别的英文片名: {result['movie_info']['english']}")
    print(f"NAS中找到的视频: {len(result['videos_found'])} 个")
    print(f"字幕搜索词: {result['search_query']}")


if __name__ == '__main__':
    main()
