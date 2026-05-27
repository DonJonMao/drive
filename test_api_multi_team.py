#!/usr/bin/env python3
"""
多队人马路径规划 API 端点测试脚本
"""

import requests
import json
import time
from typing import Dict, Any
from datetime import datetime, timedelta

def test_api_endpoint():
    """测试多队人马路径规划 API 端点"""
    
    # API 端点 URL（假设服务运行在本地8000端口）
    base_url = "http://localhost:8000"
    endpoint = f"{base_url}/api/route/plan_multi"
    
    # 测试数据
    test_data = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 2,  # 2个队伍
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
            },
            {
                "name": "核心机房C",
                "level": 1,
                "coordinates": "116.417428,39.92923",
                "backup_time": 45,
                "load_kw": 600.0
            },
            {
                "name": "普通机房D",
                "level": 3,
                "coordinates": "116.377428,39.88923",
                "backup_time": 90,
                "load_kw": 200.0
            }
        ],
        "oil_generators": [
            {
                "id": "oil_gen_1",
                "name": "大功率油机1",
                "power_kw": 800.0,
                "area": "北京市",
                "city": "北京"
            },
            {
                "id": "oil_gen_2",
                "name": "中功率油机2",
                "power_kw": 500.0,
                "area": "北京市",
                "city": "北京"
            },
            {
                "id": "oil_gen_3",
                "name": "中功率油机3",
                "power_kw": 400.0,
                "area": "北京市",
                "city": "北京"
            }
        ],
        # 添加停电时间参数（可选）
        "power_off_start": (datetime.now() + timedelta(minutes=45)).isoformat(),
        "power_off_end": (datetime.now() + timedelta(hours=3)).isoformat()
    }
    
    print("=" * 60)
    print("多队人马路径规划 API 端点测试")
    print("=" * 60)
    
    try:
        print(f"发送请求到: {endpoint}")
        print(f"队伍数量: {test_data['n']}")
        print(f"机房数量: {len(test_data['data_centers'])}")
        print(f"油机数量: {len(test_data['oil_generators'])}")
        print()
        
        # 发送 POST 请求
        response = requests.post(
            endpoint,
            json=test_data,
            headers={"Content-Type": "application/json"},
            timeout=120  # 2分钟超时
        )
        
        print(f"响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✓ API 请求成功")
            print(f"成功状态: {result.get('success')}")
            print(f"消息: {result.get('message')}")
            
            # 检查返回数据结构
            datacenter_info = result.get('datacenter_info', {})
            route_info = result.get('route_info', [])
            
            print(f"机房信息数量: {len(datacenter_info)}")
            print(f"路径信息数量: {len(route_info)}")
            
            # 显示机房信息
            print("\n机房信息:")
            for room_name, info in datacenter_info.items():
                print(f"  {room_name}:")
                print(f"    到达时间: {info.get('arrival_time')}")
                print(f"    停电时间: {info.get('power_off_time')}")
                print(f"    分配油机: {info.get('assigned_generator')}")
                print(f"    队伍编号: {info.get('team_id')}")
            
            # 显示路径信息
            print(f"\n路径信息 (共{len(route_info)}条):")
            for i, route in enumerate(route_info, 1):
                print(f"  路径{i}:")
                print(f"    总距离: {route.get('total_distance', 'N/A')}")
                print(f"    总时间: {route.get('total_duration', 'N/A')}")
                print(f"    机房数量: {len(route.get('segments', []))}")
            
            # 检查数据一致性
            print(f"\n数据一致性检查:")
            expected_teams = test_data['n']
            actual_routes = len(route_info)
            print(f"  期望队伍数: {expected_teams}")
            print(f"  实际路径数: {actual_routes}")
            
            if actual_routes >= expected_teams:
                print("  ✓ 路径数量符合预期")
            else:
                print("  ✗ 路径数量不符合预期")
            
            return True
            
        else:
            print(f"✗ API 请求失败")
            print(f"错误信息: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("✗ 连接失败: 无法连接到API服务器")
        print("请确保API服务器正在运行 (python -m uvicorn api:app --reload)")
        return False
    except requests.exceptions.Timeout:
        print("✗ 请求超时: API响应时间过长")
        return False
    except Exception as e:
        print(f"✗ 测试失败: {str(e)}")
        return False

def test_edge_cases():
    """测试边界情况"""
    print("\n" + "=" * 60)
    print("边界情况测试")
    print("=" * 60)
    
    base_url = "http://localhost:8000"
    endpoint = f"{base_url}/api/route/plan_multi"
    
    # 测试用例1: 队伍数量大于机房数量
    test_case_1 = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 5,  # 5个队伍
        "data_centers": [
            {
                "name": "机房A",
                "level": 1,
                "coordinates": "116.407428,39.91923",
                "backup_time": 30,
                "load_kw": 500.0
            },
            {
                "name": "机房B",
                "level": 2,
                "coordinates": "116.387428,39.89923",
                "backup_time": 60,
                "load_kw": 300.0
            }
        ],
        "oil_generators": []
    }
    
    print("测试用例1: 队伍数量(5) > 机房数量(2)")
    try:
        response = requests.post(endpoint, json=test_case_1, timeout=60)
        if response.status_code == 200:
            result = response.json()
            route_info = result.get('route_info', [])
            print(f"✓ 成功处理，生成{len(route_info)}条路径")
        else:
            print(f"✗ 请求失败: {response.text}")
    except Exception as e:
        print(f"✗ 测试失败: {str(e)}")
    
    # 测试用例2: 无效的队伍数量
    test_case_2 = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 0,  # 无效的队伍数量
        "data_centers": [
            {
                "name": "机房A",
                "level": 1,
                "coordinates": "116.407428,39.91923",
                "backup_time": 30,
                "load_kw": 500.0
            }
        ]
    }
    
    print("\n测试用例2: 无效的队伍数量(0)")
    try:
        response = requests.post(endpoint, json=test_case_2, timeout=30)
        if response.status_code == 400:
            print("✓ 正确拒绝了无效请求")
        else:
            print(f"✗ 未正确处理无效请求: {response.status_code}")
    except Exception as e:
        print(f"✗ 测试失败: {str(e)}")

