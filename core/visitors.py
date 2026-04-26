"""
访客统计模块 - 识别和统计不同访问者
"""

import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import Optional

DATA_DIR = Path(__file__).parent.parent / "data"
VISITORS_FILE = DATA_DIR / "visitors.json"


class VisitorStats:
    """访客统计器"""
    
    def __init__(self):
        self.data = self._load()
    
    def _load(self) -> dict:
        """加载数据"""
        if VISITORS_FILE.exists():
            try:
                with open(VISITORS_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        
        return {
            "visitors": {},      # user_id -> visitor_info
            "total_count": 0,    # 总访问次数
            "unique_count": 0,   # 独立访客数
            "platform_stats": {}, # 各平台统计
            "daily_stats": {},   # 每日统计
            "last_updated": None
        }
    
    def _save(self):
        """保存数据"""
        self.data["last_updated"] = datetime.now().isoformat()
        VISITORS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(VISITORS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
    
    def record_visit(self, user_id: str, platform: str, user_name: str = None, user_info: dict = None) -> dict:
        """
        记录一次访问
        
        Args:
            user_id: 用户ID
            platform: 平台 (telegram/lark/web)
            user_name: 用户名/昵称
            user_info: 额外用户信息
        
        Returns:
            当前访客信息
        """
        now = datetime.now()
        date_key = now.strftime("%Y-%m-%d")
        time_key = now.strftime("%Y-%m-%d %H:%M:%S")
        
        # 更新总访问次数
        self.data["total_count"] += 1
        
        # 初始化平台统计
        if platform not in self.data["platform_stats"]:
            self.data["platform_stats"][platform] = {
                "total": 0,
                "unique": 0,
                "last_visit": None
            }
        
        # 初始化日期统计
        if date_key not in self.data["daily_stats"]:
            self.data["daily_stats"][date_key] = {
                "total": 0,
                "unique": set(),
                "platforms": defaultdict(int)
            }
        
        # 更新每日统计
        self.data["daily_stats"][date_key]["total"] += 1
        self.data["daily_stats"][date_key]["platforms"][platform] += 1
        
        # 判断是否是新访客
        is_new = user_id not in self.data["visitors"]
        
        if is_new:
            # 新访客
            self.data["unique_count"] += 1
            self.data["visitors"][user_id] = {
                "user_id": user_id,
                "platform": platform,
                "user_name": user_name,
                "first_visit": time_key,
                "last_visit": time_key,
                "visit_count": 1,
                "recent_platforms": [platform],
                "extra_info": user_info or {},
                "messages_count": 1,
                "last_message_time": time_key
            }
            self.data["platform_stats"][platform]["unique"] += 1
        else:
            # 老访客
            visitor = self.data["visitors"][user_id]
            visitor["last_visit"] = time_key
            visitor["visit_count"] += 1
            visitor["messages_count"] += 1
            visitor["last_message_time"] = time_key
            
            # 记录最近的平台
            if platform not in visitor["recent_platforms"]:
                visitor["recent_platforms"].append(platform)
                if len(visitor["recent_platforms"]) > 5:
                    visitor["recent_platforms"].pop(0)
            
            # 更新平台信息
            if visitor["platform"] != platform:
                visitor["platform"] = platform
            
            # 更新用户信息
            if user_name and not visitor.get("user_name"):
                visitor["user_name"] = user_name
            if user_info:
                visitor["extra_info"].update(user_info)
        
        # 更新平台统计
        self.data["platform_stats"][platform]["total"] += 1
        self.data["platform_stats"][platform]["last_visit"] = time_key
        
        # 更新每日独立访客
        self.data["daily_stats"][date_key]["unique"].add(user_id)
        
        # 转换 set 为 list 以便JSON序列化
        self.data["daily_stats"][date_key]["unique"] = list(self.data["daily_stats"][date_key]["unique"])
        
        self._save()
        
        return self.data["visitors"][user_id]
    
    def record_message(self, user_id: str, message_length: int = 0):
        """记录用户发送的消息"""
        if user_id in self.data["visitors"]:
            self.data["visitors"][user_id]["messages_count"] += 1
            if message_length > 0:
                if "total_chars" not in self.data["visitors"][user_id]:
                    self.data["visitors"][user_id]["total_chars"] = 0
                self.data["visitors"][user_id]["total_chars"] += message_length
            self._save()
    
    def get_summary(self) -> dict:
        """获取统计摘要"""
        # 转换 set 为 list
        for date_key in self.data["daily_stats"]:
            if isinstance(self.data["daily_stats"][date_key]["unique"], set):
                self.data["daily_stats"][date_key]["unique"] = list(self.data["daily_stats"][date_key]["unique"])
        
        return {
            "总访问次数": self.data["total_count"],
            "独立访客数": self.data["unique_count"],
            "平台分布": self.data["platform_stats"],
            "最近30天统计": self._get_recent_stats(30),
            "最后更新": self.data["last_updated"]
        }
    
    def get_visitor_list(self, limit: int = 50) -> list:
        """获取访客列表（按最近访问排序）"""
        visitors = list(self.data["visitors"].values())
        visitors.sort(key=lambda x: x["last_visit"], reverse=True)
        return visitors[:limit]
    
    def get_visitor(self, user_id: str) -> Optional[dict]:
        """获取指定访客信息"""
        return self.data["visitors"].get(user_id)
    
    def get_today_stats(self) -> dict:
        """获取今日统计"""
        today = datetime.now().strftime("%Y-%m-%d")
        today_stats = self.data["daily_stats"].get(today, {
            "total": 0,
            "unique": 0,
            "platforms": {}
        })
        
        if isinstance(today_stats.get("unique"), set):
            today_stats["unique"] = len(today_stats["unique"])
        elif isinstance(today_stats.get("unique"), list):
            today_stats["unique"] = len(today_stats["unique"])
        
        return today_stats
    
    def _get_recent_stats(self, days: int) -> dict:
        """获取最近N天的统计"""
        result = {}
        today = datetime.now()
        
        for i in range(days):
            date = (today - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
            if date in self.data["daily_stats"]:
                stats = self.data["daily_stats"][date].copy()
                if isinstance(stats.get("unique"), set):
                    stats["unique"] = len(stats["unique"])
                elif isinstance(stats.get("unique"), list):
                    stats["unique"] = len(stats["unique"])
                result[date] = stats
        
        return result


# 全局实例
_visitor_stats: Optional[VisitorStats] = None


def get_visitor_stats() -> VisitorStats:
    """获取访客统计实例"""
    global _visitor_stats
    if _visitor_stats is None:
        _visitor_stats = VisitorStats()
    return _visitor_stats


def record_visit(user_id: str, platform: str = "unknown", user_name: str = None, user_info: dict = None) -> dict:
    """快捷函数：记录访问"""
    return get_visitor_stats().record_visit(user_id, platform, user_name, user_info)


def get_visitor_summary() -> dict:
    """快捷函数：获取统计摘要"""
    return get_visitor_stats().get_summary()


def get_visitor_list(limit: int = 50) -> list:
    """快捷函数：获取访客列表"""
    return get_visitor_stats().get_visitor_list(limit)
