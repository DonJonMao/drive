from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import logging
from typing import Dict, Any, Optional, List
import folium
import math
import sqlite3
from datetime import datetime
from pathlib import Path

from models import RouteRequest, RouteResponse, DataCenterInput, PaginationRequest, PaginatedResponse, MachineRoomInfo, MaintenanceUnitInfo, MaintenanceUnitResponse, MachineRoomDetail, MachineRoomsByUnitRequest, MachineRoomsByUnitResponse, OilGeneratorInfo, OilGeneratorResponse, PowerOutageQueryRequest, PowerOutageQueryResponse, PowerOutageRoomInfo, CurrentPowerOutageRoomInfo, CurrentPowerOutagesResponse
from test import run_main, run_main_v2, run_main_multi_team, DataCenter
from database import db_manager

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BATTERY_SQLITE_PATH = Path(__file__).resolve().parent.parent / 'battery' / 'battery_dataset.sqlite'
BATTERY_REQUIRED_TABLES = (
    'battery_series',
    'battery_measurement',
    'battery_anomaly_result'
)

# 创建FastAPI应用
app = FastAPI(
    title="Drive Route Planning API",
    description="机房路径规划API接口",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def enrich_datacenter_data(data_centers: List[DataCenter]):
    """
    从数据库补充机房的停电信息和备电时长
    """
    if not data_centers:
        return

    names = [dc.name for dc in data_centers]
    placeholders = ', '.join(['%s'] * len(names))
    
    # 1. 查询停电信息
    # 查找结束时间晚于现在的停电记录
    sql_outage = f"""
        SELECT room_name, outage_start, outage_end 
        FROM power_outage_events 
        WHERE room_name IN ({placeholders}) 
        AND outage_end > NOW()
    """
    
    try:
        success, outages = db_manager.execute_query_with_params(sql_outage, tuple(names))
        if success:
            outage_map = {row['room_name']: row for row in outages}
            for dc in data_centers:
                if dc.name in outage_map:
                    row = outage_map[dc.name]
                    dc.outage_start = row['outage_start']
                    dc.outage_end = row['outage_end']
                    logger.info(f"机房 {dc.name} 匹配到停电记录: {dc.outage_start} - {dc.outage_end}")
    except Exception as e:
        logger.error(f"查询停电信息失败: {e}")

    # 2. 查询备电时长
    sql_backup = f"""
        SELECT room_name, backup_power_duration 
        FROM machine_room 
        WHERE room_name IN ({placeholders})
    """
    
    try:
        success, backups = db_manager.execute_query_with_params(sql_backup, tuple(names))
        if success:
            backup_map = {row['room_name']: row['backup_power_duration'] for row in backups}
            for dc in data_centers:
                if dc.name in backup_map:
                    val = backup_map[dc.name]
                    if val is not None and val > 0:
                        dc.backup_time = val
                        logger.info(f"机房 {dc.name} 更新备电时长为: {val}分钟")
    except Exception as e:
        logger.error(f"查询备电时长失败: {e}")

@app.post("/api/route/plan", response_model=RouteResponse)
def plan_route(request: RouteRequest):
    """路径规划接口
    
    Args:
        request: 包含API密钥、起点和机房信息的请求
        
    Returns:
        路径规划结果
    """
    try:
        # 验证输入数据
        if not request.api_key:
            raise HTTPException(status_code=400, detail="API密钥不能为空")
        
        if not request.origin:
            raise HTTPException(status_code=400, detail="起点坐标不能为空")
            
        if not request.data_centers:
            raise HTTPException(status_code=400, detail="机房信息不能为空")
        
        logger.info(f"开始处理路径规划请求，起点: {request.origin}, 机房数量: {len(request.data_centers)}")
        
        # 转换输入数据为DataCenter对象
        data_centers = []
        for dc_input in request.data_centers:
            dc = DataCenter(
                name=dc_input.name,
                level=dc_input.level,
                coordinates=dc_input.coordinates,
                backup_time=dc_input.backup_time,
                load_kw=dc_input.load_kw,
                outage_start=dc_input.outage_start,
                outage_end=dc_input.outage_end
            )
            data_centers.append(dc)
        
        # 补充数据库信息
        enrich_datacenter_data(data_centers)
        
        logger.info("正在调用路径规划算法...")
        
        # 调用run_main函数（同步调用，会等待完成）
        context_input, html_output, datacenter_info, route_info = run_main(
            API_KEY=request.api_key,
            origin=request.origin,
            data_centers=data_centers
        )
        
        logger.info("路径规划完成")
        
        # The HTML map is saved to a file by run_main, so we don't need to send it here.
        # The frontend will fetch it from the /api/route/map endpoint.
        return RouteResponse(
            success=True,
            message="路径规划完成",
            context_input=context_input,
            html_output="",  # Explicitly return empty string
            datacenter_info=datacenter_info,
            route_info=route_info
        )
        
    except Exception as e:
        logger.error(f"处理路径规划请求时出错: {str(e)}")
        return RouteResponse(
            success=False,
            message=f"处理失败: {str(e)}"
        )

@app.post("/api/route/plan_v2", response_model=RouteResponse)
def plan_route_v2(request: RouteRequest):
    """路径规划接口 V2版本
    
    Args:
        request: 包含API密钥、起点和机房信息的请求
        
    Returns:
        路径规划结果，包含HTML内容
    """
    try:
        # 验证输入数据
        if not request.api_key:
            raise HTTPException(status_code=400, detail="API密钥不能为空")
        
        if not request.origin:
            raise HTTPException(status_code=400, detail="起点坐标不能为空")
            
        if not request.data_centers:
            raise HTTPException(status_code=400, detail="机房信息不能为空")
        
        logger.info(f"开始处理路径规划请求V2，起点: {request.origin}, 机房数量: {len(request.data_centers)}, 油机数量: {len(request.oil_generators) if request.oil_generators else 0}")
        
        # 转换输入数据为DataCenter对象
        data_centers = []
        for dc_input in request.data_centers:
            dc = DataCenter(
                name=dc_input.name,
                level=dc_input.level,
                coordinates=dc_input.coordinates,
                backup_time=dc_input.backup_time,
                load_kw=dc_input.load_kw,
                outage_start=dc_input.outage_start,
                outage_end=dc_input.outage_end
            )
            data_centers.append(dc)
        
        # 补充数据库信息
        enrich_datacenter_data(data_centers)
        
        logger.info("正在调用路径规划算法V2...")
        
        # 调用run_main_v2函数
        llm_output, datacenter_info, route_info = run_main_v2(
            API_KEY=request.api_key,
            origin=request.origin,
            data_centers=data_centers,
            oil_generators=request.oil_generators or []
        )
        
        logger.info("路径规划V2完成")
        
        return RouteResponse(
            success=True,
            message="路径规划完成",
            context_input=llm_output,
            datacenter_info=datacenter_info,
            route_info=route_info
        )
        
    except Exception as e:
        logger.error(f"处理路径规划请求V2时出错: {str(e)}")
        return RouteResponse(
            success=False,
            message=f"处理失败: {str(e)}"
        )

@app.post("/api/route/plan_multi", response_model=RouteResponse)
def plan_route_multi_team(request: RouteRequest):
    """多队人马路径规划接口
    
    Args:
        request: 包含API密钥、起点、机房信息和队伍数量(n)的请求
        
    Returns:
        多队路径规划结果，包含每个队伍的路径信息
    """
    try:
        # 验证输入数据
        if not request.api_key:
            raise HTTPException(status_code=400, detail="API密钥不能为空")
        
        if not request.origin:
            raise HTTPException(status_code=400, detail="起点坐标不能为空")
            
        if not request.data_centers:
            raise HTTPException(status_code=400, detail="机房信息不能为空")
        
        # 验证队伍数量
        n = request.n or 1
        if n < 1:
            raise HTTPException(status_code=400, detail="队伍数量必须大于0")
        
        logger.info(f"开始处理多队人马路径规划请求，起点: {request.origin}, 机房数量: {len(request.data_centers)}, 队伍数量: {n}, 油机数量: {len(request.oil_generators) if request.oil_generators else 0}")
        
        # 转换输入数据为DataCenter对象
        data_centers = []
        for dc_input in request.data_centers:
            dc = DataCenter(
                name=dc_input.name,
                level=dc_input.level,
                coordinates=dc_input.coordinates,
                backup_time=dc_input.backup_time,
                load_kw=dc_input.load_kw,
                outage_start=dc_input.outage_start,
                outage_end=dc_input.outage_end
            )
            data_centers.append(dc)
        
        # 补充数据库信息
        enrich_datacenter_data(data_centers)
        
        logger.info("正在调用多队人马路径规划算法...")
        
        # 调用run_main_multi_team函数
        llm_output, plans_list = run_main_multi_team(
            API_KEY=request.api_key,
            origin=request.origin,
            data_centers=data_centers,
            oil_generators=request.oil_generators or [],
            n=n,
            power_off_start=request.power_off_start,
            power_off_end=request.power_off_end
        )
        
        logger.info(f"多队人马路径规划完成，生成了{len(plans_list)}种方案")
        
        # 为了兼容旧前端，默认将第一种方案（保障优先）的数据填充到外层
        default_plan = plans_list[0]
        
        return RouteResponse(
            success=True,
            message=f"多队人马路径规划完成，共{n}个队伍，生成{len(plans_list)}种方案",
            context_input=llm_output,
            html_output=default_plan['html_output'],
            datacenter_info=default_plan['datacenter_info'],
            route_info=default_plan['route_info'],
            plans=plans_list
        )
        
    except Exception as e:
        logger.error(f"处理多队人马路径规划请求时出错: {str(e)}")
        return RouteResponse(
            success=False,
            message=f"处理失败: {str(e)}"
        )

@app.get("/api/route/map", response_class=HTMLResponse)
def get_route_map():
    """获取最新生成的路径地图HTML
    
    Returns:
        路径地图的HTML内容
    """
    try:
        import os
        html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'route_map.html')
        
        if not os.path.exists(html_path):
            raise HTTPException(status_code=404, detail="地图文件不存在，请先执行路径规划")
        
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        return HTMLResponse(content=html_content)
        
    except Exception as e:
        logger.error(f"获取地图文件时出错: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/area/map", response_class=HTMLResponse)
