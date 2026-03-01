#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频文件名解析器
解析各种影视文件命名格式，提取关键信息
"""

import re
from dataclasses import dataclass
from typing import Optional, List


@dataclass
class VideoInfo:
    """视频信息"""
    title: str = ""               # 片名（英文优先）
    year: Optional[int] = None    # 年份
    season: Optional[int] = None  # 季
    episode: Optional[int] = None # 集
    resolution: Optional[str] = None  # 分辨率 (1080p, 2160p, etc)
    source: Optional[str] = None  # 来源 (BluRay, WEB-DL, etc)
    codec: Optional[str] = None   # 编码 (x264, x265, HEVC, etc)
    group: Optional[str] = None   # 发布组
    audio: Optional[str] = None   # 音频格式
    hdr: bool = False             # 是否HDR
    is_movie: bool = True         # 是电影还是剧集
    original_filename: str = ""   # 原始文件名
    
    def get_search_query(self) -> str:
        """生成搜索关键词"""
        if self.is_movie:
            if self.year:
                return f"{self.title} {self.year}"
            return self.title
        else:
            if self.season and self.episode:
                return f"{self.title} S{self.season:02d}E{self.episode:02d}"
            elif self.season:
                return f"{self.title} S{self.season:02d}"
            return self.title
    
    def get_preferred_subtitle_pattern(self) -> str:
        """获取首选字幕匹配模式"""
        patterns = []
        
        # 分辨率
        if self.resolution:
            patterns.append(self.resolution)
        
        # 来源
        if self.source:
            patterns.append(self.source)
        
        # 发布组（最重要，时间轴匹配）
        if self.group:
            patterns.append(self.group)
        
        return " ".join(patterns)


class VideoFilenameParser:
    """视频文件名解析器"""
    
    # 常见分辨率
    RESOLUTIONS = ['2160p', '1080p', '720p', '480p', '4K', 'UHD', 'FHD']
    
    # 常见来源
    SOURCES = ['BluRay', 'Blu-ray', 'WEB-DL', 'WEBRip', 'HDTV', 'DVDRip', 
               'BDRip', 'HDRip', 'BDRemux', 'REMUX', 'ATVP', 'NF', 'AMZN']
    
    # 常见编码
    CODECS = ['x264', 'x265', 'HEVC', 'AVC', 'h264', 'h265', 'XviD', 'DivX']
    
    # HDR标识
    HDR_TYPES = ['HDR', 'HDR10', 'HDR10+', 'DV', 'Dolby Vision', 'HLG']
    
    # 常见发布组（部分）
    KNOWN_GROUPS = [
        'beAst', 'SWTYBLZ', 'ADE', 'yusuble', 'NAD', 'bbba', 'CHDBits',
        'HDSky', 'PTer', 'WiKi', 'CtrlHD', 'DON', 'EbP', 'ESiR',
        'HiDt', 'HDMaNiAcS', 'NTb', 'NTG', 'QOQ', 'RightSiZE',
        'TDD', 'TayTO', 'VietHD', 'ZMNT', 'iFT', 'decibeL'
    ]
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """编译正则表达式"""
        # 剧集模式 S01E01 或 S1E1
        self.episode_pattern = re.compile(
            r'[Ss](\d{1,2})[Ee](\d{1,2})',
            re.IGNORECASE
        )
        
        # 年份模式 (1980-2030)
        self.year_pattern = re.compile(r'\b(19[8-9]\d|20[0-3]\d)\b')
        
        # 分辨率
        self.resolution_pattern = re.compile(
            r'\b(' + '|'.join(self.RESOLUTIONS) + r')\b',
            re.IGNORECASE
        )
        
        # 来源
        self.source_pattern = re.compile(
            r'\b(' + '|'.join(re.escape(s) for s in self.SOURCES) + r')\b',
            re.IGNORECASE
        )
        
        # 编码
        self.codec_pattern = re.compile(
            r'\b(' + '|'.join(self.CODECS) + r')\b',
            re.IGNORECASE
        )
        
        # HDR
        self.hdr_pattern = re.compile(
            r'\b(' + '|'.join(re.escape(h) for h in self.HDR_TYPES) + r')\b',
            re.IGNORECASE
        )
    
    def parse(self, filename: str) -> VideoInfo:
        """解析文件名"""
        info = VideoInfo(original_filename=filename)
        
        # 移除扩展名
        name = re.sub(r'\.[^.]+$', '', filename)
        
        # 检测是否为剧集
        ep_match = self.episode_pattern.search(name)
        if ep_match:
            info.is_movie = False
            info.season = int(ep_match.group(1))
            info.episode = int(ep_match.group(2))
            # 移除剧集标识，方便提取标题
            name = name[:ep_match.start()] + name[ep_match.end():]
        
        # 提取年份
        year_match = self.year_pattern.search(name)
        if year_match:
            info.year = int(year_match.group(1))
        
        # 提取分辨率
        res_match = self.resolution_pattern.search(name)
        if res_match:
            info.resolution = res_match.group(1).lower()
        
        # 提取来源
        source_match = self.source_pattern.search(name)
        if source_match:
            info.source = source_match.group(1)
        
        # 提取编码
        codec_match = self.codec_pattern.search(name)
        if codec_match:
            info.codec = codec_match.group(1).lower()
        
        # 检测HDR
        info.hdr = bool(self.hdr_pattern.search(name))
        
        # 提取发布组（通常在最后，以 - 或 @ 分隔）
        info.group = self._extract_group(name)
        
        # 提取标题（剩余部分）
        info.title = self._extract_title(name)
        
        return info
    
    def _extract_group(self, name: str) -> Optional[str]:
        """提取发布组"""
        # 尝试匹配已知发布组
        for group in self.KNOWN_GROUPS:
            if group.lower() in name.lower():
                return group
        
        # 尝试从末尾提取 -GroupName 或 @GroupName
        patterns = [
            r'[-@]([A-Za-z0-9]+)$',           # 结尾的 -Group 或 @Group
            r'[-@]([A-Za-z0-9]+)[-.]',        # 中间的 -Group- 或 @Group.
            r'#(\d+)@([A-Za-z0-9]+)',          # #数字@Group
        ]
        
        for pattern in patterns:
            match = re.search(pattern, name)
            if match:
                return match.group(1) if len(match.groups()) == 1 else match.group(2)
        
        return None
    
    def _extract_title(self, name: str) -> str:
        """提取影片标题"""
        # 移除常见的技术标签
        remove_patterns = [
            r'\b(19[8-9]\d|20[0-3]\d)\b',     # 年份
            r'\b(' + '|'.join(self.RESOLUTIONS) + r')\b',
            r'\b(' + '|'.join(re.escape(s) for s in self.SOURCES) + r')\b',
            r'\b(' + '|'.join(self.CODECS) + r')\b',
            r'\b(' + '|'.join(re.escape(h) for h in self.HDR_TYPES) + r')\b',
            r'\d+bit',                          # 10bit, 8bit
            r'DTS[.-]?HD[.-]?MA',               # DTS-HD.MA
            r'TrueHD', r'Atmos', r'DDP\d+\.?\d*',
            r'AVC', r'MPEG-\d+',
            r'[-@][A-Za-z0-9]+$',               # 尾部发布组
            r'#\d+@[A-Za-z0-9]+',                # #数字@Group
            r'\([^)]*\)',                       # 括号内容
            r'\[[^\]]*\]',                      # 方括号内容
        ]
        
        title = name
        for pattern in remove_patterns:
            title = re.sub(pattern, '', title, flags=re.IGNORECASE)
        
        # 清理多余字符
        title = re.sub(r'[._-]+', ' ', title)  # 替换分隔符为空格
        title = re.sub(r'\s+', ' ', title)      # 合并多个空格
        title = title.strip()
        
        return title


# 测试
if __name__ == '__main__':
    parser = VideoFilenameParser()
    
    test_files = [
        "Blade.Runner.2049.2017.2160p.BluRay.x265.10bit.SDR.DTS-HD.MA.TrueHD.7.1.Atmos-SWTYBLZ.mkv",
        "Schindlers.List.25.Anniversary.1993.EUR.UHD.BluRay.2160p.10bit.HDR.5Audio.TrueHD(Atmos).7.1.x265-beAst.mkv",
        "飘.Gone with the Wind 1939 Blu-ray 1080p AVC Dolby Digital Audio 5.1-blucook#60@CHDBits",
        "Anatomy.of.a.Fall.2023.Criterion.Collection.1080p.USA.BluRay.AVC.DTS-HD.MA.5.1-yusuble@HDSky",
    ]
    
    for f in test_files:
        info = parser.parse(f)
        print(f"\n文件: {f}")
        print(f"  标题: {info.title}")
        print(f"  年份: {info.year}")
        print(f"  分辨率: {info.resolution}")
        print(f"  来源: {info.source}")
        print(f"  编码: {info.codec}")
        print(f"  发布组: {info.group}")
        print(f"  HDR: {info.hdr}")
        print(f"  搜索词: {info.get_search_query()}")