def test_power_off_time_parameters():
    """测试停电时间参数功能"""
    print("\n" + "=" * 60)
    print("测试停电时间参数功能")
    print("=" * 60)
    
    base_url = "http://localhost:8000"
    endpoint = f"{base_url}/api/route/plan_multi"
    
    # 测试1: 不传停电时间参数（使用默认值）
    test_data_default = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 1,
        "data_centers": [
            {
                "name": "测试机房",
                "level": 1,
                "coordinates": "116.407428,39.91923",
                "backup_time": 30,
                "load_kw": 500.0
            }
        ]
    }
    
    print("测试1: 不传停电时间参数（使用默认值）")
    try:
        response = requests.post(endpoint, json=test_data_default, timeout=30)
        if response.status_code == 200:
            print("✓ 默认停电时间参数测试通过")
        else:
            print(f"✗ 默认停电时间参数测试失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 默认停电时间参数测试异常: {str(e)}")
    
    # 测试2: 传入自定义停电时间参数
    custom_start = datetime.now() + timedelta(hours=1)
    custom_end = datetime.now() + timedelta(hours=4)
    
    test_data_custom = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",
        "n": 1,
        "data_centers": [
            {
                "name": "测试机房",
                "level": 1,
                "coordinates": "116.407428,39.91923",
                "backup_time": 30,
                "load_kw": 500.0
            }
        ],
        "power_off_start": custom_start.isoformat(),
        "power_off_end": custom_end.isoformat()
    }
    
    print("测试2: 传入自定义停电时间参数")
    print(f"  停电开始时间: {custom_start.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  停电结束时间: {custom_end.strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        response = requests.post(endpoint, json=test_data_custom, timeout=30)
        if response.status_code == 200:
            print("✓ 自定义停电时间参数测试通过")
        else:
            print(f"✗ 自定义停电时间参数测试失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 自定义停电时间参数测试异常: {str(e)}")

def main():
    """主测试函数"""
    print("开始测试多队人马路径规划 API 端点...")
    
    # 基本功能测试
    success = test_api_endpoint()
    
    # 边界情况测试
    test_edge_cases()
    
    # 停电时间参数测试
    test_power_off_time_parameters()
    
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    if success:
        print("✓ 多队人马路径规划 API 端点测试通过")
        print("API 端点已成功实现并可以正常工作")
    else:
        print("✗ 测试失败，请检查API服务器状态和实现")
    
    print("\n注意事项:")
    print("1. 确保API服务器正在运行: python -m uvicorn api:app --reload")
    print("2. 确保高德API密钥有效且有足够的调用次数")
    print("3. 网络连接正常，可以访问高德地图API")

if __name__ == "__main__":
    main()