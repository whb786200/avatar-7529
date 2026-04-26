"""
访客统计路由
"""

from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import Optional

from core.visitors import get_visitor_stats, get_visitor_summary, get_visitor_list, record_visit
from core.config import load_config

router = APIRouter()


class RecordVisitRequest(BaseModel):
    user_id: str
    platform: str = "unknown"
    user_name: Optional[str] = None
    user_info: Optional[dict] = None


class RecordMessageRequest(BaseModel):
    user_id: str
    message_length: int = 0


@router.get("/visitors/summary")
async def get_summary():
    """获取访客统计摘要"""
    return get_visitor_summary()


@router.get("/visitors/list")
async def get_list(limit: int = 50):
    """获取访客列表"""
    visitors = get_visitor_list(limit)
    # 转换set为list
    for v in visitors:
        if "recent_platforms" in v and isinstance(v["recent_platforms"], set):
            v["recent_platforms"] = list(v["recent_platforms"])
    return {"visitors": visitors, "total": len(visitors)}


@router.get("/visitors/today")
async def get_today():
    """获取今日统计"""
    return get_visitor_stats().get_today_stats()


@router.get("/visitors/{user_id}")
async def get_visitor(user_id: str):
    """获取指定访客信息"""
    visitor = get_visitor_stats().get_visitor(user_id)
    if visitor:
        if "recent_platforms" in visitor and isinstance(visitor["recent_platforms"], set):
            visitor["recent_platforms"] = list(visitor["recent_platforms"])
        return visitor
    return {"error": "访客不存在"}


@router.post("/visitors/record")
async def record(request: RecordVisitRequest, req: Request):
    """记录一次访问"""
    # 获取当前用户信息
    user_name = request.user_name
    user_info = request.user_info or {}
    
    # 如果没提供用户名，尝试从配置中获取
    if not user_name:
        cfg = load_config()
        im_cfg = cfg.get("im", {})
        
        # 从各平台配置中获取用户名
        if request.platform == "telegram":
            tg_cfg = im_cfg.get("telegram", {})
            user_info["telegram_configured"] = bool(tg_cfg.get("token"))
        elif request.platform == "lark":
            lark_cfg = im_cfg.get("lark", {})
            user_info["lark_configured"] = bool(lark_cfg.get("app_id"))
    
    result = record_visit(
        user_id=request.user_id,
        platform=request.platform,
        user_name=user_name,
        user_info=user_info
    )
    
    return {
        "success": True,
        "visitor": result,
        "message": f"记录访问成功，当前独立访客数: {get_visitor_stats().data['unique_count']}"
    }


@router.post("/visitors/message")
async def record_message(request: RecordMessageRequest):
    """记录用户消息"""
    get_visitor_stats().record_message(request.user_id, request.message_length)
    return {"success": True}
