#!/usr/bin/env python3
"""
配置管理模块
"""
import os
from pathlib import Path

# NAS 挂载路径
NAS_PATHS = {
    'movie': '/mnt/nas/movie',
    '4k': '/mnt/nas/4k',
    'tvshow': '/mnt/nas/tvshow',
    'movies_cn': '/mnt/nas/movies_cn'
}

# 字幕搜索源优先级
SUBTITLE_SOURCES = [
    {'name': 'subhd', 'enabled': True, 'priority': 1},
    {'name': 'opensubtitles', 'enabled': True, 'priority': 2},
    {'name': 'zimuku', 'enabled': False, 'priority': 3},  # 备用
]

# 字幕格式优先级 (数值越小优先级越高)
FORMAT_PRIORITY = {
    '.ass': 1,
    '.ssa': 2,
    '.srt': 3,
    '.sub': 4,
    '.idx': 5,
    '.txt': 6
}

# 语言优先级 (数值越小优先级越高)
LANGUAGE_PRIORITY = {
    '简英双语': 1,
    '中英双语': 1,
    '简体双语': 1,
    '繁英双语': 2,
    '繁体双语': 2,
    '简体中文': 3,
    '简体': 3,
    '中文': 3,
    '繁体中文': 4,
    '繁体': 4,
    'English': 5,
    '英语': 5,
}

# 视频文件扩展名
VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.flv', '.m4v', '.ts'}

# 字幕组/发布组权重（用于匹配同组字幕）
RELEASE_GROUP_WEIGHT = 10

# 分辨率匹配权重
RESOLUTION_WEIGHT = 5

# 年份匹配权重
YEAR_WEIGHT = 8
