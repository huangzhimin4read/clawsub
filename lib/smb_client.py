#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SMB 客户端 - 用于访问无法挂载的共享文件夹（如 Public）
使用 smbprotocol 库直接通过 SMB 协议访问文件
"""

import os
from pathlib import Path
from typing import List, Dict, Optional, Iterator
from dataclasses import dataclass

# 尝试导入 smbprotocol
try:
    from smbprotocol.connection import Connection
    from smbprotocol.session import Session
    from smbprotocol.tree import TreeConnect
    from smbprotocol.open import Open, CreateDisposition, FilePipePrinterAccessMask
    SMBPROTOCOL_AVAILABLE = True
except ImportError:
    SMBPROTOCOL_AVAILABLE = False
    print("⚠️ smbprotocol 未安装，使用备用方案")

from video_parser import VideoFilenameParser, VideoInfo


@dataclass
class RemoteVideoFile:
    """远程视频文件"""
    share: str          # 共享名 (Public/Multimedia等)
    path: str           # 完整路径
    filename: str       # 文件名
    size: int           # 文件大小
    info: VideoInfo     # 解析后的信息
    is_folder: bool = False  # 是否为文件夹（蓝光原盘）
    folder_name: str = ""    # 如果是文件夹，记录文件夹名


class NASMBClient:
    """NAS SMB 客户端"""
    
    VIDEO_EXTENSIONS = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m2ts', '.ts', '.iso'}
    
    def __init__(self, server: str, username: str, password: str):
        self.server = server
        self.username = username
        self.password = password
        self.parser = VideoFilenameParser()
        self._use_smbclient = not SMBPROTOCOL_AVAILABLE
    
    def scan_share(self, share_name: str, max_depth: int = 3) -> List[RemoteVideoFile]:
        """
        扫描指定共享文件夹
        
        Args:
            share_name: 共享名 (如 'Public')
            max_depth: 最大递归深度
        """
        if self._use_smbclient:
            return self._scan_with_smbclient(share_name, max_depth)
        else:
            return self._scan_with_smbprotocol(share_name, max_depth)
    
    def _scan_with_smbclient(self, share_name: str, max_depth: int) -> List[RemoteVideoFile]:
        """使用 smbclient CLI 扫描"""
        import subprocess
        import re
        
        videos = []
        
        # 构建 smbclient 命令
        cmd = [
            'smbclient', f'//{self.server}/{share_name}',
            '-U', f'{self.username}%{self.password}',
            '-c', 'recurse; ls'
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            lines = result.stdout.split('\n')
            
            current_dir = ''
            for line in lines:
                line = line.strip()
                
                # 检测目录变化
                if line.startswith('\\'):
                    current_dir = line.strip('\\')
                    continue
                
                # 解析文件行
                # 格式: "filename              N    size  date time"
                match = re.match(r'^(.+?)\s+(N|D)\s+(\d+)\s+\w{3}\s+\w{3}\s+\d+', line)
                if match:
                    filename = match.group(1).strip()
                    file_type = match.group(2)
                    size = int(match.group(3))
                    
                    # 只处理视频文件
                    if file_type == 'N' and size > 100000000:  # > 100MB
                        ext = Path(filename).suffix.lower()
                        if ext in self.VIDEO_EXTENSIONS:
                            full_path = f"{current_dir}/{filename}" if current_dir else filename
                            
                            info = self.parser.parse(filename)
                            video = RemoteVideoFile(
                                share=share_name,
                                path=full_path,
                                filename=filename,
                                size=size,
                                info=info
                            )
                            videos.append(video)
            
        except Exception as e:
            print(f"❌ 扫描失败: {e}")
        
        return videos
    
    def _scan_with_smbprotocol(self, share_name: str, max_depth: int) -> List[RemoteVideoFile]:
        """使用 smbprotocol 库扫描（更可靠但需要安装依赖）"""
        videos = []
        
        try:
            connection = Connection(uuid.uuid4(), self.server, 445)
            connection.connect()
            
            session = Session(connection, self.username, self.password)
            session.connect()
            
            tree = TreeConnect(session, f"\\\\{self.server}\\{share_name}")
            tree.connect()
            
            # 递归扫描
            def scan_directory(path: str, depth: int):
                if depth > max_depth:
                    return
                
                try:
                    dir_open = Open(tree, path)
                    dir_open.create(
                        impersonation_level=ImpersonationLevel.Impersonation,
                        desired_access=FilePipePrinterAccessMask.GENERIC_READ,
                        file_attributes=0,
                        share_access=ShareAccess.FILE_SHARE_READ,
                        create_disposition=CreateDisposition.FILE_OPEN,
                        create_options=0
                    )
                    
                    for entry in dir_open.query_directory('*'):
                        filename = entry['file_name'].get_value().decode('utf-16-le')
                        
                        if filename in ['.', '..']:
                            continue
                        
                        is_dir = entry['file_attributes'].get_value() & FileAttributes.FILE_ATTRIBUTE_DIRECTORY
                        size = entry['end_of_file'].get_value()
                        
                        full_path = f"{path}/{filename}" if path else filename
                        
                        if is_dir:
                            scan_directory(full_path, depth + 1)
                        else:
                            # 检查是否是视频文件
                            ext = Path(filename).suffix.lower()
                            if ext in self.VIDEO_EXTENSIONS and size > 100000000:
                                info = self.parser.parse(filename)
                                video = RemoteVideoFile(
                                    share=share_name,
                                    path=full_path,
                                    filename=filename,
                                    size=size,
                                    info=info
                                )
                                videos.append(video)
                    
                    dir_open.close()
                    
                except Exception as e:
                    pass  # 忽略访问错误
            
            scan_directory('', 0)
            
            tree.disconnect()
            session.disconnect()
            connection.disconnect()
            
        except Exception as e:
            print(f"❌ SMB 连接失败: {e}")
            # 回退到 smbclient
            return self._scan_with_smbclient(share_name, max_depth)
        
        return videos
    
    def download_subtitle_to_share(self, share_name: str, video_path: str, subtitle_data: bytes, subtitle_ext: str = '.ass') -> bool:
        """
        上传字幕到共享文件夹
        
        注意：由于 SMB 写入权限问题，这里只是演示接口
        实际使用时可能需要其他方式（如本地挂载后复制）
        """
        print(f"📤 保存字幕到 //{self.server}/{share_name}/{video_path}{subtitle_ext}")
        print("   ⚠️ 注意：需要通过挂载点保存字幕文件")
        return False


if __name__ == '__main__':
    # 测试扫描 Public
    client = NASMBClient(
        server='192.168.10.10',
        username='admin',
        password='Jiangxiu9799!'
    )
    
    print("🔍 扫描 Public 共享...")
    videos = client.scan_share('Public', max_depth=2)
    
    print(f"\n找到 {len(videos)} 个视频文件:\n")
    for v in videos[:20]:
        size_gb = v.size / (1024**3)
        print(f"📁 {v.share}/{v.path}")
        print(f"   大小: {size_gb:.2f} GB")
        print(f"   标题: {v.info.title}")
        print(f"   年份: {v.info.year}")
        print()