def get_area_map():
    """生成并返回包含所有机房位置的区域地图"""
    try:
        data_centers = [
            {"name": "西安杨凌西农小麦实验楼综合机房", "coords": "108.113967,34.245818", "load": 85.0, "level": 1, "backup_time": 60},
            {"name": "西安杨凌西北农林科技大学南校区图书馆综合机房", "coords": "108.097724,34.215308", "load": 120.0, "level": 2, "backup_time": 30},
            {"name": "西安杨凌西农大北校区1号学生公寓远端站点6楼机房", "coords": "108.097724,34.285308", "load": 45.0, "level": 3, "backup_time": 15},
            {"name": "西安杨凌官村综合机房", "coords": "108.123967,34.255818", "load": 95.0, "level": 2, "backup_time": 45},
            {"name": "西安杨凌南桩综合机房", "coords": "108.083967,34.235818", "load": 160.0, "level": 1, "backup_time": 90},
        ]
        # data_centers = [
        #     {"name": "机房A", "coords": "108.113967,34.245818", "load": 85.0, "level": 1, "backup_time": 60},
        #     {"name": "机房B", "coords": "108.097724,34.215308", "load": 120.0, "level": 2, "backup_time": 30},
        #     {"name": "机房C", "coords": "108.097724,34.285308", "load": 45.0, "level": 3, "backup_time": 15},
        #     {"name": "机房D", "coords": "108.123967,34.255818", "load": 95.0, "level": 2, "backup_time": 45},
        #     {"name": "机房E", "coords": "108.083967,34.235818", "load": 160.0, "level": 1, "backup_time": 90},
        # ]

        # 解析坐标用于地图中心点计算
        latitudes = []
        longitudes = []
        for dc in data_centers:
            lon, lat = map(float, dc['coords'].split(','))
            dc['coords_parsed'] = [lat, lon]  # Store parsed coordinates
            latitudes.append(lat)
            longitudes.append(lon)
        
        # 计算地图中心点
        center_lat = sum(latitudes) / len(latitudes)
        center_lon = sum(longitudes) / len(longitudes)

        # 检查本地瓦片服务器是否可用
        import requests
        local_tiles_available = False
        try:
            # 测试本地瓦片服务器（使用高德地图瓦片格式）
            test_response = requests.get("http://localhost:8080/tiles/10/819/408.png", timeout=2)
            local_tiles_available = test_response.status_code in [200, 404]  # 404也说明服务器在运行
        except:
            pass

        if local_tiles_available:
            # 使用本地瓦片（高德地图格式）
            m = folium.Map(
                location=[center_lat, center_lon],
                zoom_start=10,
                tiles=None
            )
            
            # 添加本地瓦片层（高德地图）
            folium.TileLayer(
                tiles="http://localhost:8080/tiles/{z}/{x}/{y}.png",
                attr='本地高德地图瓦片',
                name='Local Gaode Map',
                overlay=False,
                control=True,
                max_zoom=15
            ).add_to(m)
        else:
            # 备用方案：尝试使用在线高德地图瓦片
            try:
                m = folium.Map(
                    location=[center_lat, center_lon],
                    zoom_start=10,
                    tiles=None
                )
                
                # 添加在线高德地图瓦片层
                folium.TileLayer(
                    tiles="https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}",
                    attr='高德地图',
                    name='Gaode Map Online',
                    overlay=False,
                    control=True,
                    max_zoom=15
                ).add_to(m)
            except:
                # 最后备用方案：无瓦片地图
                m = folium.Map(
                    location=[center_lat, center_lon],
                    zoom_start=10,
                    tiles=None
                )
                
                # 添加提示信息
                info_html = """
                <div style="position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%);
                            background: rgba(255,255,255,0.9); padding: 20px; border-radius: 10px;
                            box-shadow: 0 4px 15px rgba(0,0,0,0.2); z-index: 9999;
                            text-align: center; font-family: Arial, sans-serif;">
                    <h3 style="color: #e74c3c; margin: 0 0 10px 0;">⚠️ 地图瓦片不可用</h3>
                    <p style="margin: 0; color: #666;">请先下载地图瓦片并启动瓦片服务器</p>
                </div>
                """
                m.get_root().html.add_child(folium.Element(info_html))

        # 根据负载等级设置不同颜色和图标
        def get_marker_style(dc):
            if dc['load'] > 150:
                return {'color': 'red', 'icon': 'exclamation-sign'}
            elif dc['load'] > 100:
                return {'color': 'orange', 'icon': 'warning-sign'}
            elif dc['level'] == 1:
                return {'color': 'green', 'icon': 'star'}
            elif dc['level'] == 2:
                return {'color': 'blue', 'icon': 'info-sign'}
            else:
                return {'color': 'gray', 'icon': 'record'}

        # 添加标记点
        for dc in data_centers:
            style = get_marker_style(dc)
            
            popup_html = f"""
            <div style="font-family: Arial, sans-serif; min-width: 250px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 10px; margin: -10px -10px 10px -10px; border-radius: 5px 5px 0 0;">
                    <h4 style="margin: 0; font-size: 16px;">🏢 {dc['name']}</h4>
                </div>
                <div style="padding: 5px 0;">
                    <p style="margin: 5px 0;"><b>⚡ 负载:</b> <span style="color: {'#e74c3c' if dc['load'] > 150 else '#f39c12' if dc['load'] > 100 else '#27ae60'};">{dc['load']} kW</span></p>
                    <p style="margin: 5px 0;"><b>🏆 等级:</b> Level {dc['level']}</p>
                    <p style="margin: 5px 0;"><b>🔋 备电:</b> {dc['backup_time']} 分钟</p>
                </div>
            </div>
            """
            
            folium.Marker(
                location=dc['coords_parsed'],
                popup=folium.Popup(popup_html, max_width=300),
                tooltip=f"{dc['name']} - 负载: {dc['load']}kW",
                icon=folium.Icon(
                    color=style['color'],
                    icon=style['icon'],
                    prefix='glyphicon'
                )
            ).add_to(m)

        # 自动调整地图视野
        if latitudes and longitudes:
            lat_margin = (max(latitudes) - min(latitudes)) * 0.1
            lon_margin = (max(longitudes) - min(longitudes)) * 0.1
            
            southwest = [min(latitudes) - lat_margin, min(longitudes) - lon_margin]
            northeast = [max(latitudes) + lat_margin, max(longitudes) + lon_margin]
            m.fit_bounds([southwest, northeast])

        return HTMLResponse(content=m._repr_html_(), status_code=200)

    except Exception as e:
        logger.error(f"生成区域地图时出错: {e}")
        raise HTTPException(status_code=500, detail="Internal server error while generating map.")

