import requests
import json
import datetime
from datetime import timedelta
import itertools
import time  # 添加time模块
import math  # 添加math模块
from typing import List, Dict, Tuple, Any

# 添加限流控制变量
_last_request_time = 0
_request_interval = 1 / 3  # 每秒最多3个请求，所以间隔至少是1/3秒

def get_driving_route(origin, destination, api_key, waypoints=None, strategy=0):
    """
    获取驾车路径规划信息
    :param origin: 起点坐标，格式为"经度,纬度"，例如 "116.404,39.915"
    :param destination: 终点坐标，格式为"经度,纬度"
    :param api_key: 高德地图Web服务API密钥
    :param waypoints: 途径点坐标列表，格式为["经度,纬度", "经度,纬度", ...]
    :param strategy: 驾车策略，默认为0（最快）
    :return: 路径规划结果
    """
    global _last_request_time
    
    # 实现限流控制，确保请求间隔不小于_request_interval
    current_time = time.time()
    time_since_last_request = current_time - _last_request_time
    if time_since_last_request < _request_interval:
        # 如果距离上次请求的时间小于限制的间隔，则等待
        sleep_time = _request_interval - time_since_last_request
        time.sleep(sleep_time)
        current_time = time.time()  # 更新当前时间
    
    # 更新上次请求时间
    _last_request_time = current_time
    
    url = "https://restapi.amap.com/v3/direction/driving"
    params = {
        "origin": origin,
        "destination": destination,
        "key": api_key,
        "extensions": "all",
        "strategy": strategy
    }
    
    # 如果提供了途径点，添加到请求参数中
    if waypoints:
        if isinstance(waypoints, list):
            params["waypoints"] = ";".join(waypoints)
        else:
            params["waypoints"] = waypoints
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        if data["status"] == "1":
            return data
        else:
            print(f"未获取到相关路径，错误信息：{data.get('info', '未知错误')}")
            # 如果是配额超限错误，增加额外等待时间
            if data.get('info') == 'CUQPS_HAS_EXCEEDED_THE_LIMIT':
                print("API请求超过配额限制，等待5秒后重试...")
                time.sleep(5)  # 遇到配额限制错误时，等待更长时间
                return get_driving_route(origin, destination, api_key, waypoints, strategy)  # 递归重试
            return None
    except requests.exceptions.RequestException as e:
        print(f"网络请求错误: {str(e)}")
        return None

class DataCenter:
    """机房信息类"""
    def __init__(self, name: str, level: int, coordinates: str, backup_time: int, load_kw: float, outage_start=None, outage_end=None):
        """
        初始化机房信息
        :param name: 机房名称
        :param level: 机房等级（1/2/3，1最高）
        :param coordinates: 坐标，格式为"经度,纬度"
        :param backup_time: 备电时长（分钟）
        :param load_kw: 机房负载（千瓦）
        :param outage_start: 机房停电开始时间（datetime对象或None）
        :param outage_end: 机房停电结束时间（datetime对象或None）
        """
        self.name = name
        self.level = level
        self.coordinates = coordinates
        self.backup_time = backup_time  # 备电时长（分钟）
        self.load_kw = load_kw  # 机房负载（千瓦）
        self.outage_start = outage_start # 独立的停电开始时间
        self.outage_end = outage_end # 独立的停电结束时间
        self.arrival_time = None  # 到达时间
        self.is_power_off = False  # 是否停电
        self.assigned_generators = []  # 分配的发电机列表
        self.total_generator_power = 0  # 分配的发电机总功率
        self.waypoint_type = None  # 途径点类型：None-不是途径点，'waypoint'-途径点，'destination'-终点
    
    def __str__(self):
        outage_info = ""
        if self.outage_start:
            outage_info = f", 停电:{self.outage_start.strftime('%H:%M')}"
        return f"{self.name}(等级{self.level}, 备电{self.backup_time}分钟, 负载{self.load_kw}kW{outage_info})"

def calculate_route_segments(driving_result, start_time=None, data_centers=None):
    """
    计算路线中各段行程的距离和用时，以及到达时间
    :param driving_result: 高德地图API返回的路径规划结果
    :param start_time: 出发时间，默认为当前时间
    :param data_centers: 机房信息字典，键为坐标，值为DataCenter对象
    :return: 包含各段行程信息的列表
    """
    if not driving_result or "route" not in driving_result or "paths" not in driving_result["route"] or not driving_result["route"]["paths"]:
        print("未找到有效的路线数据")
        return []
    
    # 如果未提供出发时间，则使用当前时间
    if start_time is None:
        start_time = datetime.datetime.now()
    
    # 创建坐标到机房的映射（支持模糊匹配）
    def find_datacenter_by_coordinates(coord_str, data_centers_dict):
        if not coord_str or not data_centers_dict:
            return None
        
        # 首先尝试精确匹配
        if coord_str in data_centers_dict:
            return data_centers_dict[coord_str]
        
        # 尝试模糊匹配（允许小的坐标误差）
        try:
            target_coords = coord_str.split(',')
            if len(target_coords) != 2:
                return None
            target_lon, target_lat = float(target_coords[0]), float(target_coords[1])
            
            for dc_coord, dc in data_centers_dict.items():
                dc_coords = dc_coord.split(',')
                if len(dc_coords) == 2:
                    dc_lon, dc_lat = float(dc_coords[0]), float(dc_coords[1])
                    # 如果坐标差距小于0.001度（约100米），认为是同一个位置
                    if abs(dc_lon - target_lon) < 0.001 and abs(dc_lat - target_lat) < 0.001:
                        return dc
        except (ValueError, IndexError):
            pass
        
        return None
    
    # 获取第一条路径的所有步骤
    steps = driving_result["route"]["paths"][0]["steps"]
    
    # 存储分段信息的列表
    segments = []
    
    # 当前段的累计距离和时间
    current_segment = {
        "from": "起点",
        "from_coordinates": driving_result.get("origin", ""),
        "to": "",
        "to_coordinates": "",
        "distance": 0,
        "duration": 0,
        "departure_time": start_time,
        "arrival_time": start_time,
        "steps": [],
        "traffic_status": {"畅通": 0, "缓行": 0, "拥堵": 0, "严重拥堵": 0}
    }
    
    # 当前累计时间（秒）
    current_time = 0
    
    # 遍历所有步骤，寻找途径点
    for i, step in enumerate(steps):
        # 添加当前步骤到当前段
        step_distance = int(step.get("distance", 0))
        step_duration = int(step.get("duration", 0))
        current_segment["distance"] += step_distance
        current_segment["duration"] += step_duration
        current_segment["steps"].append(step)
        # print("我在step里")
        # 统计交通状况
        if "tmcs" in step:
            # 添加调试信息，打印tmcs字段的内容
            # print(f"DEBUG - Step {i} tmcs: {json.dumps(step['tmcs'], ensure_ascii=False)}")
            for tmc in step["tmcs"]:
                # 打印每个tmc的status值
                # print(f"DEBUG - tmc status: {tmc.get('status')}，类型: {type(tmc.get('status'))}")
                status = tmc.get("status", "")
                # 转换为字符串进行比较，或直接与数字比较
                if status == "畅通" or status == 0:
                    current_segment["traffic_status"]["畅通"] += 1
                elif status == "缓行" or status == 1:
                    current_segment["traffic_status"]["缓行"] += 1
                elif status == "拥堵" or status == 2:
                    current_segment["traffic_status"]["拥堵"] += 1
                elif status == "严重拥堵" or status == 3:
                    current_segment["traffic_status"]["严重拥堵"] += 1
        
        # 更新当前段的到达时间
        current_time += step_duration
        current_segment["arrival_time"] = start_time + datetime.timedelta(seconds=current_time)
        
        # 检查是否是途径点或终点
        is_waypoint = "assistant_action" in step and "到达途经地" in step["assistant_action"]
        is_last_step = i == len(steps) - 1
        
        if is_waypoint or is_last_step:
            # 获取当前位置的坐标
            if "tmcs" in step and step["tmcs"] and "path" in step["tmcs"][-1]:
                path = step["tmcs"][-1]["path"]
                if path:
                    # 获取路径最后一个点的坐标
                    last_point = path.split(";")[-1]
                    current_segment["to_coordinates"] = last_point
            
            # 设置当前段的终点名称和坐标
            if is_waypoint:
                # 查找对应的机房信息
                dc = find_datacenter_by_coordinates(current_segment["to_coordinates"], data_centers)
                if dc:
                    current_segment["to"] = dc.name
                    # 更新机房的到达时间
                    dc.arrival_time = current_segment["arrival_time"]
                else:
                    current_segment["to"] = f"途径点{len(segments) + 1}"
            else:
                dc = find_datacenter_by_coordinates(current_segment["to_coordinates"], data_centers)
                if dc:
                    current_segment["to"] = dc.name
                    # 更新机房的到达时间
                    dc.arrival_time = current_segment["arrival_time"]
                else:
                    current_segment["to"] = "终点"
            
            # 添加当前段到分段列表
            segments.append(current_segment)
            
            # 如果不是最后一步，创建新的段
            if not is_last_step:
                current_segment = {
                    "from": current_segment["to"],
                    "from_coordinates": current_segment["to_coordinates"],
                    "to": "",
                    "to_coordinates": "",
                    "distance": 0,
                    "duration": 0,
                    "departure_time": current_segment["arrival_time"],
                    "arrival_time": current_segment["arrival_time"],
                    "steps": [],
                    "traffic_status": {"畅通": 0, "缓行": 0, "拥堵": 0, "严重拥堵": 0}
                }
    
    return segments

def generate_routes(origin: str, data_centers: List[DataCenter]) -> List[Tuple[str, List[str], DataCenter]]:
    """
    根据机房等级生成可能的路径
    :param origin: 起点坐标
    :param data_centers: 机房列表
    :return: 路径列表，每个元素为(起点, 途径点列表, 终点)
    """
    # 按等级对机房进行分组
    level_groups = {}
    for dc in data_centers:
        if dc.level not in level_groups:
            level_groups[dc.level] = []
        level_groups[dc.level].append(dc)
    
    # 按等级从高到低排序（等级1最高）
    sorted_levels = sorted(level_groups.keys())
    
    # 生成所有可能的路径组合
    all_routes = []
    
    # 对于每个等级组内的机房，生成所有可能的排列
    level_permutations = {}
    for level in sorted_levels:
        dcs = level_groups[level]
        # 如果该等级只有一个机房，不需要生成排列
        if len(dcs) == 1:
            level_permutations[level] = [[dcs[0]]]
        else:
            # 生成该等级内所有机房的排列
            level_permutations[level] = list(itertools.permutations(dcs))
    
    # 生成等级组合的笛卡尔积
    level_combinations = []
    for level in sorted_levels:
        level_combinations.append(level_permutations[level])
    
    # 生成所有可能的路径组合
    for combination in itertools.product(*level_combinations):
        # 展平组合，得到机房列表
        route_dcs = [dc for perm in combination for dc in perm]
        
        # 最后一个机房作为终点，其余作为途径点
        destination_dc = route_dcs[-1]
        waypoint_dcs = route_dcs[:-1]
        
        # 添加到路径列表
        all_routes.append((origin, [dc.coordinates for dc in waypoint_dcs], destination_dc))
    
    return all_routes

