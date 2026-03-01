#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字幕下载助手 - 主程序
智能匹配 NAS 视频文件，自动下载最佳字幕
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Optional, List

# 导入模块
from video_parser import VideoFilenameParser, VideoInfo
from nas_scanner import NASScanner, VideoFile
from subhd_downloader import SubHDDownloader, SubtitleInfo


class SubtitleAssistant:
    """字幕下载助手"""
    
    def __init__(self, config_file: str = None):
        """初始化助手"""
        self.config = self._load_config(config_file)
        self.scanner = NASScanner(self.config['nas_paths'])
        self.downloader = SubHDDownloader(self.config.get('subtitle_cache', './subtitles'))
        self.parser = VideoFilenameParser()
        
        # 加载已有索引
        index_file = self.config.get('index_file', './video_index.json')
        if os.path.exists(index_file):
            self.scanner.load_index(index_file)
    
    def _load_config(self, config_file: str = None) -> dict:
        """加载配置"""
        default_config = {
            'nas_paths': {
                'movie': '/mnt/nas/movie',
                'tvshow': '/mnt/nas/tvshow',
                '4k': '/mnt/nas/4k',
                'movies_cn': '/mnt/nas/movies_cn'
            },
            'subtitle_cache': './subtitles',
            'index_file': './video_index.json',
            'lang_priority': ['简体,英语', '繁体,英语', '双语', '简体中文', '繁体中文'],
            'format_priority': ['ASS', 'SSA', 'SRT']
        }
        
        if config_file and os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                default_config.update(user_config)
        
        return default_config
    
    def scan_nas(self, save_index: bool = True):
        """扫描 NAS 视频文件"""
        print("🚀 开始扫描 NAS...")
        self.scanner.scan_all()
        
        if save_index:
            self.scanner.save_index(self.config['index_file'])
        
        # 打印统计
        stats = self.scanner.get_stats()
        print("\n📊 扫描结果:")
        print(f"  总视频数: {stats['total_videos']}")
        print(f"  有字幕: {stats['with_subtitle']} ✅")
        print(f"  无字幕: {stats['without_subtitle']} ❌")
        print("\n按文件夹:")
        for folder, data in stats['by_folder'].items():
            print(f"  {folder}: {data['total']} 个 (有字幕: {data['with_subtitle']})")
    
    def find_video(self, query: str) -> List[VideoFile]:
        """查找视频文件"""
        results = self.scanner.find_by_query(query)
        return results
    
    def download_subtitle(self, video: VideoFile, auto_select: bool = False) -> bool:
        """
        为指定视频下载字幕
        
        Args:
            video: 视频文件信息
            auto_select: 是否自动选择最佳字幕（不交互）
        
        Returns:
            是否成功
        """
        print(f"\n🎬 处理: {video.filename}")
        print(f"   路径: {video.path}")
        
        if video.has_subtitle:
            print(f"   ⚠️ 该视频已有字幕，跳过")
            return False
        
        # 构建搜索词
        search_query = video.info.get_search_query()
        print(f"   搜索词: {search_query}")
        
        # 搜索字幕
        video_info_dict = {
            'resolution': video.info.resolution,
            'source': video.info.source,
            'codec': video.info.codec,
            'group': video.info.group
        }
        
        subtitles = self.downloader.search(search_query, video_info_dict)
        
        if not subtitles:
            print("   ❌ 未找到字幕")
            return False
        
        # 显示前10个结果
        print(f"\n📋 找到 {len(subtitles)} 个字幕:")
        for i, sub in enumerate(subtitles[:10], 1):
            score = sub.get_score(self.config['lang_priority'])
            match_mark = "🎯" if sub.source_match else "  "
            print(f"{match_mark} [{i}] {sub.title[:45]}...")
            print(f"      语言: {', '.join(sub.langs)} | 格式: {sub.format} | 评分: {score}")
        
        # 选择字幕
        if auto_select:
            selected = subtitles[0]
            print(f"\n✅ 自动选择: {selected.title[:40]}...")
        else:
            try:
                choice = input(f"\n请选择字幕编号 (1-{min(len(subtitles), 10)}), 或按 Enter 跳过: ").strip()
                if not choice:
                    return False
                idx = int(choice) - 1
                if idx < 0 or idx >= min(len(subtitles), 10):
                    print("❌ 无效选择")
                    return False
                selected = subtitles[idx]
            except ValueError:
                print("❌ 请输入数字")
                return False
        
        # 下载字幕
        video_stem = Path(video.path).stem
        zip_path = self.downloader.download(selected, output_name=video_stem)
        
        if not zip_path:
            return False
        
        # 解压并移动到视频目录
        success = self._process_downloaded_subtitle(zip_path, video, selected)
        
        return success
    
    def _process_downloaded_subtitle(self, zip_path: Path, video: VideoFile, subtitle: SubtitleInfo) -> bool:
        """处理下载的字幕文件"""
        import zipfile
        
        video_dir = Path(video.path).parent
        video_stem = Path(video.path).stem
        
        try:
            # 解压
            extract_dir = zip_path.parent / zip_path.stem
            extract_dir.mkdir(exist_ok=True)
            
            with zipfile.ZipFile(zip_path, 'r') as zf:
                zf.extractall(extract_dir)
            
            # 查找字幕文件
            subtitle_exts = ['.ass', '.ssa', '.srt']
            found_subs = []
            for ext in subtitle_exts:
                found_subs.extend(extract_dir.glob(f'*{ext}'))
                found_subs.extend(extract_dir.glob(f'**/*{ext}'))  # 递归查找
            
            if not found_subs:
                print("   ⚠️ 压缩包中未找到字幕文件")
                return False
            
            # 选择最佳字幕文件（通常最大的那个，或者匹配语言的）
            best_sub = max(found_subs, key=lambda p: p.stat().st_size)
            
            # 确定目标文件名
            target_ext = best_sub.suffix.lower()
            if subtitle.format == 'ASS' and target_ext != '.ass':
                # 如果期望 ASS 但实际是其他格式，保持原样
                pass
            
            target_path = video_dir / f"{video_stem}{target_ext}"
            
            # 复制到视频目录
            import shutil
            shutil.copy2(best_sub, target_path)
            
            print(f"   ✅ 字幕已保存: {target_path}")
            
            # 清理临时文件
            zip_path.unlink()
            shutil.rmtree(extract_dir)
            
            return True
            
        except Exception as e:
            print(f"   ❌ 处理字幕失败: {e}")
            return False
    
    def batch_download(self, folder: str = None, auto_select: bool = False):
        """
        批量下载字幕
        
        Args:
            folder: 指定文件夹类型 (movie/tvshow/4k/movies_cn)，None表示全部
            auto_select: 是否自动选择
        """
        videos = self.scanner.videos
        
        if folder:
            videos = [v for v in videos if v.folder == folder]
        
        # 只处理没有字幕的视频
        videos_without_sub = [v for v in videos if not v.has_subtitle]
        
        print(f"\n🎯 批量下载: {len(videos_without_sub)} 个视频需要字幕")
        
        success_count = 0
        fail_count = 0
        skip_count = 0
        
        for i, video in enumerate(videos_without_sub, 1):
            print(f"\n[{i}/{len(videos_without_sub)}]")
            
            if self.download_subtitle(video, auto_select=auto_select):
                success_count += 1
            else:
                fail_count += 1
            
            # 每处理5个暂停一下，避免请求过快
            if i % 5 == 0 and i < len(videos_without_sub):
                print("\n⏳ 休息一下...")
                import time
                time.sleep(2)
        
        print(f"\n📊 完成!")
        print(f"  成功: {success_count}")
        print(f"  失败: {fail_count}")
        print(f"  跳过: {skip_count}")


