from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class DataCenterInput(BaseModel):
    """机房输入模型"""
    name: str
    level: int
    coordinates: str  # 格式为"经度,纬度"
    backup_time: int  # 备电时长（分钟）
    load_kw: float  # 机房负载（千瓦）
    outage_start: Optional[datetime] = None # 机房停电开始时间
    outage_end: Optional[datetime] = None # 机房停电结束时间

class RouteRequest(BaseModel):
    """路径规划请求模型"""
    api_key: str
    origin: str  # 起点坐标，格式为"经度,纬度"
    data_centers: List[DataCenterInput]
    oil_generators: Optional[List[Dict[str, Any]]] = []  # 油机信息列表
    n: Optional[int] = 1  # 队伍数量，默认为1（单队）
    power_off_start: Optional[datetime] = None  # 停电开始时间，默认为当前时间30分钟后
    power_off_end: Optional[datetime] = None  # 停电结束时间，默认为当前时间2小时后

class PlanVariant(BaseModel):
    """单个规划方案详情"""
    plan_type: str # "security_first" (保障优先) 或 "speed_first" (速度优先)
    plan_name: str # 显示名称，如 "保障优先方案"
    html_output: Optional[str] = None
    datacenter_info: Optional[Dict[str, Any]] = None
    route_info: Optional[List[Dict[str, Any]]] = None

class RouteResponse(BaseModel):
    """路径规划响应模型"""
    success: bool
    message: str
    context_input: Optional[str] = None
    # 兼容旧字段
    html_output: Optional[str] = None
    datacenter_info: Optional[Dict[str, Any]] = None
    route_info: Optional[List[Dict[str, Any]]] = None
    # 新字段：包含多种方案
    plans: Optional[List[PlanVariant]] = None

class MachineRoomInfo(BaseModel):
    """机房信息模型"""
    id: int
    room_name: str
    maintenance_unit: Optional[str] = None
    room_level: Optional[str] = None
    district: Optional[str] = None
    city: Optional[str] = None

class PaginationRequest(BaseModel):
    """分页请求模型"""
    page: int = 1  # 页码，从1开始
    page_size: int = 20  # 每页数量，默认20条
    search: Optional[str] = None  # 搜索关键词（可选）

class MaintenanceUnitInfo(BaseModel):
    """维护单位信息模型"""
    maintenance_unit: str
    district: str
    city: str
    room_count: int  # 该维护单位负责的机房数量

class PaginatedResponse(BaseModel):
    """分页响应模型"""
    success: bool = True
    message: str
    data: List[MachineRoomInfo]
    total: int  # 总记录数
    page: int  # 当前页码
    page_size: int  # 每页数量
    total_pages: int  # 总页数

class MaintenanceUnitResponse(BaseModel):
    """维护单位分页响应模型"""
    success: bool = True
    message: str
    data: List[MaintenanceUnitInfo]
    total: int
    page: int
    page_size: int
    total_pages: int

class MachineRoomDetail(BaseModel):
    """机房详细信息模型"""
    id: int
    room_name: str
    power: float  # 功率
    backup_power_duration: int  # 备电时长
    room_longitude: float  # 机房经度
    room_latitude: float  # 机房纬度
    maintenance_unit: str
    station_name: Optional[str] = None  # 站点名称
    station_longitude: Optional[float] = None  # 站点经度
    station_latitude: Optional[float] = None  # 站点纬度
    district: str
    city: str
    room_level: Optional[str] = None

class MachineRoomsByUnitRequest(BaseModel):
    """根据维护单位查询机房请求模型"""
    maintenance_unit: str
    page: int = 1
    page_size: int = 20

class MachineRoomsByUnitResponse(BaseModel):
    """根据维护单位查询机房响应模型"""
    success: bool = True
    message: str
    maintenance_unit: str
    data: List[MachineRoomDetail]
    total: int
    page: int
    page_size: int
    total_pages: int

class OilGeneratorInfo(BaseModel):
    """油机信息模型"""
    id: int
    generator_name: str  # 油机编码/名称
    generator_power: float  # 额定功率（瓦特）
    district: str  # 所属区域
    city: str  # 所属地市

class OilGeneratorResponse(BaseModel):
    """油机查询响应模型"""
    success: bool = True
    message: str
    city: str
    district: str
    data: List[OilGeneratorInfo]
    total: int  # 总记录数

class PowerOutageQueryRequest(BaseModel):
    room_names: List[str]
    query_time: datetime

class PowerOutageRoomInfo(BaseModel):
    room_name: str
    outage_start: datetime
    outage_end: datetime
    district: Optional[str] = None
    city: Optional[str] = None

class PowerOutageQueryResponse(BaseModel):
    success: bool = True
    message: str
    data: List[PowerOutageRoomInfo]
    total: int

class CurrentPowerOutageRoomInfo(BaseModel):
    id: int
    room_name: str
    outage_start: datetime
    outage_end: datetime
    district: Optional[str] = None
    city: Optional[str] = None
    unit: Optional[str] = None

class CurrentPowerOutagesResponse(BaseModel):
    success: bool = True
    message: str
    data: List[CurrentPowerOutageRoomInfo]
    total: int