@app.get("/")
def root():
    return {
        "message": "Drive Route Planning API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "endpoints": {
            "plan_route": "/api/route/plan",
            "get_map": "/api/route/map",
            "docs": "/docs"
        }
    }

@app.get("/api/maintenance-units", response_model=MaintenanceUnitResponse)
def get_maintenance_units(
    page: int = Query(1, ge=1, description="页码，从1开始"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量，最大100条"),
    search: Optional[str] = Query(None, description="搜索关键词，支持维护单位、区县、城市"),
    unit_names: Optional[List[str]] = Query(None, description="维护单位名称列表筛选")
):
    """获取维护单位信息列表（分页）
    
    Args:
        page: 页码，从1开始
        page_size: 每页数量，默认20条，最大100条
        search: 搜索关键词（可选）
        unit_names: 维护单位名称列表（可选）
        
    Returns:
        分页的维护单位信息列表，包含维护单位、区域、城市和负责的机房数量
    """
    try:
        logger.info(f"获取维护单位信息列表 - 页码: {page}, 每页: {page_size}, 搜索: {search}, 筛选单位数: {len(unit_names) if unit_names else 0}")
        
        # 测试数据库连接
        if not db_manager.test_connection():
            raise HTTPException(status_code=500, detail="数据库连接失败")
        
        # 获取分页数据
        success, data, total = db_manager.get_maintenance_units_paginated(
            page=page, 
            page_size=page_size, 
            search=search,
            unit_names=unit_names
        )
        
        if not success:
            raise HTTPException(status_code=500, detail="查询维护单位信息失败")
        
        # 计算总页数
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        
        # 转换数据格式
        maintenance_units = []
        for row in data:
            maintenance_unit = MaintenanceUnitInfo(
                maintenance_unit=row['maintenance_unit'],
                district=row['district'],
                city=row['city'],
                room_count=row['room_count']
            )
            maintenance_units.append(maintenance_unit)
        
        logger.info(f"成功获取 {len(maintenance_units)} 条维护单位信息，总计 {total} 条")
        
        return MaintenanceUnitResponse(
            success=True,
            message=f"成功获取第 {page} 页维护单位信息",
            data=maintenance_units,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取维护单位信息时出错: {str(e)}")
        return MaintenanceUnitResponse(
            success=False,
            message=f"获取维护单位信息失败: {str(e)}",
            data=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0
        )

@app.get("/api/machine-rooms/by-unit", response_model=MachineRoomsByUnitResponse)
def get_machine_rooms_by_unit(
    maintenance_unit: str = Query(..., description="维护单位名称"),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量，最大100条")
):
    """根据维护单位查询机房信息
    
    Args:
        maintenance_unit: 维护单位名称
        page: 页码，从1开始
        page_size: 每页数量，最大100条
        
    Returns:
        该维护单位负责的所有机房信息
    """
    try:
        logger.info(f"查询维护单位 '{maintenance_unit}' 的机房信息，第 {page} 页，每页 {page_size} 条")
        
        # 调用数据库查询方法
        success, data, total = db_manager.get_machine_rooms_by_unit(
            maintenance_unit=maintenance_unit,
            page=page,
            page_size=page_size
        )
        
        if not success:
            raise HTTPException(status_code=500, detail="数据库查询失败")
        
        # 计算总页数
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        
        # 转换数据格式
        machine_rooms = []
        for row in data:
            room = MachineRoomDetail(
                id=row['id'],
                room_name=row['room_name'],
                power=row['power'],
                backup_power_duration=row['backup_power_duration'],
                room_longitude=row['room_longitude'],
                room_latitude=row['room_latitude'],
                maintenance_unit=row['maintenance_unit'],
                station_name=row.get('station_name'),
                station_longitude=row.get('station_longitude'),
                station_latitude=row.get('station_latitude'),
                district=row['district'],
                city=row['city'],
                room_level=row.get('room_level')
            )
            machine_rooms.append(room)
        
        logger.info(f"成功获取维护单位 '{maintenance_unit}' 的 {len(machine_rooms)} 条机房信息，总计 {total} 条")
        
        return MachineRoomsByUnitResponse(
            success=True,
            message=f"成功获取维护单位 '{maintenance_unit}' 第 {page} 页机房信息",
            maintenance_unit=maintenance_unit,
            data=machine_rooms,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询维护单位 '{maintenance_unit}' 机房信息时出错: {str(e)}")
        return MachineRoomsByUnitResponse(
            success=False,
            message=f"查询机房信息失败: {str(e)}",
            maintenance_unit=maintenance_unit,
            data=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0
        )

@app.get("/api/oil-generators", response_model=OilGeneratorResponse)
def get_oil_generators_by_city_district(
    city: str = Query(..., description="城市名称"),
    district: str = Query(..., description="区域名称")
):
    """根据city-district组合查询油机信息
    
    Args:
        city: 城市名称
        district: 区域名称
        
    Returns:
        符合条件的所有油机信息
    """
    try:
        logger.info(f"查询油机信息，城市: '{city}'，区域: '{district}'")
        
        # 调用数据库查询方法
        success, data = db_manager.get_oil_generators_by_city_district(city=city, district=district)
        
        if not success:
            raise HTTPException(status_code=500, detail="数据库查询失败")
        
        # 转换数据格式
        oil_generators = []
        for row in data:
            generator = OilGeneratorInfo(
                id=row['id'],
                generator_name=row['generator_name'],
                generator_power=row['generator_power'],
                district=row['district'],
                city=row['city']
            )
            oil_generators.append(generator)
        
        logger.info(f"成功获取 {len(oil_generators)} 条油机信息，城市: '{city}'，区域: '{district}'")
        
        return OilGeneratorResponse(
            success=True,
            message=f"成功获取城市 '{city}' 区域 '{district}' 的油机信息",
            city=city,
            district=district,
            data=oil_generators,
            total=len(oil_generators)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询油机信息时出错: {str(e)}")
        return OilGeneratorResponse(
            success=False,
            message=f"查询油机信息失败: {str(e)}",
            city=city,
            district=district,
            data=[],
            total=0
        )

@app.post("/api/power-outages/query", response_model=PowerOutageQueryResponse)
def query_power_outages(request: PowerOutageQueryRequest):
    try:
        if not request.room_names:
            return PowerOutageQueryResponse(success=True, message="未提供机房名称", data=[], total=0)

        success, rows = db_manager.get_power_outages_by_rooms_at_time(request.room_names, request.query_time)
        if not success:
            raise HTTPException(status_code=500, detail="数据库查询失败")

        data = []
        for row in rows:
            info = PowerOutageRoomInfo(
                room_name=row.get('room_name'),
                outage_start=row.get('outage_start'),
                outage_end=row.get('outage_end'),
                district=row.get('district'),
                city=row.get('city')
            )
            data.append(info)

        return PowerOutageQueryResponse(
            success=True,
            message="查询成功",
            data=data,
            total=len(data)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询停电信息时出错: {str(e)}")
        return PowerOutageQueryResponse(success=False, message=f"查询失败: {str(e)}", data=[], total=0)

@app.get("/api/power-outages/current", response_model=CurrentPowerOutagesResponse)
def get_current_power_outages():
    try:
        from datetime import datetime
        now = datetime.now()
        success, rows = db_manager.get_current_power_outages(now)
        if not success:
            raise HTTPException(status_code=500, detail="数据库查询失败")

        data = []
        for row in rows:
            info = CurrentPowerOutageRoomInfo(
                id=row.get('id'),
                room_name=row.get('room_name'),
                outage_start=row.get('outage_start'),
                outage_end=row.get('outage_end'),
                district=row.get('district'),
                city=row.get('city'),
                unit=row.get('unit')
            )
            data.append(info)

        return CurrentPowerOutagesResponse(
            success=True,
            message="查询成功",
            data=data,
            total=len(data)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询当前停电信息时出错: {str(e)}")
        return CurrentPowerOutagesResponse(success=False, message=f"查询失败: {str(e)}", data=[], total=0)



def _check_mysql_battery_tables_ready() -> tuple[bool, str]:
    """检查 MySQL 中的电池分析数据表是否已准备好。"""
    for table_name in BATTERY_REQUIRED_TABLES:
        sql = """
            SELECT COUNT(1) AS cnt
            FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
        """
        success, rows = db_manager.execute_query_with_params(sql, (db_manager.database, table_name))
        if not success:
            return False, f'查询 MySQL 数据表 {table_name} 失败'
        if not rows or int(rows[0].get('cnt', 0)) == 0:
            return False, f'MySQL 缺少数据表 {table_name}'
    return True, ''


def _check_sqlite_battery_tables_ready() -> tuple[bool, str]:
    """检查本地 SQLite 电池库是否已准备好。"""
    if not BATTERY_SQLITE_PATH.exists():
        return False, f'未找到电池数据文件: {BATTERY_SQLITE_PATH}'

    connection = None
    try:
        connection = sqlite3.connect(BATTERY_SQLITE_PATH)
        cursor = connection.cursor()
        for table_name in BATTERY_REQUIRED_TABLES:
            cursor.execute(
                """
                SELECT COUNT(1)
                FROM sqlite_master
                WHERE type = 'table' AND name = ?
                """,
                (table_name,)
            )
            row = cursor.fetchone()
            if not row or int(row[0]) == 0:
                return False, f'SQLite 电池库缺少数据表 {table_name}'
        return True, ''
    except Exception as exc:
        logger.error(f'检查 SQLite 电池库失败: {exc}')
        return False, f'检查 SQLite 电池库失败: {exc}'
    finally:
        if connection:
            try:
                connection.close()
            except Exception as exc:
                logger.error(f'关闭 SQLite 电池连接失败: {exc}')


def _resolve_battery_data_source() -> tuple[Optional[str], str]:
    """优先使用 MySQL，若未准备好则回退到已存在的 SQLite 电池库。"""
    mysql_ready, mysql_msg = _check_mysql_battery_tables_ready()
    if mysql_ready:
        return 'mysql', ''

    sqlite_ready, sqlite_msg = _check_sqlite_battery_tables_ready()
    if sqlite_ready:
        if mysql_msg:
            logger.info(f'电池接口切换到 SQLite 数据源: {BATTERY_SQLITE_PATH}，原因: {mysql_msg}')
        return 'sqlite', ''

    return None, sqlite_msg or mysql_msg or '未找到可用的电池数据源'


def _check_battery_tables_ready() -> tuple[bool, str]:
    source, msg = _resolve_battery_data_source()
    return source is not None, msg


def _execute_battery_sqlite_query(sql: str, params: tuple[Any, ...] = ()) -> tuple[bool, List[Dict[str, Any]]]:
    """执行 SQLite 电池查询并返回字典结果。"""
    connection = None
    try:
        connection = sqlite3.connect(BATTERY_SQLITE_PATH)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        return True, [dict(row) for row in rows]
    except Exception as exc:
        logger.error(f'执行 SQLite 电池查询失败: {exc}')
        return False, []
    finally:
        if connection:
            try:
                connection.close()
            except Exception as exc:
                logger.error(f'关闭 SQLite 电池连接失败: {exc}')


def _execute_battery_query(
    source: str,
    mysql_sql: str,
    mysql_params: tuple[Any, ...] = (),
    sqlite_sql: Optional[str] = None,
    sqlite_params: Optional[tuple[Any, ...]] = None
) -> tuple[bool, List[Dict[str, Any]]]:
    """按已解析的数据源执行电池查询。"""
    if source == 'mysql':
        if mysql_params:
            return db_manager.execute_query_with_params(mysql_sql, mysql_params)
        return db_manager.execute_query(mysql_sql)

    final_sql = sqlite_sql or mysql_sql
    final_params = sqlite_params if sqlite_params is not None else mysql_params
    return _execute_battery_sqlite_query(final_sql, final_params)


def _parse_month_range(month_str: str) -> tuple[Optional[datetime], Optional[datetime]]:
    """把 YYYY-MM 转为 [start, end) 时间范围。"""
    try:
        start = datetime.strptime(month_str, '%Y-%m')
    except ValueError:
        return None, None

    if start.month == 12:
        end = datetime(start.year + 1, 1, 1)
    else:
        end = datetime(start.year, start.month + 1, 1)
    return start, end


def _format_ts(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    return str(value)


def _as_int_flag(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _battery_anomaly_category(row: Dict[str, Any]) -> tuple[str, str]:
    """Map anomaly detector flags to the two operator-facing marker classes."""
    if _as_int_flag(row.get('hard_anomaly')) == 1:
        return 'fault', '故障单体'
    if _as_int_flag(row.get('similarity_keep'), 1) == 0:
        return 'suspected_collection', '疑似操作或采集异常'
    return 'anomaly', '异常点'


@app.get('/api/battery/types')
def get_battery_types():
    """获取可选电池类型（来源大类）。"""
    try:
        source, msg = _resolve_battery_data_source()
        if source is None:
            return {
                'success': False,
                'message': msg,
                'data': [],
                'total': 0
            }

        sql = """
            SELECT DISTINCT source_category
            FROM battery_series
            WHERE source_category IS NOT NULL AND source_category <> ''
            ORDER BY source_category
        """
        success, rows = _execute_battery_query(source, sql)
        if not success:
            raise HTTPException(status_code=500, detail='查询电池类型失败')

        data = [row['source_category'] for row in rows if row.get('source_category')]
        return {
            'success': True,
            'message': '查询成功',
            'data': data,
            'total': len(data)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'查询电池类型失败: {str(e)}')
        return {'success': False, 'message': f'查询失败: {str(e)}', 'data': [], 'total': 0}


@app.get('/api/battery/rooms')
def get_battery_rooms(
    source_category: str = Query(..., description='电池类型，如 UPS/开关电源')
):
    """按电池类型获取可选机房列表。"""
    try:
        source, msg = _resolve_battery_data_source()
        if source is None:
            return {
                'success': False,
                'message': msg,
                'data': [],
                'total': 0,
                'source_category': source_category
            }

        mysql_sql = """
            SELECT DISTINCT room_name
            FROM battery_series
            WHERE source_category = %s
              AND room_name IS NOT NULL
              AND room_name <> ''
            ORDER BY room_name
        """
        sqlite_sql = """
            SELECT DISTINCT room_name
            FROM battery_series
            WHERE source_category = ?
              AND room_name IS NOT NULL
              AND room_name <> ''
            ORDER BY room_name
        """
        success, rows = _execute_battery_query(
            source,
            mysql_sql,
            (source_category,),
            sqlite_sql,
            (source_category,)
        )
        if not success:
            raise HTTPException(status_code=500, detail='查询机房列表失败')

        data = [row['room_name'] for row in rows if row.get('room_name')]
        return {
            'success': True,
            'message': '查询成功',
            'source_category': source_category,
            'data': data,
            'total': len(data)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'查询电池机房失败: {str(e)}')
        return {
            'success': False,
            'message': f'查询失败: {str(e)}',
            'source_category': source_category,
            'data': [],
            'total': 0
        }


@app.get('/api/battery/months')
def get_battery_months(
    source_category: str = Query(..., description='电池类型，如 UPS/开关电源'),
    room_name: str = Query(..., description='机房名称')
):
    """按电池类型和机房获取可选月份（YYYY-MM）。"""
    try:
        source, msg = _resolve_battery_data_source()
        if source is None:
            return {
                'success': False,
                'message': msg,
                'source_category': source_category,
                'room_name': room_name,
                'data': [],
                'total': 0
            }

        mysql_sql = """
            SELECT DISTINCT DATE_FORMAT(bm.report_time, '%%Y-%%m') AS month
            FROM battery_measurement bm
            INNER JOIN battery_series bs ON bs.series_id = bm.series_id
            WHERE bs.source_category = %s
              AND bs.room_name = %s
              AND bm.report_time IS NOT NULL
            ORDER BY month DESC
        """
        sqlite_sql = """
            SELECT DISTINCT strftime('%Y-%m', bm.report_time) AS month
            FROM battery_measurement bm
            INNER JOIN battery_series bs ON bs.series_id = bm.series_id
            WHERE bs.source_category = ?
              AND bs.room_name = ?
              AND bm.report_time IS NOT NULL
            ORDER BY month DESC
        """
        success, rows = _execute_battery_query(
            source,
            mysql_sql,
            (source_category, room_name),
            sqlite_sql,
            (source_category, room_name)
        )
        if not success:
            raise HTTPException(status_code=500, detail='查询月份列表失败')

        data = [row['month'] for row in rows if row.get('month')]
        return {
            'success': True,
            'message': '查询成功',
            'source_category': source_category,
            'room_name': room_name,
            'data': data,
            'total': len(data)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'查询电池月份失败: {str(e)}')
        return {
            'success': False,
            'message': f'查询失败: {str(e)}',
            'source_category': source_category,
            'room_name': room_name,
            'data': [],
            'total': 0
        }


@app.get('/api/battery/fault-curves')
def get_battery_fault_curves(
    source_category: str = Query(..., description='电池类型，如 UPS/开关电源'),
    room_name: str = Query(..., description='机房名称'),
    month: str = Query(..., description='月份，格式 YYYY-MM'),
    max_faults: int = Query(12, ge=1, le=50, description='返回故障单体数量上限'),
    max_peers: int = Query(16, ge=1, le=60, description='每条故障曲线加载的同组背景曲线数量上限')
):
    """获取故障单体曲线和同组背景曲线。"""
    try:
        source, msg = _resolve_battery_data_source()
        if source is None:
            return {
                'success': False,
                'message': msg,
                'source_category': source_category,
                'room_name': room_name,
                'month': month,
                'data': [],
                'total': 0
            }

        month_start, month_end = _parse_month_range(month)
        if month_start is None or month_end is None:
            raise HTTPException(status_code=400, detail='month 参数格式错误，应为 YYYY-MM')

        sqlite_month_start = month_start.strftime('%Y-%m-%d %H:%M:%S')
        sqlite_month_end = month_end.strftime('%Y-%m-%d %H:%M:%S')

        mysql_faults_sql = """
            SELECT
                ar.series_id,
                COALESCE(bs.measure_name, ar.measure_name) AS measure_name,
                COALESCE(bs.group_name, ar.group_name) AS group_name,
                COALESCE(bs.device_name, ar.device_name) AS device_name,
                COALESCE(bs.point_type, ar.point_type) AS point_type,
                MAX(COALESCE(ar.hard_anomaly, 0)) AS hard_anomaly,
                MIN(COALESCE(ar.similarity_keep, 1)) AS similarity_keep,
                MAX(COALESCE(ar.anomaly_original, 0)) AS anomaly_original,
                MAX(COALESCE(ar.is_far, 0)) AS is_far,
                MAX(COALESCE(ar.is_knn_high, 0)) AS is_knn_high,
                MAX(COALESCE(ar.knn_score, 0) + COALESCE(ar.cluster_dist, 0)) AS fault_score,
                MAX(ar.report_time) AS latest_report_time
            FROM battery_anomaly_result ar
            LEFT JOIN battery_series bs ON bs.series_id = ar.series_id
            WHERE ar.source_category = %s
              AND ar.room_name = %s
              AND ar.anomaly_flag = 1
              AND ar.report_time >= %s
              AND ar.report_time < %s
              AND (
                    COALESCE(bs.measure_name, ar.measure_name) LIKE '%%单体%%'
                    OR COALESCE(bs.point_type, ar.point_type) LIKE '%%单体%%'
                  )
            GROUP BY
                ar.series_id,
                COALESCE(bs.measure_name, ar.measure_name),
                COALESCE(bs.group_name, ar.group_name),
                COALESCE(bs.device_name, ar.device_name),
                COALESCE(bs.point_type, ar.point_type)
            ORDER BY fault_score DESC, latest_report_time DESC
            LIMIT %s
        """
        sqlite_faults_sql = """
            SELECT
                ar.series_id,
                COALESCE(bs.measure_name, ar.measure_name) AS measure_name,
                COALESCE(bs.group_name, ar.group_name) AS group_name,
                COALESCE(bs.device_name, ar.device_name) AS device_name,
                COALESCE(bs.point_type, ar.point_type) AS point_type,
                MAX(COALESCE(ar.hard_anomaly, 0)) AS hard_anomaly,
                MIN(COALESCE(ar.similarity_keep, 1)) AS similarity_keep,
                MAX(COALESCE(ar.anomaly_original, 0)) AS anomaly_original,
                MAX(COALESCE(ar.is_far, 0)) AS is_far,
                MAX(COALESCE(ar.is_knn_high, 0)) AS is_knn_high,
                MAX(COALESCE(ar.knn_score, 0) + COALESCE(ar.cluster_dist, 0)) AS fault_score,
                MAX(ar.report_time) AS latest_report_time
            FROM battery_anomaly_result ar
            LEFT JOIN battery_series bs ON bs.series_id = ar.series_id
            WHERE ar.source_category = ?
              AND ar.room_name = ?
              AND ar.anomaly_flag = 1
              AND ar.report_time >= ?
              AND ar.report_time < ?
              AND (
                    COALESCE(bs.measure_name, ar.measure_name) LIKE '%单体%'
                    OR COALESCE(bs.point_type, ar.point_type) LIKE '%单体%'
                  )
            GROUP BY
                ar.series_id,
                COALESCE(bs.measure_name, ar.measure_name),
                COALESCE(bs.group_name, ar.group_name),
                COALESCE(bs.device_name, ar.device_name),
                COALESCE(bs.point_type, ar.point_type)
            ORDER BY fault_score DESC, latest_report_time DESC
            LIMIT ?
        """
        success, fault_rows = _execute_battery_query(
            source,
            mysql_faults_sql,
            (source_category, room_name, month_start, month_end, max_faults),
            sqlite_faults_sql,
            (source_category, room_name, sqlite_month_start, sqlite_month_end, max_faults)
        )
        if not success:
            raise HTTPException(status_code=500, detail='查询故障单体失败')

        if not fault_rows:
            return {
                'success': True,
                'message': '当前筛选条件下没有故障单体',
                'source_category': source_category,
                'room_name': room_name,
                'month': month,
                'data': [],
                'total': 0
            }

        mysql_points_sql = """
            SELECT report_time, COALESCE(monitor_value, report_value) AS value
            FROM battery_measurement
            WHERE series_id = %s
              AND report_time >= %s
              AND report_time < %s
            ORDER BY report_time
        """
        sqlite_points_sql = """
            SELECT report_time, COALESCE(monitor_value, report_value) AS value
            FROM battery_measurement
            WHERE series_id = ?
              AND report_time >= ?
              AND report_time < ?
            ORDER BY report_time
        """
        mysql_markers_sql = """
            SELECT
                report_time,
                COALESCE(monitor_value, report_value) AS value,
                COALESCE(hard_anomaly, 0) AS hard_anomaly,
                COALESCE(similarity_keep, 1) AS similarity_keep,
                COALESCE(anomaly_original, 0) AS anomaly_original,
                COALESCE(is_far, 0) AS is_far,
                COALESCE(is_knn_high, 0) AS is_knn_high,
                COALESCE(knn_score, 0) AS knn_score,
                COALESCE(cluster_dist, 0) AS cluster_dist
            FROM battery_anomaly_result
            WHERE series_id = %s
              AND anomaly_flag = 1
              AND report_time >= %s
              AND report_time < %s
            ORDER BY report_time
        """
        sqlite_markers_sql = """
            SELECT
                report_time,
                COALESCE(monitor_value, report_value) AS value,
                COALESCE(hard_anomaly, 0) AS hard_anomaly,
                COALESCE(similarity_keep, 1) AS similarity_keep,
                COALESCE(anomaly_original, 0) AS anomaly_original,
                COALESCE(is_far, 0) AS is_far,
                COALESCE(is_knn_high, 0) AS is_knn_high,
                COALESCE(knn_score, 0) AS knn_score,
                COALESCE(cluster_dist, 0) AS cluster_dist
            FROM battery_anomaly_result
            WHERE series_id = ?
              AND anomaly_flag = 1
              AND report_time >= ?
              AND report_time < ?
            ORDER BY report_time
        """
        mysql_peers_sql = """
            SELECT DISTINCT bs.series_id, bs.measure_name
            FROM battery_series bs
            WHERE bs.source_category = %s
              AND bs.room_name = %s
              AND bs.device_name <=> %s
              AND bs.group_name <=> %s
              AND bs.series_id <> %s
              AND (
                    bs.measure_name LIKE '%%单体%%'
                    OR bs.point_type LIKE '%%单体%%'
                  )
            ORDER BY bs.measure_name
            LIMIT %s
        """
        sqlite_peers_sql = """
            SELECT DISTINCT bs.series_id, bs.measure_name
            FROM battery_series bs
            WHERE bs.source_category = ?
              AND bs.room_name = ?
              AND (
                    (bs.device_name = ?)
                    OR (bs.device_name IS NULL AND ? IS NULL)
                  )
              AND (
                    (bs.group_name = ?)
                    OR (bs.group_name IS NULL AND ? IS NULL)
                  )
              AND bs.series_id <> ?
              AND (
                    bs.measure_name LIKE '%单体%'
                    OR bs.point_type LIKE '%单体%'
                  )
            ORDER BY bs.measure_name
            LIMIT ?
        """

        data = []
        for fault in fault_rows:
            series_id = fault.get('series_id')
            measure_name = fault.get('measure_name')
            group_name = fault.get('group_name')
            device_name = fault.get('device_name')

            success, point_rows = _execute_battery_query(
                source,
                mysql_points_sql,
                (series_id, month_start, month_end),
                sqlite_points_sql,
                (series_id, sqlite_month_start, sqlite_month_end)
            )
            if not success:
                continue

            fault_curve = []
            for row in point_rows:
                value = row.get('value')
                ts = row.get('report_time')
                if value is None or ts is None:
                    continue
                fault_curve.append({
                    'time': _format_ts(ts),
                    'value': float(value)
                })

            if len(fault_curve) < 2:
                continue

            success, marker_rows = _execute_battery_query(
                source,
                mysql_markers_sql,
                (series_id, month_start, month_end),
                sqlite_markers_sql,
                (series_id, sqlite_month_start, sqlite_month_end)
            )

            anomaly_markers = []
            if success:
                for row in marker_rows:
                    value = row.get('value')
                    ts = row.get('report_time')
                    if value is None or ts is None:
                        continue
                    category, category_label = _battery_anomaly_category(row)
                    score = float(row.get('knn_score') or 0) + float(row.get('cluster_dist') or 0)
                    anomaly_markers.append({
                        'time': _format_ts(ts),
                        'value': float(value),
                        'category': category,
                        'category_label': category_label,
                        'score': score,
                        'hard_anomaly': category == 'fault',
                        'suspected_collection': category == 'suspected_collection',
                        'anomaly_original': _as_int_flag(row.get('anomaly_original')) == 1,
                        'is_far': _as_int_flag(row.get('is_far')) == 1,
                        'is_knn_high': _as_int_flag(row.get('is_knn_high')) == 1
                    })

            success, peer_rows = _execute_battery_query(
                source,
                mysql_peers_sql,
                (source_category, room_name, device_name, group_name, series_id, max_peers),
                sqlite_peers_sql,
                (source_category, room_name, device_name, device_name, group_name, group_name, series_id, max_peers)
            )

            peer_curves = []
            if success:
                for peer in peer_rows:
                    peer_series_id = peer.get('series_id')
                    peer_measure_name = peer.get('measure_name')
                    success_points, peer_point_rows = _execute_battery_query(
                        source,
                        mysql_points_sql,
                        (peer_series_id, month_start, month_end),
                        sqlite_points_sql,
                        (peer_series_id, sqlite_month_start, sqlite_month_end)
                    )
                    if not success_points:
                        continue

                    peer_points = []
                    for row in peer_point_rows:
                        value = row.get('value')
                        ts = row.get('report_time')
                        if value is None or ts is None:
                            continue
                        peer_points.append({
                            'time': _format_ts(ts),
                            'value': float(value)
                        })

                    if len(peer_points) >= 2:
                        peer_curves.append({
                            'series_id': peer_series_id,
                            'measure_name': peer_measure_name,
                            'points': peer_points
                        })

            classification, classification_label = _battery_anomaly_category(fault)

            data.append({
                'series_id': series_id,
                'measure_name': measure_name,
                'group_name': group_name,
                'device_name': device_name,
                'point_type': fault.get('point_type'),
                'classification': classification,
                'classification_label': classification_label,
                'hard_anomaly': classification == 'fault',
                'suspected_collection': classification == 'suspected_collection',
                'anomaly_original': _as_int_flag(fault.get('anomaly_original')) == 1,
                'is_far': _as_int_flag(fault.get('is_far')) == 1,
                'is_knn_high': _as_int_flag(fault.get('is_knn_high')) == 1,
                'fault_score': float(fault.get('fault_score') or 0),
                'latest_report_time': _format_ts(fault.get('latest_report_time')),
                'fault_curve': fault_curve,
                'peer_curves': peer_curves,
                'anomaly_markers': anomaly_markers,
                'peer_count': len(peer_curves)
            })

        return {
            'success': True,
            'message': '查询成功',
            'source_category': source_category,
            'room_name': room_name,
            'month': month,
            'data': data,
            'total': len(data)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'查询故障电池曲线失败: {str(e)}')
        return {
            'success': False,
            'message': f'查询失败: {str(e)}',
            'source_category': source_category,
            'room_name': room_name,
            'month': month,
            'data': [],
            'total': 0
        }


@app.get("/health")
def health_check():
    """健康检查接口"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info",
        timeout_keep_alive=300  # 增加超时时间以支持长时间运行
    )