def main():
    parser = argparse.ArgumentParser(description='字幕下载助手')
    parser.add_argument('--config', '-c', help='配置文件路径')
    parser.add_argument('--scan', action='store_true', help='扫描 NAS')
    parser.add_argument('--find', '-f', help='查找视频文件')
    parser.add_argument('--download', '-d', help='为指定视频下载字幕（输入关键词）')
    parser.add_argument('--batch', '-b', action='store_true', help='批量下载')
    parser.add_argument('--folder', choices=['movie', 'tvshow', '4k', 'movies_cn'], help='指定文件夹')
    parser.add_argument('--auto', '-a', action='store_true', help='自动选择最佳字幕')
    
    args = parser.parse_args()
    
    # 初始化助手
    assistant = SubtitleAssistant(args.config)
    
    if args.scan:
        assistant.scan_nas()
    
    elif args.find:
        results = assistant.find_video(args.find)
        print(f"\n🔍 找到 {len(results)} 个结果:")
        for v in results:
            print(f"\n  📁 {v.folder}")
            print(f"     文件: {v.filename}")
            print(f"     标题: {v.info.title}")
            print(f"     年份: {v.info.year}")
            print(f"     字幕: {'✅' if v.has_subtitle else '❌'}")
    
    elif args.download:
        results = assistant.find_video(args.download)
        if not results:
            print("❌ 未找到匹配的视频")
            return
        
        print(f"找到 {len(results)} 个匹配视频:")
        for i, v in enumerate(results, 1):
            print(f"{i}. {v.filename}")
        
        if len(results) == 1:
            assistant.download_subtitle(results[0], auto_select=args.auto)
        else:
            try:
                choice = input("请选择视频编号: ").strip()
                idx = int(choice) - 1
                if 0 <= idx < len(results):
                    assistant.download_subtitle(results[idx], auto_select=args.auto)
            except ValueError:
                print("❌ 无效输入")
    
    elif args.batch:
        assistant.batch_download(folder=args.folder, auto_select=args.auto)
    
    else:
        # 交互模式
        print("🎬 字幕下载助手")
        print("=" * 50)
        
        # 检查是否有索引
        if not assistant.scanner.videos:
            print("\n首次使用，需要先扫描 NAS...")
            assistant.scan_nas()
        
        while True:
            print("\n选项:")
            print("1. 扫描 NAS")
            print("2. 查找视频")
            print("3. 下载字幕")
            print("4. 批量下载")
            print("0. 退出")
            
            choice = input("\n请选择: ").strip()
            
            if choice == '1':
                assistant.scan_nas()
            
            elif choice == '2':
                query = input("输入搜索关键词: ").strip()
                if query:
                    results = assistant.find_video(query)
                    print(f"\n找到 {len(results)} 个结果")
                    for v in results[:10]:
                        print(f"  - {v.filename}")
            
            elif choice == '3':
                query = input("输入视频名称: ").strip()
                if query:
                    results = assistant.find_video(query)
                    if results:
                        assistant.download_subtitle(results[0])
                    else:
                        print("未找到视频")
            
            elif choice == '4':
                folder = input("指定文件夹 (movie/tvshow/4k/movies_cn/全部): ").strip()
                if folder == '全部':
                    folder = None
                auto = input("自动选择最佳字幕? (y/n): ").strip().lower() == 'y'
                assistant.batch_download(folder=folder, auto_select=auto)
            
            elif choice == '0':
                break


if __name__ == '__main__':
    main()