def calculate_waiting_time(power_off_dcs: List[DataCenter], power_off_start: datetime.datetime) -> int:
    """
    计算总等待时间（机房停电后到我们到达的时间）
    :param power_off_dcs: 停电的机房列表
    :param power_off_start: 停电开始时间
    :return: 总等待时间（秒）
    """
    total_waiting_time = 0
    for dc in power_off_dcs:
        # 计算机房停电时间（停电开始时间 + 备电时长）
        # 优先使用机房独立的停电时间，否则使用全局停电时间
        start_time = getattr(dc, 'outage_start', None) or power_off_start
        power_off_time = start_time + datetime.timedelta(minutes=dc.backup_time)
        
        # 等待时间 = 到达时间 - 停电时间
        if dc.arrival_time and dc.arrival_time > power_off_time:
            waiting_seconds = (dc.arrival_time - power_off_time).total_seconds()
            total_waiting_time += waiting_seconds
    
    return total_waiting_time

def get_route_priority_score(route_dcs: List[DataCenter]) -> Tuple[int, ...]:
    """
    计算路径的优先级分数，用于排序
    返回元组，按等级顺序排列，等级越高（数字越小）越优先
    :param route_dcs: 路径中的机房列表
    :return: 优先级分数元组
    """
    # 按等级分组统计
    level_counts = {}
    for dc in route_dcs:
        level_counts[dc.level] = level_counts.get(dc.level, 0) + 1
    
    # 返回按等级排序的元组，等级1最优先
    return tuple(level_counts.get(level, 0) for level in sorted(level_counts.keys()))

def draw_route_map(driving_result, data_centers=None, segments=None):
    """
    调用paint.py绘制路线地图
    :param driving_result: 高德地图API返回的路径规划结果
    :param data_centers: 机房信息列表，用于在地图上标记机房点
    :param segments: 路径段信息，用于在地图上标注距离和用时
    """
    import subprocess
    import json
    import sys
    import os
    
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    paint_script = os.path.join(current_dir, 'paint.py')
    
    # 准备传递给paint.py的数据
    data = {
        "route": driving_result,
        "markers": [],
        "segments": segments if segments else []
    }
    
    # 如果提供了机房信息，添加到标记点列表
    if data_centers:
        for dc in data_centers:
            # 添加所有机房点，不仅仅是有arrival_time的点
            lng, lat = dc.coordinates.split(",")
            marker_info = {
                "name": dc.name,
                "coordinates": [float(lng), float(lat)],
                "is_power_off": dc.is_power_off,
                "backup_time": dc.backup_time,  # 备电最大时长
                "load_kw": dc.load_kw,  # 负载
                "level": dc.level  # 机房等级
            }
            
            # 添加到达时间信息（如果有）
            if hasattr(dc, 'arrival_time') and dc.arrival_time:
                marker_info["arrival_time"] = dc.arrival_time.strftime("%Y-%m-%d %H:%M:%S")
            
            # 添加发电机信息（如果有）
            if hasattr(dc, 'assigned_generators') and dc.assigned_generators:
                generator_info = []
                for gen in dc.assigned_generators:
                    generator_info.append({
                        "id": gen.get('id', '未知'),
                        "name": gen.get('name', '未知'),
                        "power_kw": gen.get('power_kw', 0)
                    })
                marker_info["generators"] = generator_info
                marker_info["total_generator_power"] = dc.total_generator_power if hasattr(dc, 'total_generator_power') else 0
            
            # 添加途径点类型信息（如果有）
            if hasattr(dc, 'waypoint_type'):
                marker_info["waypoint_type"] = dc.waypoint_type
            
            data["markers"].append(marker_info)
    
    # 将数据转换为JSON字符串
    data_json = json.dumps(data)
    
    # 调用paint.py绘制地图
    try:
        subprocess.run([sys.executable, paint_script, data_json], check=True)
        print("地图绘制完成，请查看浏览器中打开的地图")
    except subprocess.CalledProcessError as e:
        print(f"绘制地图时出错: {e}")

def evaluate_route(route: Tuple[str, List[str], DataCenter], api_key: str, power_off_start: datetime.datetime, power_off_end: datetime.datetime, data_centers_dict: Dict[str, DataCenter]) -> Dict[str, Any]:
    """
    评估路径是否会导致机房停电
    :param route: 路径信息，(起点, 途径点列表, 终点)
    :param api_key: 高德地图API密钥
    :param power_off_start: 停电开始时间
    :param power_off_end: 停电结束时间
    :param data_centers_dict: 机房信息字典，键为坐标，值为DataCenter对象
    :return: 路径评估结果
    """
    origin, waypoints, destination_dc = route
    
    # 获取路径规划结果
    driving_result = get_driving_route(origin, destination_dc.coordinates, api_key, waypoints)
    if not driving_result:
        return {
            "valid": False,
            "reason": "无法获取路径规划结果",
            "route": route,
            "segments": [],
            "total_duration": 0,
            "power_off_dcs": [],
            "waiting_time": float('inf'),
            "priority_score": tuple()
        }
    
    # 计算各段行程信息
    segments = calculate_route_segments(driving_result, datetime.datetime.now(), data_centers_dict)
    
    # 计算总用时
    total_duration = sum(segment["duration"] for segment in segments)
    
    # 检查是否有机房会停电
    power_off_dcs = []
    for coord, dc in data_centers_dict.items():
        if dc.arrival_time is None:
            continue
        
        # 计算机房停电时间（停电开始时间 + 备电时长）
        # 优先使用机房独立的停电时间，否则使用全局停电时间
        start_time = getattr(dc, 'outage_start', None) or power_off_start
        power_off_time = start_time + datetime.timedelta(minutes=dc.backup_time)
        
        # 如果到达时间晚于停电时间，则机房会停电
        end_time = getattr(dc, 'outage_end', None) or power_off_end
        if dc.arrival_time > power_off_time and dc.arrival_time < end_time:
            dc.is_power_off = True
            power_off_dcs.append(dc)
    
    # 计算等待时间
    waiting_time = calculate_waiting_time(power_off_dcs, power_off_start)
    
    # 计算路径优先级分数
    route_dcs = []
    for coord in waypoints:
        if coord in data_centers_dict:
            route_dcs.append(data_centers_dict[coord])
    route_dcs.append(destination_dc)
    priority_score = get_route_priority_score(route_dcs)
    
    return {
        "valid": len(power_off_dcs) == 0,
        "route": route,
        "segments": segments,
        "total_duration": total_duration,
        "power_off_dcs": power_off_dcs,
        "waiting_time": waiting_time,
        "priority_score": priority_score
    }

def find_optimal_route(origin: str, data_centers: List[DataCenter], power_off_start: datetime.datetime, power_off_end: datetime.datetime, api_key: str) -> Dict[str, Any]:
    """
    寻找最优路径
    :param origin: 起点坐标
    :param data_centers: 机房列表
    :param power_off_start: 停电开始时间
    :param power_off_end: 停电结束时间
    :param api_key: 高德地图API密钥
    :return: 最优路径信息
    """
    # 创建机房坐标到机房对象的映射
    data_centers_dict = {dc.coordinates: dc for dc in data_centers}
    
    # 生成所有可能的路径
    all_routes = generate_routes(origin, data_centers)
    print(f"共生成{len(all_routes)}条可能的路径")
    
    # 评估每条路径
    valid_routes = []  # 不会导致停电的路径
    invalid_routes = []  # 会导致停电的路径
    
    for route in all_routes:
        # 重置机房的到达时间和停电状态
        for dc in data_centers:
            dc.arrival_time = None
            dc.is_power_off = False
        
        # 评估路径
        result = evaluate_route(route, api_key, power_off_start, power_off_end, data_centers_dict)
        
        if result["valid"]:
            valid_routes.append(result)
        else:
            invalid_routes.append(result)
    
    # 第一优先级：如果有不会导致机房停电的路径
    if valid_routes:
        print(f"找到{len(valid_routes)}条不会导致停电的路径")
        
        # 在不停电的路径中，按等级优先级排序，然后选择时间最短的
        # 排序规则：1. 优先级分数（等级1优先） 2. 总用时
        optimal_route = min(valid_routes, key=lambda x: (x["priority_score"], x["total_duration"]))
        optimal_route["has_power_off"] = False
        optimal_route["selection_reason"] = "无停电路径中按等级优先级排序的最短用时方案"
        return optimal_route
    
    # 第二优先级：如果所有路径都会导致机房停电
    if invalid_routes:
        print(f"所有{len(invalid_routes)}条路径都会导致停电，选择等待时间最短的方案")
        
        # 在停电路径中，按等级优先级排序，然后选择等待时间最短的
        # 排序规则：1. 优先级分数（等级1优先） 2. 等待时间 3. 总用时
        optimal_route = min(invalid_routes, key=lambda x: (x["priority_score"], x["waiting_time"], x["total_duration"]))
        optimal_route["has_power_off"] = True
        optimal_route["selection_reason"] = "按等级优先级排序的最短等待时间方案"
        return optimal_route
    
    return None

def format_time(dt):
    """
    格式化时间为字符串
    :param dt: datetime对象
    :return: 格式化后的时间字符串
    """
    return dt.strftime("%Y-%m-%d %H:%M:%S")

def format_duration(seconds):
    """
    格式化持续时间
    :param seconds: 持续时间（秒）
    :return: 格式化后的持续时间字符串
    """
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{int(hours)}小时{int(minutes)}分{int(seconds)}秒"
    else:
        return f"{int(minutes)}分{int(seconds)}秒"

def load_generator_config(config_file: str) -> List[Dict[str, Any]]:
    """
    从JSON文件加载发电机配置信息
    :param config_file: 配置文件路径
    :return: 发电机列表
    """
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
            return config.get('generators', [])
    except FileNotFoundError:
        print(f"配置文件 {config_file} 不存在")
        return []
    except json.JSONDecodeError as e:
        print(f"配置文件格式错误: {e}")
        return []

