"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。
签发档等固定路径路由须排在通用资源路由之前注册。"""
from __future__ import annotations

from app.routers import guarantee, resource

ROUTERS = [guarantee, resource]
