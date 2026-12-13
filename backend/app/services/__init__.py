"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.expo import ExpoService
from app.services.booth import BoothService
from app.services.contractor import ContractorService
from app.services.drawing import DrawingService
from app.services.entry import EntryService
from app.services.wiring import WiringService
from app.services.exhibit import ExhibitService
from app.services.logistics import LogisticsService
from app.services.node import NodeService
from app.services.safety import SafetyService
from app.services.badge import BadgeService
from app.services.overtime import OvertimeService
from app.services.change import ChangeService
from app.services.review import ReviewService
from app.services.accept import AcceptService
from app.services.dismantle import DismantleService
from app.services.deposit import DepositService
from app.services.buildlog import BuildlogService
from app.services.contact import ContactService
from app.services.notice import NoticeService

SERVICES: dict[str, BaseModuleService] = {
    "expo": ExpoService(),
    "booth": BoothService(),
    "contractor": ContractorService(),
    "drawing": DrawingService(),
    "entry": EntryService(),
    "wiring": WiringService(),
    "exhibit": ExhibitService(),
    "logistics": LogisticsService(),
    "node": NodeService(),
    "safety": SafetyService(),
    "badge": BadgeService(),
    "overtime": OvertimeService(),
    "change": ChangeService(),
    "review": ReviewService(),
    "accept": AcceptService(),
    "dismantle": DismantleService(),
    "deposit": DepositService(),
    "buildlog": BuildlogService(),
    "contact": ContactService(),
    "notice": NoticeService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
