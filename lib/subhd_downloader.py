#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SubHD.tv 字幕下载器
支持搜索、筛选、下载字幕
"""

import re
import json
import urllib.request
import urllib.parse
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SubtitleInfo:
    """字幕信息"""
    id: str                     # 字幕ID
    title: str                  # 标题/版本
    link: str                   # 详情页链接
    langs: List[str]            # 语言列表
    group: str                  # 发布组
    format: str                 # 格式 (ASS/SRT)
    rating: str                 # 评分/下载数
    resolution: Optional[str] = None  # 分辨率匹配
    source_match: bool = False  # 是否匹配来源
    
    def get_score(self, preferred_langs: List[str], preferred_format: str = 'ASS') -> int:
        """
        计算匹配分数（越高越好）
        
        优先级：
        1. 语言匹配度
        2. 格式偏好 (ASS > SRT)
        3. 分辨率匹配
        4. 来源匹配
        """
        score = 0
        
        # 语言评分 (最高50分)
        lang_str = ','.join(self.langs)
        for i, lang in enumerate(preferred_langs):
            if lang in lang_str:
                score += 50 - i * 10
                break
        
        # 格式评分 (最高30分)
        if self.format.upper() == preferred_format.upper():
            score += 30
        elif self.format.upper() == 'SRT':
            score += 15
        
        # 分辨率匹配 (10分)
        if self.resolution:
            score += 10
        
        # 来源匹配 (10分)
        if self.source_match:
            score += 10
        
        return score


class SubHDDownloader:
    """SubHD 字幕下载器"""
    
    BASE_URL = "https://subhd.tv"
    SEARCH_URL = "https://subhd.tv/search0/{}"
    DOWNLOAD_API = "https://subhd.tv/ajax/down_ajax"
    
    # 语言优先级（从高到低）
    LANG_PRIORITY = [
        '简体,英语',      # 简英双语
        '繁体,英语',      # 繁英双语
        '双语',           # 其他双语
        '简体中文',
        '繁体中文',
        '中英',
        '英文',
    ]
    
    # 格式优先级
    FORMAT_PRIORITY = ['ASS', 'SSA', 'SRT']
    
    HEADERS = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.8,en-US;q=0.5,en;q=0.3',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0'
    }
    
    def __init__(self, output_dir: str = "./subtitles"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.cookie_jar = {}
    
    def _request(self, url: str, method: str = 'GET', data: Dict = None, 
                 headers: Dict = None, timeout: int = 30) -> str:
        """发送 HTTP 请求"""
        req_headers = self.HEADERS.copy()
        if headers:
            req_headers.update(headers)
        
        # 添加 cookie
        if self.cookie_jar:
            cookie_str = '; '.join([f"{k}={v}" for k, v in self.cookie_jar.items()])
            req_headers['Cookie'] = cookie_str
        
        if method == 'POST' and data:
            data_bytes = urllib.parse.urlencode(data).encode('utf-8')
            req = urllib.request.Request(url, data=data_bytes, method='POST')
        else:
            req = urllib.request.Request(url, method=method)
        
        for key, value in req_headers.items():
            req.add_header(key, value)
        
        with urllib.request.urlopen(req, timeout=timeout) as response:
            # 保存 cookie
            if 'Set-Cookie' in response.headers:
                cookies = response.headers['Set-Cookie']
                for cookie in cookies.split(','):
                    if '=' in cookie:
                        parts = cookie.strip().split(';')[0].split('=')
                        if len(parts) == 2:
                            self.cookie_jar[parts[0]] = parts[1]
            
            return response.read().decode('utf-8', errors='ignore')
    
    def search(self, query: str, video_info: Dict = None) -> List[SubtitleInfo]:
        """
        搜索字幕
        
        Args:
            query: 搜索关键词
            video_info: 视频信息字典，用于匹配筛选
        """
        print(f"🔍 SubHD 搜索: {query}")
        url = self.SEARCH_URL.format(urllib.parse.quote(query))
        
        try:
            html = self._request(url)
        except Exception as e:
            print(f"❌ 搜索失败: {e}")
            return []
        
        subtitles = self._parse_search_results(html, video_info)
        print(f"   找到 {len(subtitles)} 个字幕")
        
        # 按匹配分数排序
        subtitles.sort(key=lambda s: s.get_score(self.LANG_PRIORITY), reverse=True)
        
        return subtitles
    
    def _parse_search_results(self, html: str, video_info: Dict = None) -> List[SubtitleInfo]:
        """解析搜索结果 HTML"""
        subtitles = []
        
        # 查找所有字幕条目 (div.box)
        # 使用正则提取，避免依赖 bs4
        box_pattern = r'<div class="box"[^>]*>(.*?)</div>\s*</div>'
        boxes = re.findall(box_pattern, html, re.DOTALL)
        
        for box in boxes:
            try:
                # 提取标题和链接
                title_match = re.search(r'<div class="d_title"[^>]*>.*?<a[^>]*href="([^"]*)"[^>]*title="([^"]*)"[^>]*>', box, re.DOTALL)
                if not title_match:
                    continue
                
                link = self.BASE_URL + title_match.group(1) if title_match.group(1).startswith('/') else title_match.group(1)
                title = title_match.group(2)
                
                # 清理标题
                if title.startswith('本字幕按 '):
                    title = title.split()[1] if len(title.split()) > 1 else title
                
                # 提取字幕ID
                sub_id = ''
                id_match = re.search(r'/a/(\d+)', link)
                if id_match:
                    sub_id = id_match.group(1)
                
                # 提取语言标签
                langs = []
                lang_matches = re.findall(r'<span class="label[^"]*"[^>]*>([^<]*)</span>', box)
                for lang in lang_matches:
                    lang = lang.strip()
                    if lang and lang != '字幕':
                        langs.append(lang)
                
                # 提取小组信息
                group = ''
                group_match = re.search(r'<div class="d_zu"[^>]*>([^<]*)</div>', box)
                if group_match:
                    group = group_match.group(1).strip()
                
                # 提取评分
                rating = 'N/A'
                rating_match = re.search(r'<div class="d_rating"[^>]*>([^<]*)</div>', box)
                if rating_match:
                    rating = rating_match.group(1).strip()
                
                # 判断格式
                format_type = 'SRT'  # 默认
                if any(ext in title.lower() for ext in ['.ass', 'ass ']):
                    format_type = 'ASS'
                elif any(ext in title.lower() for ext in ['.ssa', 'ssa ']):
                    format_type = 'SSA'
                
                # 检查是否与视频信息匹配
                resolution_match = None
                source_match = False
                
                if video_info:
                    # 分辨率匹配
                    if video_info.get('resolution'):
                        res = video_info['resolution'].lower()
                        if res in title.lower():
                            resolution_match = video_info['resolution']
                    
                    # 来源匹配
                    if video_info.get('source'):
                        src = video_info['source'].lower()
                        if src in title.lower():
                            source_match = True
                    
                    # 发布组匹配
                    if video_info.get('group') and group:
                        if video_info['group'].lower() in group.lower():
                            source_match = True
                
                subtitle = SubtitleInfo(
                    id=sub_id,
                    title=title,
                    link=link,
                    langs=langs,
                    group=group,
                    format=format_type,
                    rating=rating,
                    resolution=resolution_match,
                    source_match=source_match
                )
                
                subtitles.append(subtitle)
                
            except Exception as e:
                continue
        
        return subtitles
    
    def download(self, subtitle: SubtitleInfo, output_name: str = None) -> Optional[Path]:
        """
        下载字幕
        
        Args:
            subtitle: 字幕信息
            output_name: 输出文件名（不含扩展名）
        
        Returns:
            下载的文件路径
        """
        print(f"📥 下载字幕: {subtitle.title[:50]}...")
        
        try:
            # 访问详情页获取下载参数
            html = self._request(subtitle.link)
            
            # 提取 sid 和 dtoken
            sid_match = re.search(r'sid=["\']([^"\']+)["\']', html)
            dtoken_match = re.search(r'dtoken=["\']([^"\']+)["\']', html)
            
            if not sid_match or not dtoken_match:
                # 尝试从 button 标签提取
                btn_match = re.search(
                    r'<button[^>]*btn-danger[^>]*sid=["\']([^"\']+)["\'][^>]*dtoken=["\']([^"\']+)["\']',
                    html, re.DOTALL
                )
                if btn_match:
                    sid = btn_match.group(1)
                    dtoken = btn_match.group(2)
                else:
                    print("❌ 未找到下载参数")
                    return None
            else:
                sid = sid_match.group(1)
                dtoken = dtoken_match.group(1)
            
            # 请求下载链接
            headers = {
                'Accept': 'application/json, text/javascript, */*; q=0.01',
                'X-Requested-With': 'XMLHttpRequest',
                'Referer': subtitle.link
            }
            
            data = {'sub_id': sid, 'dtoken': dtoken}
            response = self._request(self.DOWNLOAD_API, method='POST', data=data, headers=headers)
            
            result = json.loads(response)
            if not result.get('success'):
                print(f"❌ 下载请求失败: {result.get('msg', '未知错误')}")
                return None
            
            download_url = result.get('url')
            if not download_url:
                print("❌ 未获取到下载链接")
                return None
            
            # 下载文件
            print(f"⬇️ 正在下载...")
            file_data = self._request(download_url, timeout=60)
            
            # 确定文件名
            if output_name:
                filename = f"{output_name}.zip"
            else:
                filename = f"subhd_{subtitle.id}.zip"
            
            filepath = self.output_dir / filename
            
            with open(filepath, 'wb') as f:
                if isinstance(file_data, str):
                    f.write(file_data.encode('utf-8', errors='ignore'))
                else:
                    f.write(file_data)
            
            print(f"✅ 已下载: {filepath}")
            return filepath
            
        except Exception as e:
            print(f"❌ 下载失败: {e}")
            return None
    
    def find_best_subtitle(self, query: str, video_info: Dict = None) -> Optional[SubtitleInfo]:
        """
        查找最佳匹配的字幕
        
        Returns:
            最佳字幕信息，如果没有找到则返回 None
        """
        subtitles = self.search(query, video_info)
        
        if not subtitles:
            return None
        
        # 已经按分数排序，返回第一个
        best = subtitles[0]
        print(f"🎯 最佳匹配: {best.title[:50]}...")
        print(f"   语言: {', '.join(best.langs)}")
        print(f"   格式: {best.format}")
        
        return best


if __name__ == '__main__':
    # 测试
    downloader = SubHDDownloader()
    
    # 搜索示例
    subtitles = downloader.search("Blade Runner 2049", {
        'resolution': '2160p',
        'source': 'BluRay',
        'group': 'SWTYBLZ'
    })
    
    if subtitles:
        print("\n📋 前5个结果:")
        for i, sub in enumerate(subtitles[:5], 1):
            score = sub.get_score(SubHDDownloader.LANG_PRIORITY)
            print(f"{i}. [{score}分] {sub.title[:40]}...")
            print(f"   语言: {', '.join(sub.langs)} | 格式: {sub.format}")
