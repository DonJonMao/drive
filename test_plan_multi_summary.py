#!/usr/bin/env python3
"""
测试 POST /api/route/plan_multi 接口并展示返回结构概要
"""

import requests
import json
from datetime import datetime, timedelta

def analyze_structure(data, prefix="", max_depth=3, current_depth=0):
    """递归分析数据结构"""
    if current_depth >= max_depth:
        return f"{prefix}... (深度限制)"
    
    if isinstance(data, dict):
        result = f"{prefix}dict (键数量: {len(data)})\n"
        for key, value in list(data.items())[:5]:  # 只显示前5个键
            result += f"{prefix}  ├─ {key}: "
            if isinstance(value, (dict, list)):
                result += f"{type(value).__name__} "
                if isinstance(value, list):
                    result += f"(长度: {len(value)})"
                elif isinstance(value, dict):
                    result += f"(键数量: {len(value)})"
                result += "\n"
                if current_depth < max_depth - 1:
                    result += analyze_structure(value, prefix + "    ", max_depth, current_depth + 1)
            else:
                result += f"{type(value).__name__} = {str(value)[:50]}{'...' if len(str(value)) > 50 else ''}\n"
        if len(data) > 5:
            result += f"{prefix}  └─ ... 还有 {len(data) - 5} 个键\n"
    elif isinstance(data, list):
        result = f"{prefix}list (长度: {len(data)})\n"
        if data:
            result += f"{prefix}  ├─ [0]: "
            if isinstance(data[0], (dict, list)):
                result += f"{type(data[0]).__name__} "
                if isinstance(data[0], list):
                    result += f"(长度: {len(data[0])})"
                elif isinstance(data[0], dict):
                    result += f"(键数量: {len(data[0])})"
                result += "\n"
                if current_depth < max_depth - 1:
                    result += analyze_structure(data[0], prefix + "    ", max_depth, current_depth + 1)
            else:
                result += f"{type(data[0]).__name__} = {str(data[0])[:50]}{'...' if len(str(data[0])) > 50 else ''}\n"
            if len(data) > 1:
                result += f"{prefix}  └─ ... 还有 {len(data) - 1} 个元素\n"
    else:
        result = f"{prefix}{type(data).__name__} = {str(data)[:100]}{'...' if len(str(data)) > 100 else ''}\n"
    
    return result

def test_plan_multi_api():
    """测试多队人马路径规划接口"""
    
    url = "http://localhost:8001/api/route/plan_multi"
    
    test_data = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 2,
        "data_centers": [
            {
                "name": "核心机房A",
                "level": 1,
                "coordinates": "116.407428,39.91923",
                "backup_time": 30,
                "load_kw": 500.0
            },
            {
                "name": "重要机房B", 
                "level": 2,
                "coordinates": "116.387428,39.89923",
                "backup_time": 60,
                "load_kw": 300.0
            }
        ],
        "oil_generators": [
            {
                "generator_name": "大功率油机1",
                "generator_power": 800000,
                "district": "朝阳区",
                "city": "北京"
            }
        ],
        "power_off_start": (datetime.now() + timedelta(minutes=45)).isoformat(),
        "power_off_end": (datetime.now() + timedelta(hours=3)).isoformat()
    }
    
    print("=" * 80)
    print("POST /api/route/plan_multi 接口测试")
    print("=" * 80)
    
    try:
        response = requests.post(url, json=test_data, timeout=60)
        
        print(f"📊 状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            
            print("\n✅ 请求成功!")
            print("\n📋 返回数据结构分析:")
            print("=" * 60)
            
            # 顶层结构
            print("🔸 顶层结构:")
            for key, value in result.items():
                print(f"  ├─ {key}: {type(value).__name__}", end="")
                if isinstance(value, str):
                    print(f" (长度: {len(value)})")
                elif isinstance(value, (list, dict)):
                    if isinstance(value, list):
                        print(f" (长度: {len(value)})")
                    else:
                        print(f" (键数量: {len(value)})")
                else:
                    print(f" = {value}")
            
            # 详细分析主要字段
            print("\n🔸 主要字段详细结构:")
            
            # datacenter_info
            if 'datacenter_info' in result:
                print("\n📍 datacenter_info:")
                datacenter_info = result['datacenter_info']
                for room_name, room_data in datacenter_info.items():
                    print(f"  ├─ {room_name}:")
                    for key, value in room_data.items():
                        print(f"    ├─ {key}: {type(value).__name__} = {str(value)[:50]}{'...' if len(str(value)) > 50 else ''}")
                    break  # 只显示第一个机房的详细结构
                if len(datacenter_info) > 1:
                    print(f"  └─ ... 还有 {len(datacenter_info) - 1} 个机房")
            
            # route_info
            if 'route_info' in result:
                print("\n🛣️ route_info:")
                route_info = result['route_info']
                for i, route in enumerate(route_info):
                    print(f"  ├─ 路径 {i+1}:")
                    for key, value in route.items():
                        if key == 'segments' and isinstance(value, list):
                            print(f"    ├─ {key}: list (长度: {len(value)}) - 路径段详情")
                        elif key == 'waypoints' and isinstance(value, list):
                            print(f"    ├─ {key}: list (长度: {len(value)}) - 途经点")
                        else:
                            print(f"    ├─ {key}: {type(value).__name__} = {str(value)[:50]}{'...' if len(str(value)) > 50 else ''}")
                    break  # 只显示第一条路径的详细结构
                if len(route_info) > 1:
                    print(f"  └─ ... 还有 {len(route_info) - 1} 条路径")
            
            print(f"\n📊 数据统计:")
            print(f"  ├─ 机房数量: {len(result.get('datacenter_info', {}))}")
            print(f"  ├─ 路径数量: {len(result.get('route_info', []))}")
            print(f"  ├─ context_input 长度: {len(result.get('context_input', ''))}")
            print(f"  └─ html_output 长度: {len(result.get('html_output', ''))}")
            
        else:
            print(f"\n❌ 请求失败!")
            print(f"错误信息: {response.text}")
            
    except Exception as e:
        print(f"\n💥 发生异常: {str(e)}")

if __name__ == "__main__":
    test_plan_multi_api()