def allocate_generators(data_centers: List[DataCenter], generators: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    为机房分配发电机，每个机房最多分配一个发电机
    优先为功率需求高的机房分配功率大的发电机
    :param data_centers: 机房列表
    :param generators: 发电机列表
    :return: 分配结果
    """
    # 重置机房的发电机分配
    for dc in data_centers:
        dc.assigned_generators = []
        dc.total_generator_power = 0
    
    # 可用发电机列表，按功率从大到小排序
    available_generators = sorted([gen for gen in generators if gen.get('available', True)], 
                                key=lambda x: x['power_kw'], reverse=True)
    
    # 机房按负载从大到小排序
    sorted_dcs = sorted(data_centers, key=lambda x: x.load_kw, reverse=True)
    
    allocation_result = {
        'success': True,
        'total_waste': 0,
        'allocations': [],
        'unallocated_dcs': [],
        'unused_generators': []
    }
    
    used_gen_ids = set()
    
    # 为每个机房分配一个最合适的发电机
    for dc in sorted_dcs:
        required_power = dc.load_kw
        best_gen = None
        best_waste = float('inf')
        
        # 找到能满足需求且浪费最小的发电机
        for gen in available_generators:
            if gen['id'] in used_gen_ids:
                continue
                
            if gen['power_kw'] >= required_power:
                waste = gen['power_kw'] - required_power
                if waste < best_waste:
                    best_waste = waste
                    best_gen = gen
        
        # 如果没有找到能满足需求的发电机，选择功率最大的可用发电机
        if best_gen is None:
            for gen in available_generators:
                if gen['id'] in used_gen_ids:
                    continue
                best_gen = gen
                break
        
        if best_gen:
            # 分配发电机给机房
            dc.assigned_generators = [best_gen]
            dc.total_generator_power = best_gen['power_kw']
            used_gen_ids.add(best_gen['id'])
            
            if best_gen['power_kw'] >= required_power:
                waste = best_gen['power_kw'] - required_power
                allocation_result['total_waste'] += waste
                allocation_result['allocations'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'waste': waste,
                    'generators': [{'id': best_gen['id'], 'name': best_gen['name'], 'power': best_gen['power_kw']}]
                })
            else:
                # 功率不足的情况
                allocation_result['success'] = False
                allocation_result['unallocated_dcs'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'shortage': required_power - best_gen['power_kw']
                })
                allocation_result['allocations'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'waste': 0,
                    'generators': [{'id': best_gen['id'], 'name': best_gen['name'], 'power': best_gen['power_kw']}]
                })
        else:
            # 没有可用发电机
            allocation_result['success'] = False
            allocation_result['unallocated_dcs'].append({
                'datacenter': dc.name,
                'required_power': required_power,
                'allocated_power': 0,
                'shortage': required_power
            })
    
    # 记录未使用的发电机
    allocation_result['unused_generators'] = [gen for gen in available_generators if gen['id'] not in used_gen_ids]
    
    return allocation_result

def allocate_generators_greedy(data_centers: List[DataCenter], generators: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    贪心算法分配发电机（备选方案）
    每个机房最多分配一个发电机
    """
    # 重置机房的发电机分配
    for dc in data_centers:
        dc.assigned_generators = []
        dc.total_generator_power = 0
    
    # 按负载从大到小排序机房，优先为高负载机房分配
    sorted_dcs = sorted(data_centers, key=lambda x: x.load_kw, reverse=True)
    
    # 可用发电机列表，按功率从大到小排序
    available_generators = sorted([gen.copy() for gen in generators if gen.get('available', True)], 
                                key=lambda x: x['power_kw'], reverse=True)
    
    allocation_result = {
        'success': True,
        'total_waste': 0,
        'allocations': [],
        'unallocated_dcs': [],
        'unused_generators': []
    }
    
    used_gen_ids = set()
    
    # 为每个机房分配一个发电机
    for dc in sorted_dcs:
        required_power = dc.load_kw
        best_gen = None
        best_waste = float('inf')
        
        # 找到能满足需求且浪费最小的发电机
        for gen in available_generators:
            if gen['id'] in used_gen_ids:
                continue
                
            if gen['power_kw'] >= required_power:
                waste = gen['power_kw'] - required_power
                if waste < best_waste:
                    best_waste = waste
                    best_gen = gen
        
        # 如果没有找到能满足需求的发电机，选择功率最大的可用发电机
        if best_gen is None:
            for gen in available_generators:
                if gen['id'] in used_gen_ids:
                    continue
                best_gen = gen
                break
        
        if best_gen:
            # 分配发电机给机房
            dc.assigned_generators = [best_gen]
            dc.total_generator_power = best_gen['power_kw']
            used_gen_ids.add(best_gen['id'])
            
            if best_gen['power_kw'] >= required_power:
                waste = best_gen['power_kw'] - required_power
                allocation_result['total_waste'] += waste
                allocation_result['allocations'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'waste': waste,
                    'generators': [{'id': best_gen['id'], 'name': best_gen['name'], 'power': best_gen['power_kw']}]
                })
            else:
                # 功率不足的情况
                allocation_result['success'] = False
                allocation_result['unallocated_dcs'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'shortage': required_power - best_gen['power_kw']
                })
                allocation_result['allocations'].append({
                    'datacenter': dc.name,
                    'required_power': required_power,
                    'allocated_power': best_gen['power_kw'],
                    'waste': 0,
                    'generators': [{'id': best_gen['id'], 'name': best_gen['name'], 'power': best_gen['power_kw']}]
                })
        else:
            # 没有可用发电机
            allocation_result['success'] = False
            allocation_result['unallocated_dcs'].append({
                'datacenter': dc.name,
                'required_power': required_power,
                'allocated_power': 0,
                'shortage': required_power
            })
    
    # 记录未使用的发电机
    allocation_result['unused_generators'] = [gen for gen in available_generators if gen['id'] not in used_gen_ids]
    
    return allocation_result

