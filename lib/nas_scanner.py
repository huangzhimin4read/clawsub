#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NAS 视频文件扫描器
扫描挂载的 NAS 文件夹，建立视频索引
"""

import os
import json
from pathlib import Path
from typing import List, Dict, Optional, Iterator
from dataclasses import dataclass, asdict
from video_parser import VideoFilenameParser, VideoInfo


@dataclass
class VideoFile:
    """视频文件记录"""
    path: str           # 完整路径
    filename: str       # 文件名
    folder: str         # 所属文件夹 (movie/tvshow/4k/movies_cn)
    info: VideoInfo     # 解析后的信息
    has_subtitle: bool = False  # 是否已有字幕
    subtitle_files: List[str] = None  # 已有的字幕文件列表
    is_chinese_movie: bool = False  # 是否是中文电影（不需要字幕）
    
    def __post_init__(self):
        if self.subtitle_files is None:
            self.subtitle_files = []
        # 自动检测中文电影
        self._detect_chinese_movie()
    
    def _detect_chinese_movie(self):
        """检测是否为中文电影（不需要字幕）"""
        # 检查文件夹名称
        cn_indicators = ['movies_cn', 'chinese', 'cn_', '_cn']
        for indicator in cn_indicators:
            if indicator in self.folder.lower():
                self.is_chinese_movie = True
                return
        
        # 检查文件名中的中文比例
        filename_lower = self.filename.lower()
        
        # 常见中文电影标识
        chinese_markers = [
            '.cn.', '-cn-', '@hdc', '@hdsky', '@ourbits', '@ttg',
            '国语', '中字', '中文', '国配', '台配', '港版'
        ]
        for marker in chinese_markers:
            if marker in filename_lower:
                self.is_chinese_movie = True
                return
        
        # 检查是否包含大量中文字符
        import re
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', self.filename))
        total_chars = len(self.filename.replace('.', '').replace('_', '').replace('-', ''))
        if total_chars > 0 and chinese_chars / total_chars > 0.3:
            self.is_chinese_movie = True


class NASScanner:
    """NAS 扫描器"""
    
    # 视频文件扩展名
    VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m2ts', '.ts'}
    
    # 字幕文件扩展名
    SUBTITLE_EXTENSIONS = {'.srt', '.ass', '.ssa', '.sub', '.idx'}
    
    def __init__(self, base_paths: Dict[str, str]):
        """
        初始化扫描器
        
        Args:
            base_paths: 文件夹类型到路径的映射
                {
                    'movie': '/mnt/nas/movie',
                    'tvshow': '/mnt/nas/tvshow',
                    '4k': '/mnt/nas/4k',
                    'movies_cn': '/mnt/nas/movies_cn'
                }
        """
        self.base_paths = base_paths
        self.parser = VideoFilenameParser()
        self.videos: List[VideoFile] = []
    
    def scan_all(self) -> List[VideoFile]:
        """扫描所有文件夹"""
        self.videos = []
        
        for folder_type, path in self.base_paths.items():
            if os.path.exists(path):
                print(f"🔍 扫描 {folder_type}: {path}")
                videos = self._scan_folder(path, folder_type)
                self.videos.extend(videos)
                print(f"   找到 {len(videos)} 个视频")
            else:
                print(f"⚠️ 路径不存在: {path}")
        
        return self.videos
    
    def _scan_folder(self, path: str, folder_type: str, max_depth: int = 3) -> List[VideoFile]:
        """
        扫描单个文件夹
        
        Args:
            path: 要扫描的路径
            folder_type: 文件夹类型标识
            max_depth: 最大扫描深度（避免扫描太深）
        """
        videos = []
        video_count_by_subdir = {}  # 记录每个子目录的视频数量
        
        for root, dirs, files in os.walk(path):
            # 计算当前深度
            current_depth = root[len(path):].count(os.sep)
            if current_depth >= max_depth:
                del dirs[:]
                continue
            
            # 跳过回收站等系统文件夹
            dirs[:] = [d for d in dirs if not d.startswith('@') and d not in ['.Trash', '.tmp']]
            
            # 收集当前目录的视频文件
            current_videos = []
            for filename in files:
                ext = Path(filename).suffix.lower()
                
                if ext in self.VIDEO_EXTENSIONS:
                    filepath = os.path.join(root, filename)
                    
                    # 解析文件名
                    info = self.parser.parse(filename)
                    
                    # 检查是否已有字幕
                    subtitle_files = self._find_subtitles(filepath)
                    
                    video = VideoFile(
                        path=filepath,
                        filename=filename,
                        folder=folder_type,
                        info=info,
                        has_subtitle=len(subtitle_files) > 0,
                        subtitle_files=subtitle_files
                    )
                    
                    current_videos.append(video)
            
            # 如果当前目录有视频文件，记录这个目录
            if current_videos:
                rel_path = os.path.relpath(root, path)
                video_count_by_subdir[rel_path] = len(current_videos)
                videos.extend(current_videos)
                
                # 如果这个目录有大量视频文件，可能是影视文件夹
                # 不再深入扫描其子目录（避免扫描剧集的季文件夹）
                if len(current_videos) >= 5:
                    del dirs[:]
        
        return videos
    
    def discover_video_folders(self, base_path: str, min_videos: int = 3) -> List[str]:
        """
        自动发现影视文件夹
        
        根据视频文件数量和分布，判断哪些子文件夹是影视文件夹
        
        Args:
            base_path: 基础路径（如 /mnt/nas/ts451/Public）
            min_videos: 判定为影视文件夹的最小视频数量
        
        Returns:
            影视文件夹路径列表
        """
        video_folders = []
        
        for item in os.listdir(base_path):
            item_path = os.path.join(base_path, item)
            
            # 只检查目录
            if not os.path.isdir(item_path):
                continue
            
            # 跳过系统文件夹
            if item.startswith('.') or item.startswith('@'):
                continue
            
            # 快速统计视频文件数量（不深究子目录）
            video_count = 0
            for root, dirs, files in os.walk(item_path):
                # 限制扫描深度
                if root[len(item_path):].count(os.sep) >= 2:
                    del dirs[:]
                    continue
                
                for f in files:
                    if Path(f).suffix.lower() in self.VIDEO_EXTENSIONS:
                        video_count += 1
                        if video_count >= min_videos:
                            break
                if video_count >= min_videos:
                    break
            
            if video_count >= min_videos:
                video_folders.append(item_path)
                print(f"  📁 发现影视文件夹: {item} ({video_count}+ 个视频)")
        
        return video_folders
    
    def _find_subtitles(self, video_path: str) -> List[str]:
        """查找视频对应的字幕文件"""
        subtitles = []
        video_dir = os.path.dirname(video_path)
        video_name = Path(video_path).stem
        
        # 检查同目录下的字幕文件
        if os.path.exists(video_dir):
            for f in os.listdir(video_dir):
                if f.startswith(video_name) and Path(f).suffix.lower() in self.SUBTITLE_EXTENSIONS:
                    subtitles.append(os.path.join(video_dir, f))
        
        return subtitles
    
    def find_by_title(self, title: str, year: Optional[int] = None) -> List[VideoFile]:
        """根据标题查找视频"""
        results = []
        title_lower = title.lower().replace(' ', '.').replace('_', '.')
        
        for video in self.videos:
            video_title = video.info.title.lower().replace(' ', '.')
            
            # 模糊匹配
            if title_lower in video_title or video_title in title_lower:
                if year is None or video.info.year == year:
                    results.append(video)
        
        return results
    
    def find_by_query(self, query: str) -> List[VideoFile]:
        """根据搜索词查找（支持中文和英文）"""
        results = []
        query_lower = query.lower()
        
        for video in self.videos:
            # 匹配标题
            if query_lower in video.info.title.lower():
                results.append(video)
                continue
            
            # 匹配原始文件名（可能包含中文）
            if query_lower in video.filename.lower():
                results.append(video)
        
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        stats = {
            'total_videos': len(self.videos),
            'with_subtitle': sum(1 for v in self.videos if v.has_subtitle),
            'without_subtitle': sum(1 for v in self.videos if not v.has_subtitle),
            'by_folder': {}
        }
        
        for folder_type in self.base_paths.keys():
            folder_videos = [v for v in self.videos if v.folder == folder_type]
            stats['by_folder'][folder_type] = {
                'total': len(folder_videos),
                'with_subtitle': sum(1 for v in folder_videos if v.has_subtitle)
            }
        
        return stats
    
    def save_index(self, filepath: str):
        """保存索引到文件"""
        data = []
        for video in self.videos:
            item = {
                'path': video.path,
                'filename': video.filename,
                'folder': video.folder,
                'info': {
                    'title': video.info.title,
                    'year': video.info.year,
                    'season': video.info.season,
                    'episode': video.info.episode,
                    'resolution': video.info.resolution,
                    'source': video.info.source,
                    'codec': video.info.codec,
                    'group': video.info.group,
                    'hdr': video.info.hdr,
                    'is_movie': video.info.is_movie,
                },
                'has_subtitle': video.has_subtitle,
                'subtitle_files': video.subtitle_files
            }
            data.append(item)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"💾 索引已保存: {filepath}")
    
    def load_index(self, filepath: str):
        """从文件加载索引"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.videos = []
        for item in data:
            info = VideoInfo(**item['info'])
            video = VideoFile(
                path=item['path'],
                filename=item['filename'],
                folder=item['folder'],
                info=info,
                has_subtitle=item['has_subtitle'],
                subtitle_files=item['subtitle_files']
            )
            self.videos.append(video)
        
        print(f"📂 索引已加载: {len(self.videos)} 个视频")


if __name__ == '__main__':
    # 测试
    scanner = NASScanner({
        'movie': '/mnt/nas/movie',
        'tvshow': '/mnt/nas/tvshow',
        '4k': '/mnt/nas/4k',
        'movies_cn': '/mnt/nas/movies_cn'
    })
    
    videos = scanner.scan_all()
    
    # 打印统计
    stats = scanner.get_stats()
    print("\n📊 统计:")
    print(f"  总视频数: {stats['total_videos']}")
    print(f"  有字幕: {stats['with_subtitle']}")
    print(f"  无字幕: {stats['without_subtitle']}")
    
    # 搜索示例
    print("\n🔍 搜索 'Blade Runner':")
    results = scanner.find_by_query("Blade Runner")
    for v in results:
        print(f"  - {v.filename}")
        print(f"    路径: {v.path}")
        print(f"    字幕: {'✅' if v.has_subtitle else '❌'}")