def run_main(API_KEY, origin, data_centers):
    context = []
    datacenter_info = {}
    route_info = {}
    # 打印机房信息
    print("\n使用机房信息:")
    context.append("机房信息:")
    for dc in data_centers:
        context.append(f"  {dc}")
        print(f"  {dc}")
    
    # 加载发电机配置
    generator_config_file = "generator_config.json"
    generators = load_generator_config(generator_config_file)
    
    if not generators:
        print(f"\n警告: 无法加载发电机配置，请确保 {generator_config_file} 文件存在且格式正确")
        context.append(f"警告: 无法加载发电机配置，请确保 {generator_config_file} 文件存在且格式正确")
    else:
        print(f"\n可用发电机信息:")
        for gen in generators:
            print(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
            context.append(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
    
    # 硬编码停电时间
    current_time = datetime.datetime.now()
    power_off_start = current_time + datetime.timedelta(minutes=30)
    power_off_end = current_time + datetime.timedelta(hours=2)
    
    power_off_start_str = power_off_start.strftime("%Y-%m-%d %H:%M:%S")
    power_off_end_str = power_off_end.strftime("%Y-%m-%d %H:%M:%S")
    
    print(f"\n停电时间: {power_off_start_str} 至 {power_off_end_str}")
    context.append(f"停电时间: {power_off_start_str} 至 {power_off_end_str}")
    
    # 发电机分配
    if generators:
        print("\n正在进行发电机分配...")
        context.append("正在进行发电机分配...")
        allocation_result = allocate_generators(data_centers, generators)
        
        print("\n发电机分配结果:")
        context.append("发电机分配结果:")
        if allocation_result['success']:
            print("✓ 所有机房都已成功分配发电机")
            context.append("✓ 所有机房都已成功分配发电机")
            print(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
            context.append(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
        else:
            print("⚠ 部分机房无法分配足够的发电机")
            context.append("⚠ 部分机房无法分配足够的发电机")

    # 寻找最优路径
    print("\n正在计算最优路径...")
    context.append("正在计算最优路径...")
    optimal_route = find_optimal_route(origin, data_centers, power_off_start, power_off_end, API_KEY)
    
    html_output = None
    llm_output = None
    
    if optimal_route:
        import json
        
        # 获取高德原始路径数据
        _, waypoints, destination_dc = optimal_route["route"]
        driving_result = get_driving_route(origin, destination_dc.coordinates, API_KEY, waypoints)
        
        # 辅助函数：将datetime对象转换为字符串
        def datetime_to_str(obj):
            if isinstance(obj, datetime.datetime):
                return obj.strftime("%Y-%m-%d %H:%M:%S")
            return obj
        
        debug_info = {
            "route": {
                "origin": optimal_route["route"][0],
                "waypoints": optimal_route["route"][1],
                "destination": optimal_route["route"][2].name if optimal_route["route"][2] else "None"
            },
            "segments": [
                {
                    "from": seg["from"],
                    "to": seg["to"],
                    "distance": seg["distance"],
                    "duration": seg["duration"],
                    "departure_time": datetime_to_str(seg["departure_time"]),
                    "arrival_time": datetime_to_str(seg["arrival_time"]),
                    "traffic_status": seg.get("traffic_status", {"畅通": 0, "缓行": 0, "拥堵": 0, "严重拥堵": 0})
                } for seg in optimal_route["segments"]
            ],
            "total_duration": optimal_route["total_duration"],
            "has_power_off": optimal_route["has_power_off"],
            "power_off_dcs": [dc.name for dc in optimal_route["power_off_dcs"]] if optimal_route["power_off_dcs"] else [],
            "selection_reason": optimal_route.get("selection_reason", "未知")
        }
        print(f'debug_info: {debug_info}')
        
        # 获取路径信息
        _, waypoints, destination_dc = optimal_route["route"]
        segments = optimal_route["segments"]
        total_duration = optimal_route["total_duration"]
        has_power_off = optimal_route["has_power_off"]
        power_off_dcs = optimal_route["power_off_dcs"]
        
        # 打印路径信息
        print("\n最优路径:")
        context.append("最优路径:")
        print(f"起点 → {' → '.join([dc.name for dc in data_centers if dc.coordinates in waypoints])} → {destination_dc.name}")
        context.append(f"起点 → {' → '.join([dc.name for dc in data_centers if dc.coordinates in waypoints])} → {destination_dc.name}")
        print(f"总用时: {format_duration(total_duration)}")
        context.append(f"总用时: {format_duration(total_duration)}")
        
        # 记录各机房的途径点类型
        waypoint_count = 0
        for dc in data_centers:
            if dc.coordinates in waypoints:
                waypoint_count += 1
                dc.waypoint_type = f'途径点{waypoint_count}'
            elif dc == destination_dc:
                dc.waypoint_type = '终点'
        
        # 发电机分配
        if generators:
            print("\n正在进行发电机分配...")
            context.append("正在进行发电机分配...")
            allocation_result = allocate_generators(data_centers, generators)
            
            print("\n发电机分配结果:")
            context.append("发电机分配结果:")
            if allocation_result['success']:
                print("✓ 所有机房都已成功分配发电机")
                context.append("✓ 所有机房都已成功分配发电机")
                print(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
                context.append(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
            else:
                print("⚠ 部分机房无法分配足够的发电机")
                context.append("⚠ 部分机房无法分配足够的发电机")
        
        # 打印各段行程信息（修改版）
        print("\n各段行程信息:")
        context.append("各段行程信息:")
        for i, segment in enumerate(segments):
            from_name = segment['from'] if segment['from'] != "起点" else "起点"
            to_name = segment['to']
            
            # 通过名称查找目标机房对象
            # 通过名称查找起点和终点机房对象
            from_dc = None
            to_dc = None
            for dc in data_centers:
                if dc.waypoint_type == to_name:
                    to_dc = dc
                    # 将to_name替换为数据中心的名称
                    to_name = dc.name
                if dc.waypoint_type == from_name:
                    from_dc = dc
                    # 将from_name替换为数据中心的名称
                    from_name = dc.name
            
            # 打印行程信息和机房属性
            print(f"\n第{i+1}段: {from_name} → {to_name}")
            context.append(f"\n第{i+1}段: {from_name} → {to_name}")
            print(f"  距离: {segment['distance']}米")
            print(f"  用时: {format_duration(segment['duration'])}")
            context.append(f"  距离: {segment['distance']}米")
            context.append(f"  用时: {format_duration(segment['duration'])}")
            print(f"  出发时间: {format_time(segment['departure_time'])}")
            print(f"  到达时间: {format_time(segment['arrival_time'])}")
            context.append(f"  出发时间: {format_time(segment['departure_time'])}")
            context.append(f"  到达时间: {format_time(segment['arrival_time'])}")

            traffic_status = segment['traffic_status']
            print(f"  交通状况: {traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵")
            context.append(f"  交通状况: {traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵")
            # 如果找到了目标机房，打印其所有属性
            if to_dc:
                power_off_time = power_off_start + datetime.timedelta(minutes=to_dc.backup_time)
                
                print(f"\n  目标机房信息:")
                context.append(f"\n  目标机房信息:")
                print(f"    名称: {to_dc.name}")
                print(f"    等级: {to_dc.level}")
                print(f"    坐标: {to_dc.coordinates}")
                print(f"    备电时长: {to_dc.backup_time}分钟")
                print(f"    备电耗尽时间: {format_time(power_off_time)}")
                print(f"    负载: {to_dc.load_kw}kW")
                print(f"    是否停电: {'是' if to_dc.is_power_off else '否'}")
                if to_dc.assigned_generators:
                    print(f"    分配发电机编号: {to_dc.assigned_generators[0]['id']}")
                    print(f"    分配发电机总功率: {to_dc.total_generator_power}kW")
                    print(f"    分配发电机类型: {to_dc.assigned_generators[0]['type']}")
                else:
                    print(f"    分配发电机: 未分配")
                    print(f"    分配发电机总功率: 0kW")
                context.append(f"    名称: {to_dc.name}")
                context.append(f"    等级: {to_dc.level}")
                context.append(f"    坐标: {to_dc.coordinates}")
                context.append(f"    备电时长: {to_dc.backup_time}分钟")
                context.append(f"    备电耗尽时间: {format_time(power_off_time)}")
                context.append(f"    负载: {to_dc.load_kw}kW")
                context.append(f"    是否停电: {'是' if to_dc.is_power_off else '否'}")
                if to_dc.assigned_generators:
                    context.append(f"    分配发电机编号: {to_dc.assigned_generators[0]['id']}")
                else:
                    context.append(f"    分配发电机: 未分配")
                context.append(f"    分配发电机总功率: {to_dc.total_generator_power}kW")
                # 解析经纬度坐标
                coords = to_dc.coordinates.split(',')
                longitude = float(coords[0]) if len(coords) >= 2 else 0.0
                latitude = float(coords[1]) if len(coords) >= 2 else 0.0
                
                datacenter_info[to_dc.name] = {
                    "backup_time": to_dc.backup_time,
                    "power_off_time": power_off_time,
                    "arrival_time": format_time(segment['arrival_time']),
                    "level": to_dc.level,
                    "load_kw": to_dc.load_kw,
                    "assigned_generators": to_dc.assigned_generators,
                    "total_generator_power": to_dc.total_generator_power,
                    "longitude": longitude,
                    "latitude": latitude,
                    "coordinates": to_dc.coordinates,
                    "order": i + 1  # 添加访问顺序
                }
                route_info[to_dc.name] = {
                    "distance": segment['distance'],
                    "duration": segment['duration'],
                    "traffic_status": f"{traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵",
                }
                print("添加了datacenter")
                
            
            # 修复：添加空值检查，防止AttributeError
            if to_dc and to_dc.arrival_time:
                power_off_time = power_off_start + datetime.timedelta(minutes=to_dc.backup_time)
                if to_dc.arrival_time > power_off_time:
                    outage_duration = (to_dc.arrival_time - power_off_time).total_seconds()
                    print(f"  ⚠ 停电时长: {format_duration(outage_duration)}")
                    context.append(f"  ⚠ 停电时长: {format_duration(outage_duration)}")
                else:
                    print(f"  ✓ 不会停电")
                    context.append(f"  ✓ 不会停电")
        
        # 打印停电信息
        if has_power_off:
            print("\n警告: 该路径可能导致以下机房停电:")
            context.append("\n警告: 该路径可能导致以下机房停电:")
            for dc in power_off_dcs:
                power_off_time = power_off_start + datetime.timedelta(minutes=dc.backup_time)
                print(f"  {dc.name}: 备电用尽时间 {format_time(power_off_time)}, 预计到达时间 {format_time(dc.arrival_time)}")
                context.append(f"  {dc.name}: 备电用尽时间 {format_time(power_off_time)}, 预计到达时间 {format_time(dc.arrival_time)}")
        else:
            print("\n该路径不会导致任何机房停电")
            context.append("\n该路径不会导致任何机房停电")

        # print(f'context: {context}')
        context_input = ""
        for c in context:
            context_input += c

        print(f'datacenter_info: {datacenter_info}')
        # print(f'context_input: {context_input}') 
        print(f'route_info: {route_info}')
        from generate import generate
        from llm_service import LLMService
        import asyncio

        llm_output = asyncio.run(generate(
            context=context_input,
            llm=LLMService()
        ))

        # 绘制路线地图
        print("\n正在绘制路线地图...")
        driving_result = get_driving_route(origin, destination_dc.coordinates, API_KEY, waypoints)
        if driving_result:
            # 传递机房信息，以便在地图上标记途径机房点
            draw_route_map(driving_result, data_centers)
            # 获取HTML输出
            import os
            html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'route_map.html')
            with open(html_path, 'r', encoding='utf-8') as f:
                html_output = f.read()
    else:
        print("\n未找到有效路径")
        llm_output = "未找到有效路径，请检查输入参数或网络连接。"
        html_output = ""

    # 将route_info字典转换为列表格式
    route_info_list = []
    for dc_name, route_data in route_info.items():
        route_info_list.append({
            "datacenter": dc_name,
            "distance": route_data["distance"],
            "duration": route_data["duration"],
            "traffic_status": route_data["traffic_status"]
        })
    
    return llm_output, html_output, datacenter_info, route_info_list

def run_main_v2(API_KEY, origin, data_centers, oil_generators=None):
    """
    run_main 函数的 v2 版本
    返回 HTML 内容而不是直接在前端打开文件
    
    Args:
        API_KEY: 高德地图API密钥
        origin: 起点坐标
        data_centers: 机房列表
        oil_generators: 油机信息列表（可选）
    
    Returns:
        tuple: (llm_output, html_content, datacenter_info, route_info)
    """
    context = []
    datacenter_info = {}
    route_info = {}
    
    # 打印机房信息
    print("\n使用机房信息:")
    context.append("机房信息:")
    for dc in data_centers:
        context.append(f"  {dc}")
        print(f"  {dc}")
    
    # 使用传入的油机信息或加载发电机配置
    if oil_generators:
        # 将油机信息转换为generators格式
        generators = []
        for i, oil_gen in enumerate(oil_generators):
            generators.append({
                'id': f"oil_gen_{i+1}",
                'name': oil_gen.get('generator_name', f"油机{i+1}"),
                'power_kw': oil_gen.get('generator_power', 0),   # 转换为千瓦
            })
        print(f"\n使用传入的油机信息 ({len(generators)}台):")
        context.append(f"使用传入的油机信息 ({len(generators)}台):")
        for gen in generators:
            print(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
            context.append(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
    else:
        # 回退到从文件加载发电机配置
        generator_config_file = "generator_config.json"
        generators = load_generator_config(generator_config_file)
        
        if not generators:
            print(f"\n警告: 无法加载发电机配置，请确保 {generator_config_file} 文件存在且格式正确")
            context.append(f"警告: 无法加载发电机配置，请确保 {generator_config_file} 文件存在且格式正确")
        else:
            print(f"\n可用发电机信息:")
            for gen in generators:
                print(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
                context.append(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
    
    # 硬编码停电时间
    current_time = datetime.datetime.now()
    power_off_start = current_time + datetime.timedelta(minutes=30)
    power_off_end = current_time + datetime.timedelta(hours=2)
    
    power_off_start_str = power_off_start.strftime("%Y-%m-%d %H:%M:%S")
    power_off_end_str = power_off_end.strftime("%Y-%m-%d %H:%M:%S")
    
    print(f"\n停电时间: {power_off_start_str} 至 {power_off_end_str}")
    context.append(f"停电时间: {power_off_start_str} 至 {power_off_end_str}")
    
    # 发电机分配
    if generators:
        print("\n正在进行发电机分配...")
        context.append("正在进行发电机分配...")
        allocation_result = allocate_generators(data_centers, generators)
        
        print("\n发电机分配结果:")
        context.append("发电机分配结果:")
        if allocation_result['success']:
            print("✓ 所有机房都已成功分配发电机")
            context.append("✓ 所有机房都已成功分配发电机")
            print(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
            context.append(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
        else:
            print("⚠ 部分机房无法分配足够的发电机")
            context.append("⚠ 部分机房无法分配足够的发电机")

    # 寻找最优路径
    print("\n正在计算最优路径...")
    context.append("正在计算最优路径...")
    optimal_route = find_optimal_route(origin, data_centers, power_off_start, power_off_end, API_KEY)
    
    html_content = None
    llm_output = None
    
    if optimal_route:
        import json
        
        # 获取高德原始路径数据
        _, waypoints, destination_dc = optimal_route["route"]
        driving_result = get_driving_route(origin, destination_dc.coordinates, API_KEY, waypoints)
        
        # 辅助函数：将datetime对象转换为字符串
        def datetime_to_str(obj):
            if isinstance(obj, datetime.datetime):
                return obj.strftime("%Y-%m-%d %H:%M:%S")
            return obj
        
        debug_info = {
            "route": {
                "origin": optimal_route["route"][0],
                "waypoints": optimal_route["route"][1],
                "destination": optimal_route["route"][2].name if optimal_route["route"][2] else "None"
            },
            "segments": [
                {
                    "from": seg["from"],
                    "to": seg["to"],
                    "distance": seg["distance"],
                    "duration": seg["duration"],
                    "departure_time": datetime_to_str(seg["departure_time"]),
                    "arrival_time": datetime_to_str(seg["arrival_time"]),
                    "traffic_status": seg.get("traffic_status", {"畅通": 0, "缓行": 0, "拥堵": 0, "严重拥堵": 0})
                } for seg in optimal_route["segments"]
            ],
            "total_duration": optimal_route["total_duration"],
            "has_power_off": optimal_route["has_power_off"],
            "power_off_dcs": [dc.name for dc in optimal_route["power_off_dcs"]] if optimal_route["power_off_dcs"] else [],
            "selection_reason": optimal_route.get("selection_reason", "未知")
        }
        print(f'debug_info: {debug_info}')
        
        # 获取路径信息
        _, waypoints, destination_dc = optimal_route["route"]
        segments = optimal_route["segments"]
        total_duration = optimal_route["total_duration"]
        has_power_off = optimal_route["has_power_off"]
        power_off_dcs = optimal_route["power_off_dcs"]
        
        # 打印路径信息
        print("\n最优路径:")
        context.append("最优路径:")
        print(f"起点 → {' → '.join([dc.name for dc in data_centers if dc.coordinates in waypoints])} → {destination_dc.name}")
        context.append(f"起点 → {' → '.join([dc.name for dc in data_centers if dc.coordinates in waypoints])} → {destination_dc.name}")
        print(f"总用时: {format_duration(total_duration)}")
        context.append(f"总用时: {format_duration(total_duration)}")
        
        # 记录各机房的途径点类型
        waypoint_count = 0
        for dc in data_centers:
            if dc.coordinates in waypoints:
                waypoint_count += 1
                dc.waypoint_type = f'途径点{waypoint_count}'
            elif dc == destination_dc:
                dc.waypoint_type = '终点'
        
        # 发电机分配
        if generators:
            print("\n正在进行发电机分配...")
            context.append("正在进行发电机分配...")
            allocation_result = allocate_generators(data_centers, generators)
            
            print("\n发电机分配结果:")
            context.append("发电机分配结果:")
            if allocation_result['success']:
                print("✓ 所有机房都已成功分配发电机")
                context.append("✓ 所有机房都已成功分配发电机")
                print(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
                context.append(f"总功率浪费: {allocation_result['total_waste']:.1f}kW")
            else:
                print("⚠ 部分机房无法分配足够的发电机")
                context.append("⚠ 部分机房无法分配足够的发电机")
        
        # 打印各段行程信息（修改版）
        print(f"\n[DEBUG] 开始处理各段行程信息，segments总数: {len(segments) if segments else 'None'}")
        print(f"[DEBUG] data_centers总数: {len(data_centers) if data_centers else 'None'}")
        
        print("\n各段行程信息:")
        context.append("各段行程信息:")
        
        if not segments:
            print("[ERROR] segments为空或None")
            context.append("[ERROR] segments为空或None")
            return
            
        for i, segment in enumerate(segments):
            print(f"\n[DEBUG] 处理第{i+1}段，segment内容: {segment}")
            
            try:
                from_name = segment['from'] if segment['from'] != "起点" else "起点"
                to_name = segment['to']
                print(f"[DEBUG] from_name: {from_name}, to_name: {to_name}")
            except KeyError as e:
                print(f"[ERROR] segment缺少必要字段: {e}")
                continue
            except Exception as e:
                print(f"[ERROR] 处理segment基本信息时出错: {e}")
                continue
            
            # 通过名称查找目标机房对象
            from_dc = None
            to_dc = None
            print(f"[DEBUG] 开始查找机房对象，data_centers数量: {len(data_centers)}")
            
            for j, dc in enumerate(data_centers):
                print(f"[DEBUG] 检查第{j+1}个机房: {dc.name}, waypoint_type: {getattr(dc, 'waypoint_type', 'None')}")
                try:
                    if hasattr(dc, 'waypoint_type') and dc.waypoint_type == to_name:
                        to_dc = dc
                        # 将to_name替换为数据中心的名称
                        to_name = dc.name
                        print(f"[DEBUG] 找到目标机房: {to_name}")
                    if hasattr(dc, 'waypoint_type') and dc.waypoint_type == from_name:
                        from_dc = dc
                        # 将from_name替换为数据中心的名称
                        from_name = dc.name
                        print(f"[DEBUG] 找到起始机房: {from_name}")
                except Exception as e:
                    print(f"[ERROR] 处理第{j+1}个机房时出错: {e}")
                    continue
            
            # 打印行程信息和机房属性
            print(f"\n第{i+1}段: {from_name} → {to_name}")
            context.append(f"\n第{i+1}段: {from_name} → {to_name}")
            
            try:
                print(f"  距离: {segment['distance']}米")
                print(f"  用时: {format_duration(segment['duration'])}")
                context.append(f"  距离: {segment['distance']}米")
                context.append(f"  用时: {format_duration(segment['duration'])}")
            except KeyError as e:
                print(f"[ERROR] segment缺少距离或用时字段: {e}")
                continue
            except Exception as e:
                print(f"[ERROR] 处理距离和用时时出错: {e}")
                continue
                
            try:
                print(f"  出发时间: {format_time(segment['departure_time'])}")
                print(f"  到达时间: {format_time(segment['arrival_time'])}")
                context.append(f"  出发时间: {format_time(segment['departure_time'])}")
                context.append(f"  到达时间: {format_time(segment['arrival_time'])}")
            except KeyError as e:
                print(f"[ERROR] segment缺少时间字段: {e}")
                continue
            except Exception as e:
                print(f"[ERROR] 处理时间信息时出错: {e}")
                continue

            try:
                traffic_status = segment['traffic_status']
                print(f"[DEBUG] traffic_status: {traffic_status}")
                print(f"  交通状况: {traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵")
                context.append(f"  交通状况: {traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵")
            except KeyError as e:
                print(f"[ERROR] segment缺少traffic_status字段: {e}")
                continue
            except Exception as e:
                print(f"[ERROR] 处理交通状况时出错: {e}")
                continue
            
            # 如果找到了目标机房，打印其所有属性
            if to_dc:
                power_off_time = power_off_start + datetime.timedelta(minutes=to_dc.backup_time)
                
                print(f"\n  目标机房信息:")
                context.append(f"\n  目标机房信息:")
                print(f"    名称: {to_dc.name}")
                print(f"    等级: {to_dc.level}")
                print(f"    坐标: {to_dc.coordinates}")
                print(f"    备电时长: {to_dc.backup_time}分钟")
                print(f"    备电耗尽时间: {format_time(power_off_time)}")
                print(f"    负载: {to_dc.load_kw}kW")
                print(f"    是否停电: {'是' if to_dc.is_power_off else '否'}")
                if to_dc.assigned_generators:
                    print(f"    分配发电机编号: {to_dc.assigned_generators[0]['id']}")
                    print(f"    分配发电机总功率: {to_dc.total_generator_power}kW")
                else:
                    print(f"    分配发电机: 未分配")
                    print(f"    分配发电机总功率: 0kW")
                context.append(f"    名称: {to_dc.name}")
                context.append(f"    等级: {to_dc.level}")
                context.append(f"    坐标: {to_dc.coordinates}")
                context.append(f"    备电时长: {to_dc.backup_time}分钟")
                context.append(f"    备电耗尽时间: {format_time(power_off_time)}")
                context.append(f"    负载: {to_dc.load_kw}kW")
                context.append(f"    是否停电: {'是' if to_dc.is_power_off else '否'}")
                if to_dc.assigned_generators:
                    context.append(f"    分配发电机编号: {to_dc.assigned_generators[0]['id']}")
                else:
                    context.append(f"    分配发电机: 未分配")
                context.append(f"    分配发电机总功率: {to_dc.total_generator_power}kW")
                # 解析经纬度坐标
                coords = to_dc.coordinates.split(',')
                longitude = float(coords[0]) if len(coords) >= 2 else 0.0
                latitude = float(coords[1]) if len(coords) >= 2 else 0.0
                
                datacenter_info[to_dc.name] = {
                    "backup_time": to_dc.backup_time,
                    "power_off_time": power_off_time,
                    "arrival_time": [format_time(segment['arrival_time'])],
                    "level": to_dc.level,
                    "load_kw": to_dc.load_kw,
                    "assigned_generators": to_dc.assigned_generators,
                    "total_generator_power": to_dc.total_generator_power,
                    "longitude": longitude,
                    "latitude": latitude,
                    "coordinates": to_dc.coordinates,
                    "order": i + 1  # 添加访问顺序
                }
                route_info[to_dc.name] = {
                    "distance": segment['distance'],
                    "duration": segment['duration'],
                    "traffic_status": f"{traffic_status.get('畅通', 0)}处畅通，{traffic_status.get('缓行', 0)}处缓行，{traffic_status.get('拥堵', 0)}处拥堵，{traffic_status.get('严重拥堵', 0)}处严重拥堵",
                }
                print("添加了datacenter")
                
            # 修复：添加空值检查，防止AttributeError
            if to_dc and to_dc.arrival_time:
                power_off_time = power_off_start + datetime.timedelta(minutes=to_dc.backup_time)
                if to_dc.arrival_time > power_off_time:
                    outage_duration = (to_dc.arrival_time - power_off_time).total_seconds()
                    print(f"  ⚠ 停电时长: {format_duration(outage_duration)}")
                    context.append(f"  ⚠ 停电时长: {format_duration(outage_duration)}")
                else:
                    print(f"  ✓ 不会停电")
                    context.append(f"  ✓ 不会停电")
        
        # 打印停电信息
        if has_power_off:
            print("\n警告: 该路径可能导致以下机房停电:")
            context.append("\n警告: 该路径可能导致以下机房停电:")
            for dc in power_off_dcs:
                power_off_time = power_off_start + datetime.timedelta(minutes=dc.backup_time)
                print(f"  {dc.name}: 备电用尽时间 {format_time(power_off_time)}, 预计到达时间 {format_time(dc.arrival_time)}")
                context.append(f"  {dc.name}: 备电用尽时间 {format_time(power_off_time)}, 预计到达时间 {format_time(dc.arrival_time)}")
        else:
            print("\n该路径不会导致任何机房停电")
            context.append("\n该路径不会导致任何机房停电")

        # 构建上下文输入
        context_input = ""
        for c in context:
            context_input += c

        print(f'datacenter_info: {datacenter_info}')
        print(f'route_info: {route_info}')
        
        # 生成 LLM 输出
        from generate import generate
        from llm_service import LLMService
        import asyncio

        llm_output = asyncio.run(generate(
            context=context_input,
            llm=LLMService()
        ))

        print("✓ 成功生成路径规划数据")
    else:
        print("\n未找到有效路径")
        llm_output = "未找到有效路径，请检查输入参数或网络连接。"
    
    # 将route_info字典转换为列表格式
    route_info_list = []
    for dc_name, route_data in route_info.items():
        route_info_list.append({
            "datacenter": dc_name,
            "distance": route_data["distance"],
            "duration": route_data["duration"],
            "traffic_status": route_data["traffic_status"]
        })
    
    return llm_output, html_output, datacenter_info, route_info_list

def generate_route_map_html(driving_result, data_centers=None):
    """
    直接生成HTML地图内容，不打开浏览器
    """
    import folium
    from folium.plugins import AntPath
    
    def get_route_points_from_api_result(api_result):
        if not api_result or 'route' not in api_result or 'paths' not in api_result['route'] or not api_result['route']['paths']:
            return None
        
        steps = api_result['route']['paths'][0]['steps']
        route_points = []
        
        for step in steps:
            if 'polyline' in step:
                points = step['polyline'].split(';')
                for point in points:
                    if point:
                        lng, lat = point.split(',')
                        route_point = [float(lat), float(lng)]
                        route_points.append(route_point)
        
        return route_points
    
    # 获取路线点
    route_points = get_route_points_from_api_result(driving_result)
    
    if not route_points:
        return "<html><body><h1>地图生成失败</h1><p>无法从API结果中提取路线点</p></body></html>"
    
    # 计算地图中心点
    mid_index = len(route_points) // 2
    center_location = route_points[mid_index]
    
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
            location=center_location,
            zoom_start=13,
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
                location=center_location,
                zoom_start=13,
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
                location=center_location,
                zoom_start=13,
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
    
    # 绘制路线
    folium.PolyLine(
        locations=route_points,
        color='blue',
        weight=5,
        opacity=0.7,
        tooltip='路线轨迹'
    ).add_to(m)
    
    # 添加动态路线效果
    AntPath(
        locations=route_points,
        color='red',
        pulse_color='black',
        weight=3,
        opacity=0.6
    ).add_to(m)
    
    # 添加起点和终点标记
    if route_points:
        start_lat, start_lng = route_points[0]
        folium.Marker(
            location=route_points[0],
            popup=f'起点<br>坐标: [{start_lat:.4f}, {start_lng:.4f}]',
            icon=folium.Icon(color='green', icon='play', prefix='fa')
        ).add_to(m)
        
        end_lat, end_lng = route_points[-1]
        folium.Marker(
            location=route_points[-1],
            popup=f'终点<br>坐标: [{end_lat:.4f}, {end_lng:.4f}]',
            icon=folium.Icon(color='red', icon='stop', prefix='fa')
        ).add_to(m)
    
    # 添加机房标记
    if data_centers:
        for dc in data_centers:
            lng, lat = dc.coordinates.split(",")
            folium_coords = [float(lat), float(lng)]
            
            icon_color = 'red' if dc.is_power_off else 'purple'
            icon_name = 'bolt' if dc.is_power_off else 'server'
            
            popup_content = f'<b>{dc.name}</b> {"(停电风险)" if dc.is_power_off else ""}<br>坐标: [纬度={float(lat):.6f}, 经度={float(lng):.6f}]'
            
            # 添加发电机信息
            if hasattr(dc, 'assigned_generators') and dc.assigned_generators:
                popup_content += f'<br>发电机: {dc.assigned_generators[0]["name"]}'
                popup_content += f'<br>功率: {dc.total_generator_power}kW'
            
            folium.Marker(
                location=folium_coords,
                popup=folium.Popup(popup_content, max_width=300),
                icon=folium.Icon(color=icon_color, icon=icon_name, prefix='fa', icon_size=(24, 24)),
            ).add_to(m)
            
            folium.CircleMarker(
                location=folium_coords,
                radius=10,
                color=icon_color,
                fill=True,
                fill_color=icon_color,
                fill_opacity=0.4,
                popup=folium.Popup(popup_content, max_width=300)
            ).add_to(m)
    
    # 返回HTML内容
    return m._repr_html_()


def run_main_multi_team(API_KEY, origin, data_centers, oil_generators=None, n=1, power_off_start=None, power_off_end=None):
    """
    多队人马路径规划函数
    实现"多队任务分配 + 两种优化策略对比"的完整流程
    
    Args:
        API_KEY: 高德地图API密钥
        origin: 起点坐标，格式为"经度,纬度"
        data_centers: 机房列表（DataCenter实例）
        oil_generators: 油机信息列表（可选）
        n: 队伍数量，默认为1
        power_off_start: 停电开始时间（datetime对象），默认为当前时间30分钟后
        power_off_end: 停电结束时间（datetime对象），默认为当前时间2小时后
    
    Returns:
        tuple: (llm_output, plans_list)
        其中 plans_list 是包含两个方案详情的列表
    """
    import math
    from datetime import datetime, timedelta
    import copy
    
    context = []
    
    print(f"\n开始多队人马路径规划 (队伍数量: {n})")
    context.append(f"开始多队人马路径规划 (队伍数量: {n})")
    
    # 打印机房信息
    print(f"\n使用机房信息 ({len(data_centers)}个):")
    context.append(f"使用机房信息 ({len(data_centers)}个):")
    for dc in data_centers:
        context.append(f"  {dc}")
        print(f"  {dc}")
    
    # 处理油机信息
    if oil_generators:
        generators = []
        for i, oil_gen in enumerate(oil_generators):
            generators.append({
                'id': f"oil_gen_{i+1}",
                'name': oil_gen.get('generator_name', f"油机{i+1}"),
                'power_kw': oil_gen.get('generator_power', 0) / 1000,  # 转换为千瓦
                'available': True
            })
        print(f"\n使用传入的油机信息 ({len(generators)}台):")
        context.append(f"使用传入的油机信息 ({len(generators)}台):")
        for gen in generators:
            print(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
            context.append(f"  {gen['name']} ({gen['id']}): {gen['power_kw']}kW")
    else:
        generator_config_file = "generator_config.json"
        generators = load_generator_config(generator_config_file)
        if not generators:
            print(f"\n警告: 无法加载发电机配置")
            context.append(f"警告: 无法加载发电机配置")
            generators = []
    
    # 设置停电时间，如果没有传入则使用默认值
    current_time = datetime.now()
    if power_off_start is None:
        power_off_start = current_time + timedelta(minutes=30)
    if power_off_end is None:
        power_off_end = current_time + timedelta(hours=2)
    
    print(f"\n停电时间: {power_off_start.strftime('%Y-%m-%d %H:%M:%S')} 至 {power_off_end.strftime('%Y-%m-%d %H:%M:%S')}")
    context.append(f"停电时间: {power_off_start.strftime('%Y-%m-%d %H:%M:%S')} 至 {power_off_end.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 步骤1：生成全局优先级列表
    print("\n步骤1: 生成全局优先级列表...")
    sorted_rooms = generate_global_priority_list(data_centers, origin, API_KEY, power_off_start)
    
    # 步骤2：多队任务分配
    print("\n步骤2: 多队任务分配...")
    team_tasks = multi_team_task_allocation(sorted_rooms, origin, n, API_KEY)
    
    # 定义辅助函数：执行优化并生成结果
    def process_optimization(strategy_name, optimization_func, tasks):
        print(f"\n执行策略: {strategy_name}...")
        
        # 深拷贝任务，避免修改原始数据
        current_tasks = copy.deepcopy(tasks)
        
        # 步骤3：单队路径优化
        optimized_teams = []
        for i, team_rooms in enumerate(current_tasks):
            if team_rooms:
                if strategy_name == "速度优先 (V2)":
                    optimized_rooms = optimization_func(team_rooms, origin, API_KEY, power_off_start)
                else:
                    # V1 函数没有 power_off_start 参数
                    optimized_rooms = optimization_func(team_rooms, origin, API_KEY)
                optimized_teams.append(optimized_rooms)
            else:
                optimized_teams.append([])
        
        # 步骤4：油机分配
        all_rooms = [room for team in optimized_teams for room in team]
        allocation_info = "无油机分配"
        if generators and all_rooms:
            # 深拷贝 generators 以免影响下一次
            current_generators = copy.deepcopy(generators)
            allocation_result = allocate_generators(all_rooms, current_generators)
            allocation_info = f"分配成功: {'是' if allocation_result['success'] else '否'}, 浪费功率: {allocation_result['total_waste']:.1f}kW"
        
        # 步骤5：结果整合
        datacenter_info, route_info_list = integrate_results(optimized_teams, origin, power_off_start, power_off_end, API_KEY)
        
        # 生成HTML地图
        html_content = None
        try:
            all_waypoints = []
            for team_rooms in optimized_teams:
                if team_rooms:
                    waypoints = [room.coordinates for room in team_rooms[:-1]]
                    all_waypoints.extend(waypoints)
            
            if optimized_teams and any(optimized_teams):
                destination = None
                for team in optimized_teams:
                    if team:
                        destination = team[-1].coordinates
                        break
                
                if destination:
                    driving_result = get_driving_route(origin, destination, API_KEY, all_waypoints)
                    if driving_result:
                        html_content = generate_route_map_html(driving_result, all_rooms)
        except Exception as e:
            print(f"地图生成失败: {e}")
            html_content = "<html><body><h1>地图生成失败</h1></body></html>"
            
        return {
            "optimized_teams": optimized_teams,
            "allocation_info": allocation_info,
            "datacenter_info": datacenter_info,
            "route_info_list": route_info_list,
            "html_content": html_content
        }

    # 执行两种策略
    # 策略1：保障优先 (V1)
    result_v1 = process_optimization("保障优先 (V1)", single_team_path_optimization, team_tasks)
    
    # 策略2：速度优先 (V2)
    result_v2 = process_optimization("速度优先 (V2)", single_team_path_optimization_v2, team_tasks)
    
    # 构建对比 Context 供 LLM 使用
    context.append("\n=== 方案对比分析 ===")
    
    # 辅助函数：生成详细的行程单
    def generate_itinerary_summary(route_info_list, datacenter_info):
        summary = []
        for team_idx, route in enumerate(route_info_list):
            team_summary = [f"队伍 {team_idx + 1}"]
            # 从 route_info_list 恢复顺序，但 route_info_list 是 dict，顺序不保证
            # 我们需要用 datacenter_info 来排序
            
            # 找出该队的所有机房并按 order 排序
            team_dcs = []
            for name, info in datacenter_info.items():
                if info['team_id'] == team_idx + 1:
                    team_dcs.append(info)
            team_dcs.sort(key=lambda x: x['order'])
            
            for dc in team_dcs:
                # 检查是否断电
                power_status = "正常"
                if dc['power_off_time'] != "无":
                    power_status = f"已断电{dc['power_off_time']}"
                
                team_summary.append(f"- {dc['name']} (等级{dc['level']}, 备电{dc['backup_time']}min, 到达{dc['arrival_time'].split(' ')[1]}, {power_status})")
            
            summary.append("\n".join(team_summary))
        return "\n\n".join(summary)

    itinerary_v1 = generate_itinerary_summary(result_v1['route_info_list'], result_v1['datacenter_info'])
    itinerary_v2 = generate_itinerary_summary(result_v2['route_info_list'], result_v2['datacenter_info'])

    context.append("\n[方案一：保障优先]")
    context.append("特点：严格遵循机房等级，优先保障高等级机房，哪怕路程较远。")
    context.append(f"油机分配情况: {result_v1['allocation_info']}")
    context.append("详细行程:")
    context.append(itinerary_v1)
    
    context.append("\n[方案二：速度优先]")
    context.append("特点：以不断电为底线，允许打破等级限制，优先选择顺路方案以减少总耗时。")
    context.append(f"油机分配情况: {result_v2['allocation_info']}")
    context.append("详细行程:")
    context.append(itinerary_v2)
    
    context.append("\n请对比两种方案，指出它们的区别，并给出推荐建议。")
    context.append("注意：请严格基于上述[详细行程]中的数据进行分析，不要编造队伍分配情况。")

    # 生成LLM输出
    context_input = "\n".join(context)
    try:
        from generate import generate
        from llm_service import LLMService
        import asyncio
        llm_output = asyncio.run(generate(
            context=context_input,
            llm=LLMService()
        ))
    except Exception as e:
        print(f"LLM生成失败: {e}")
        llm_output = "路径规划完成，包含两种方案供选择。"
    
    # 构造返回结构
    plans_list = [
        {
            "plan_type": "security_first",
            "plan_name": "保障优先方案 (等级优先)",
            "html_output": result_v1['html_content'],
            "datacenter_info": result_v1['datacenter_info'],
            "route_info": result_v1['route_info_list']
        },
        {
            "plan_type": "speed_first",
            "plan_name": "速度优先方案 (时间窗优先)",
            "html_output": result_v2['html_content'],
            "datacenter_info": result_v2['datacenter_info'],
            "route_info": result_v2['route_info_list']
        }
    ]
    
    print(f"\n✓ 多队人马路径规划完成 (双方案)")
    
    return llm_output, plans_list


def generate_global_priority_list(data_centers, origin, api_key, power_off_start=None):
    """
    步骤1：生成全局优先级列表
    按level降序、deadline(停电时间+备电时长)升序、与起点距离升序排序
    """
    if power_off_start is None:
        power_off_start = datetime.datetime.now() + datetime.timedelta(minutes=30)

    print("  正在计算机房与起点的距离...")
    
    # 计算每个机房与起点的距离和死线
    for dc in data_centers:
        try:
            # 计算死线
            start_time = getattr(dc, 'outage_start', None) or power_off_start
            dc._deadline = start_time + datetime.timedelta(minutes=dc.backup_time)

            # 使用高德API计算实际行驶距离和时间
            result = get_driving_route(origin, dc.coordinates, api_key)
            if result and 'route' in result and 'paths' in result['route'] and result['route']['paths']:
                # 获取距离（米）和时间（秒）
                path = result['route']['paths'][0]
                dc._distance_from_origin = float(path.get('distance', 999999))
                dc._duration_from_origin = float(path.get('duration', 999999))
            else:
                # 备用方案：计算直线距离
                dc._distance_from_origin = calculate_straight_distance(origin, dc.coordinates)
                dc._duration_from_origin = dc._distance_from_origin / 50 * 3.6  # 假设50km/h平均速度
        except Exception as e:
            print(f"    计算{dc.name}距离失败: {e}")
            dc._distance_from_origin = 999999
            dc._duration_from_origin = 999999
    
    # 按优先级排序
    sorted_rooms = sorted(data_centers, key=lambda dc: (
        dc.level,  # level升序（1级最高优先级）
        dc._deadline,  # deadline升序（越早断电越优先）
        dc._distance_from_origin  # 距离升序（距离近的优先）
    ))
    
    print(f"  排序完成，优先级顺序:")
    for i, dc in enumerate(sorted_rooms[:5]):  # 只显示前5个
        print(f"    {i+1}. {dc.name} (等级{dc.level}, 死线{dc._deadline.strftime('%H:%M:%S')}, 距离{dc._distance_from_origin/1000:.1f}km)")
    
    return sorted_rooms


def calculate_straight_distance(coord1, coord2):
    """
    计算两点间的直线距离（米）
    """
    try:
        lon1, lat1 = map(float, coord1.split(','))
        lon2, lat2 = map(float, coord2.split(','))
        
        # 使用Haversine公式计算球面距离
        R = 6371000  # 地球半径（米）
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        distance = R * c
        
        return distance
    except:
        return 999999


def multi_team_task_allocation(sorted_rooms, origin, n, api_key):
    """
    步骤2：多队任务分配算法
    基于预估耗时和地理集中度的核心指标
    """
    if n >= len(sorted_rooms):
        # 每个机房分配给单独队伍
        print(f"  队伍数量({n}) >= 机房数量({len(sorted_rooms)})，每个机房分配给单独队伍")
        team_tasks = []
        for i in range(n):
            if i < len(sorted_rooms):
                team_tasks.append([sorted_rooms[i]])
            else:
                team_tasks.append([])
        return team_tasks
    
    # 初始化队伍信息
    teams = []
    for i in range(n):
        teams.append({
            'id': i,
            'current_end': origin,
            'total_duration': 0,
            'assigned_rooms': [],
            'coords_set': set()
        })
    
    print(f"  开始分配{len(sorted_rooms)}个机房到{n}个队伍...")
    
    # 迭代分配机房
    for idx, dc in enumerate(sorted_rooms):
        print(f"    分配机房 {idx+1}/{len(sorted_rooms)}: {dc.name}")
        
        best_team_idx = 0
        best_score = float('inf')
        
        # 计算每个队伍分配该机房后的评分
        for team_idx, team in enumerate(teams):
            # 计算新的预估耗时
            try:
                result = get_driving_route(team['current_end'], dc.coordinates, api_key)
                if result and 'route' in result and 'paths' in result['route'] and result['route']['paths']:
                    travel_time = float(result['route']['paths'][0].get('duration', 0))
                else:
                    # 备用方案：基于直线距离估算
                    distance = calculate_straight_distance(team['current_end'], dc.coordinates)
                    travel_time = distance / 50 * 3.6  # 假设50km/h平均速度
            except:
                travel_time = 3600  # 默认1小时
            
            new_duration = team['total_duration'] + travel_time
            
            # 计算地理集中度（与已分配机房的平均距离）
            if team['assigned_rooms']:
                total_distance = 0
                for assigned_dc in team['assigned_rooms']:
                    distance = calculate_straight_distance(dc.coordinates, assigned_dc.coordinates)
                    total_distance += distance
                avg_distance = total_distance / len(team['assigned_rooms'])
            else:
                # 如果队伍还没有分配机房，计算与起点的距离
                avg_distance = calculate_straight_distance(dc.coordinates, origin)
            
            # 综合评分：优先考虑负载均衡，辅助考虑地理集中
            score = new_duration + avg_distance * 0.001  # 距离权重较小
            
            if score < best_score:
                best_score = score
                best_team_idx = team_idx
        
        # 检查是否有多个队伍的耗时差值在60秒内
        candidate_teams = []
        for team_idx, team in enumerate(teams):
            try:
                result = get_driving_route(team['current_end'], dc.coordinates, api_key)
                if result and 'route' in result and 'paths' in result['route'] and result['route']['paths']:
                    travel_time = float(result['route']['paths'][0].get('duration', 0))
                else:
                    distance = calculate_straight_distance(team['current_end'], dc.coordinates)
                    travel_time = distance / 50 * 3.6
            except:
                travel_time = 3600
            
            new_duration = team['total_duration'] + travel_time
            candidate_teams.append((team_idx, new_duration))
        
        # 找到最小耗时
        min_duration = min(candidate_teams, key=lambda x: x[1])[1]
        
        # 筛选耗时差值在60秒内的队伍
        close_teams = [(idx, duration) for idx, duration in candidate_teams if duration - min_duration <= 60]
        
        if len(close_teams) > 1:
            # 在耗时相近的队伍中选择地理集中度最好的
            best_geo_team = None
            best_geo_score = float('inf')
            
            for team_idx, _ in close_teams:
                team = teams[team_idx]
                if team['assigned_rooms']:
                    total_distance = 0
                    for assigned_dc in team['assigned_rooms']:
                        distance = calculate_straight_distance(dc.coordinates, assigned_dc.coordinates)
                        total_distance += distance
                    avg_distance = total_distance / len(team['assigned_rooms'])
                else:
                    avg_distance = calculate_straight_distance(dc.coordinates, origin)
                
                if avg_distance < best_geo_score:
                    best_geo_score = avg_distance
                    best_geo_team = team_idx
            
            best_team_idx = best_geo_team
        
        # 分配机房给选中的队伍
        selected_team = teams[best_team_idx]
        selected_team['assigned_rooms'].append(dc)
        selected_team['coords_set'].add(dc.coordinates)
        
        # 更新队伍状态
        try:
            result = get_driving_route(selected_team['current_end'], dc.coordinates, api_key)
            if result and 'route' in result and 'paths' in result['route'] and result['route']['paths']:
                travel_time = float(result['route']['paths'][0].get('duration', 0))
            else:
                distance = calculate_straight_distance(selected_team['current_end'], dc.coordinates)
                travel_time = distance / 50 * 3.6
        except:
            travel_time = 3600
        
        selected_team['total_duration'] += travel_time
        selected_team['current_end'] = dc.coordinates
        
        print(f"      -> 分配给队伍{best_team_idx+1} (预估总耗时: {selected_team['total_duration']/60:.1f}分钟)")
    
    # 返回每个队伍的机房列表
    team_tasks = [team['assigned_rooms'] for team in teams]
    
    print(f"  分配完成:")
    for i, rooms in enumerate(team_tasks):
        print(f"    队伍{i+1}: {len(rooms)}个机房")
    
    return team_tasks


def single_team_path_optimization(assigned_rooms, origin, api_key):
    """
    步骤3：单队路径优化（2-opt贪心调整）
    保持级别优先原则
    """
    if len(assigned_rooms) <= 1:
        return assigned_rooms
    
    print(f"    优化队伍路径 ({len(assigned_rooms)}个机房)...")
    
    # 初始顺序：保留分配时的顺序（确保同队内高级别机房优先访问）
    optimized_rooms = assigned_rooms.copy()
    
    # 2-opt贪心调整
    improved = True
    iteration = 0
    max_iterations = len(assigned_rooms) * 2  # 限制迭代次数
    
    while improved and iteration < max_iterations:
        improved = False
        iteration += 1
        
        for i in range(len(optimized_rooms) - 1):
            dc_i = optimized_rooms[i]
            dc_j = optimized_rooms[i + 1]
            
            # 检查是否可以交换（不能让高级别机房被延后）
            if dc_j.level <= dc_i.level:  # 只有当j的级别不高于i时才考虑交换
                try:
                    # 计算原顺序的行驶时间
                    if i == 0:
                        from_coord = origin
                    else:
                        from_coord = optimized_rooms[i-1].coordinates
                    
                    result1 = get_driving_route(from_coord, dc_i.coordinates, api_key)
                    result2 = get_driving_route(dc_i.coordinates, dc_j.coordinates, api_key)
                    
                    if result1 and result2 and 'route' in result1 and 'route' in result2:
                        t1 = float(result1['route']['paths'][0].get('duration', 0)) + \
                             float(result2['route']['paths'][0].get('duration', 0))
                    else:
                        continue
                    
                    # 计算交换后的行驶时间
                    result3 = get_driving_route(from_coord, dc_j.coordinates, api_key)
                    result4 = get_driving_route(dc_j.coordinates, dc_i.coordinates, api_key)
                    
                    if result3 and result4 and 'route' in result3 and 'route' in result4:
                        t2 = float(result3['route']['paths'][0].get('duration', 0)) + \
                             float(result4['route']['paths'][0].get('duration', 0))
                    else:
                        continue
                    
                    # 如果交换后时间更短，则交换
                    if t2 < t1:
                        optimized_rooms[i], optimized_rooms[i + 1] = optimized_rooms[i + 1], optimized_rooms[i]
                        improved = True
                        print(f"      交换 {dc_i.name} 和 {dc_j.name} (节省 {(t1-t2)/60:.1f}分钟)")
                        break  # 重新开始检查
                
                except Exception as e:
                    print(f"      优化过程中出错: {e}")
                    continue
    
    print(f"      优化完成 (迭代{iteration}次)")
    return optimized_rooms


def single_team_path_optimization_v2(assigned_rooms, origin, api_key, power_off_start=None):
    """
    步骤3：单队路径优化 V2 (最紧急插入 + 2-Opt)
    策略：
    1. 初始构建：不再按等级排序，而是根据"紧急度"和"距离"动态构建初始路径。
       - 如果有机房快要断电（Slack Time < 阈值），优先访问最紧急的。
       - 否则，优先访问距离最近的（Nearest Neighbor），保证顺路。
    2. 优化：使用带时间窗约束的 2-Opt 算法消除折返。
    """
    if len(assigned_rooms) <= 1:
        return assigned_rooms
    
    if power_off_start is None:
        power_off_start = datetime.datetime.now() + timedelta(minutes=30)
        
    print(f"    [V2] 优化队伍路径 ({len(assigned_rooms)}个机房)...")
    
    # ==========================================
    # 阶段一：基于紧急度的贪心构建 (Construction)
    # ==========================================
    
    unvisited = assigned_rooms.copy()
    current_loc = origin
    current_time = datetime.datetime.now() # 模拟当前时间
    # 注意：这里我们假设从现在出发。如果多队并发，这里应该是统一出发时间。
    # 为了算法一致性，我们假设出发时间为 now
    
    constructed_path = []
    
    while unvisited:
        # 1. 计算每个候选机房的指标
        candidates = []
        for dc in unvisited:
            # 估算行程时间 (优先用缓存或直线距离)
            dist = calculate_straight_distance(current_loc, dc.coordinates)
            travel_time_sec = dist / 50 * 3.6  # 50km/h
            arrival_time = current_time + timedelta(seconds=travel_time_sec)
            
            # 计算死线
            # 优先使用机房独立的停电时间，否则使用全局停电时间
            if dc.outage_start:
                outage_start = dc.outage_start
            else:
                outage_start = power_off_start
                
            deadline = outage_start + timedelta(minutes=dc.backup_time)
            
            # 计算松弛时间 (Slack Time)
            slack_time_sec = (deadline - arrival_time).total_seconds()
            
            candidates.append({
                'dc': dc,
                'travel_time': travel_time_sec,
                'slack_time': slack_time_sec,
                'dist': dist
            })
        
        # 2. 决策：选择下一个机房
        # 阈值：如果 slack_time 小于 30分钟 (1800秒)，视为紧急
        EMERGENCY_THRESHOLD = 1800 
        
        # 筛选出紧急机房
        emergency_candidates = [c for c in candidates if c['slack_time'] < EMERGENCY_THRESHOLD]
        
        if emergency_candidates:
            # 策略A：如果有紧急情况，必须先救最急的 (Min Slack)
            # 哪怕它很远，也得去，否则就断电了
            best_choice = min(emergency_candidates, key=lambda x: x['slack_time'])
            reason = "紧急救火"
        else:
            # 策略B：如果没有紧急情况，去最近的 (Nearest Neighbor)
            # 这样最顺路，能节省总时间，为后面留出更多余量
            best_choice = min(candidates, key=lambda x: x['dist'])
            reason = "最近顺路"
            
        # 3. 更新状态
        chosen_dc = best_choice['dc']
        constructed_path.append(chosen_dc)
        unvisited.remove(chosen_dc)
        
        # 更新当前时间和位置
        # 使用API获取真实耗时以确保准确性
        try:
            route_result = get_driving_route(current_loc, chosen_dc.coordinates, api_key)
            if route_result and 'route' in route_result and 'paths' in route_result['route']:
                real_duration = float(route_result['route']['paths'][0].get('duration', 0))
            else:
                real_duration = best_choice['travel_time']
        except:
            real_duration = best_choice['travel_time']
            
        current_loc = chosen_dc.coordinates
        # 加上行程时间 + 操作时间(10min)
        current_time += timedelta(seconds=real_duration) + timedelta(minutes=10)
        
        # print(f"      -> 选定 {chosen_dc.name} ({reason}, Slack: {best_choice['slack_time']/60:.1f}m)")

    # ==========================================
    # 阶段二：带软约束的 2-Opt 优化 (Improvement)
    # 策略：允许断电，只要能显著减少总断电时间或总路程
    # ==========================================
    
    optimized_rooms = constructed_path
    improved = True
    iteration = 0
    max_iterations = len(assigned_rooms) * 3
    
    while improved and iteration < max_iterations:
        improved = False
        iteration += 1
        
        for i in range(len(optimized_rooms) - 1):
            dc_i = optimized_rooms[i]
            dc_j = optimized_rooms[i + 1]
            
            # 计算交换前的成本
            if i == 0:
                from_coord = origin
            else:
                from_coord = optimized_rooms[i-1].coordinates
                
            # 计算路程成本
            # 1. from -> i
            result_fi = get_driving_route(from_coord, dc_i.coordinates, api_key)
            t_fi = float(result_fi['route']['paths'][0]['duration']) if result_fi else 3600
            
            # 2. i -> j
            result_ij = get_driving_route(dc_i.coordinates, dc_j.coordinates, api_key)
            t_ij = float(result_ij['route']['paths'][0]['duration']) if result_ij else 3600
            
            current_travel_time = t_fi + t_ij
            
            # 3. from -> j
            result_fj = get_driving_route(from_coord, dc_j.coordinates, api_key)
            t_fj = float(result_fj['route']['paths'][0]['duration']) if result_fj else 3600
            
            # 4. j -> i
            result_ji = get_driving_route(dc_j.coordinates, dc_i.coordinates, api_key)
            t_ji = float(result_ji['route']['paths'][0]['duration']) if result_ji else 3600
            
            new_travel_time = t_fj + t_ji
            
            # 辅助函数：计算某条路径的总断电时间（罚分）
            def calculate_penalty(path_segment, start_time, start_loc):
                total_penalty = 0
                curr_t = start_time
                curr_l = start_loc
                for dc in path_segment:
                    # 估算行程
                    try:
                        # 简单估算避免大量API调用，或者使用上面的 t_xx 结果
                        dist = calculate_straight_distance(curr_l, dc.coordinates)
                        travel = dist / 50 * 3.6
                    except:
                        travel = 3600
                    
                    curr_t += timedelta(seconds=travel)
                    if dc.outage_start:
                        deadline = dc.outage_start + timedelta(minutes=dc.backup_time)
                    else:
                        deadline = power_off_start + timedelta(minutes=dc.backup_time)
                    
                    if curr_t > deadline:
                        total_penalty += (curr_t - deadline).total_seconds()
                    
                    curr_t += timedelta(minutes=10) # 操作
                    curr_l = dc.coordinates
                return total_penalty

            # 估算到达 from_coord 的时间
            arrival_at_from = datetime.datetime.now() # 简化：假设现在出发
            # 实际应该累加 optimized_rooms[:i] 的时间
            curr = origin
            for k in range(i):
                d = calculate_straight_distance(curr, optimized_rooms[k].coordinates)
                arrival_at_from += timedelta(seconds=d/50*3.6 + 600)
                curr = optimized_rooms[k].coordinates

            # 计算交换前的断电惩罚 (只关注涉及的两个点及后续影响，简化为只关注这两点)
            # 原序: from -> i -> j
            # 到达 i
            arr_i = arrival_at_from + timedelta(seconds=t_fi)
            if dc_i.outage_start:
                dead_i = dc_i.outage_start + timedelta(minutes=dc_i.backup_time)
            else:
                dead_i = power_off_start + timedelta(minutes=dc_i.backup_time)
            pen_i = max(0, (arr_i - dead_i).total_seconds())
            
            # 到达 j
            arr_j = arr_i + timedelta(minutes=10) + timedelta(seconds=t_ij)
            if dc_j.outage_start:
                dead_j = dc_j.outage_start + timedelta(minutes=dc_j.backup_time)
            else:
                dead_j = power_off_start + timedelta(minutes=dc_j.backup_time)
            pen_j = max(0, (arr_j - dead_j).total_seconds())
            
            current_penalty = pen_i + pen_j
            
            # 计算交换后的断电惩罚
            # 新序: from -> j -> i
            # 到达 j
            arr_j_new = arrival_at_from + timedelta(seconds=t_fj)
            pen_j_new = max(0, (arr_j_new - dead_j).total_seconds())
            
            # 到达 i
            arr_i_new = arr_j_new + timedelta(minutes=10) + timedelta(seconds=t_ji)
            pen_i_new = max(0, (arr_i_new - dead_i).total_seconds())
            
            new_penalty = pen_j_new + pen_i_new
            
            # 综合评分：Cost = TravelTime + Penalty * Weight
            # 这里的 Weight 决定了我们多大程度上容忍断电。
            # 如果是“速度优先”，我们希望在 Penalty 不恶化太多的情况下，尽可能减少 TravelTime
            # 或者：如果 Penalty 减少了，TravelTime 稍微增加也行（救活了机房）
            
            # 逻辑：
            # 1. 如果新方案能救活更多机房 (Penalty 显著减少)，接受
            # 2. 如果新方案 Penalty 不变（都不断电，或都断电程度一样），且 TravelTime 减少，接受
            
            is_better = False
            
            if new_penalty < current_penalty - 60: # 减少至少1分钟断电
                is_better = True
                reason = f"减少断电 {int(current_penalty - new_penalty)}s"
            elif abs(new_penalty - current_penalty) <= 60: # 断电情况基本持平
                if new_travel_time < current_travel_time: # 时间更短
                    is_better = True
                    reason = f"时间优化 {int(current_travel_time - new_travel_time)}s"
            
            if is_better:
                # 执行交换
                temp_path = optimized_rooms.copy()
                temp_path[i], temp_path[i+1] = temp_path[i+1], temp_path[i]
                optimized_rooms = temp_path
                improved = True
                print(f"      [V2] 交换 {dc_i.name} 和 {dc_j.name} ({reason})")
                break # Restart 2-opt
                    
    return optimized_rooms


def integrate_results(optimized_teams, origin, power_off_start, power_off_end, api_key):
    """
    步骤5：结果整合
    填充 datacenter_info 和 route_info 列表
    优化后的route_info采用与单队接口一致的简洁结构
    """
    datacenter_info = {}
    route_info_list = []
    
    for team_idx, team_rooms in enumerate(optimized_teams):
        if not team_rooms:
            # 空队伍，返回简化的路径信息
            route_info_list.append({})
            continue
        
        # 为该队伍构建简化的route_info（按机房名称组织）
        team_route_info = {}
        current_coord = origin
        current_time = datetime.datetime.now()
        
        for order, room in enumerate(team_rooms, 1):
            try:
                # 获取到该机房的路径信息
                driving_result = get_driving_route(current_coord, room.coordinates, api_key)
                
                if driving_result and 'route' in driving_result and 'paths' in driving_result['route']:
                    path = driving_result['route']['paths'][0]
                    distance = float(path.get('distance', 0))
                    duration = float(path.get('duration', 0))
                    
                    # 统计交通状况（简化版本）
                    traffic_counts = {"畅通": 0, "缓行": 0, "拥堵": 0, "严重拥堵": 0}
                    polylines = []
                    if 'steps' in path:
                        for step in path['steps']:
                            traffic_status = step.get('tmcs', [])
                            for tmc in traffic_status:
                                status = tmc.get('status', '畅通')
                                if status in traffic_counts:
                                    traffic_counts[status] += 1
                            
                            # 收集路径坐标
                            if 'polyline' in step:
                                polylines.append(step['polyline'])
                    
                    full_polyline = ";".join(polylines)
                    traffic_summary = f"{traffic_counts['畅通']}处畅通，{traffic_counts['缓行']}处缓行，{traffic_counts['拥堵']}处拥堵，{traffic_counts['严重拥堵']}处严重拥堵"
                else:
                    # 备用方案：使用直线距离估算
                    distance = calculate_straight_distance(current_coord, room.coordinates)
                    duration = distance / 50 * 3.6  # 假设50km/h平均速度
                    traffic_summary = "1处畅通，0处缓行，0处拥堵，0处严重拥堵"
                    full_polyline = ""
                
                # 构建简化的路径信息（与单队接口格式一致）
                team_route_info[room.name] = {
                    "distance": f"{distance/1000:.1f}km",
                    "duration": f"{int(duration//60)}分{int(duration%60)}秒",
                    "traffic_status": traffic_summary,
                    "polyline": full_polyline
                }
                
                # 更新当前位置和时间
                current_coord = room.coordinates
                current_time += datetime.timedelta(seconds=duration)
                
            except Exception as e:
                print(f"    计算队伍{team_idx+1}到{room.name}的路径失败: {e}")
                # 使用默认值
                team_route_info[room.name] = {
                    "distance": "未知",
                    "duration": "未知", 
                    "traffic_status": "0处畅通，0处缓行，0处拥堵，0处严重拥堵"
                }
            
            # 填充 datacenter_info
            # 计算停电时间
            room_outage_start = getattr(room, 'outage_start', None) or power_off_start
            room_outage_end = getattr(room, 'outage_end', None) or power_off_end
            
            backup_end_time = room_outage_start + datetime.timedelta(minutes=room.backup_time)
            if current_time > backup_end_time:
                power_off_duration = current_time - backup_end_time
                power_off_time = f"{int(power_off_duration.total_seconds() // 60)}分钟"
            else:
                power_off_time = "无"
            
            datacenter_info[room.name] = {
                "name": room.name,
                "level": room.level,
                "coordinates": room.coordinates,
                "backup_time": room.backup_time,
                "load_kw": room.load_kw,
                "team_id": team_idx + 1,
                "order": order,
                "arrival_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
                "power_off_time": power_off_time,
                "power_off_start": room_outage_start.strftime("%Y-%m-%d %H:%M:%S"),
                "power_off_end": room_outage_end.strftime("%Y-%m-%d %H:%M:%S"),
                "assigned_generators": getattr(room, 'assigned_generators', []),
                "total_generator_power": getattr(room, 'total_generator_power', 0)
            }
        
        # 添加该队伍的简化路径信息
        route_info_list.append(team_route_info)
    
    print(f"    结果整合完成: {len(route_info_list)}条路径, {len(datacenter_info)}个机房")
    return datacenter_info, route_info_list