#!/usr/bin/env python3
"""
停电时间参数功能测试脚本
"""

import requests
import json
from datetime import datetime, timedelta

def test_power_off_time_simple():
    """简化的停电时间参数测试"""
    
    base_url = "http://localhost:8000"
    endpoint = f"{base_url}/api/route/plan_multi"
    
    # 简化的测试数据，只有一个机房，一个队伍
    test_data = {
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
    
    print("=" * 60)
    print("停电时间参数功能测试")
    print("=" * 60)
    
    # 测试1: 不传停电时间参数（使用默认值）
    print("\n测试1: 不传停电时间参数（使用默认值）")
    try:
        response = requests.post(endpoint, json=test_data, timeout=60)
        if response.status_code == 200:
            result = response.json()
            print("✓ 默认停电时间参数测试通过")
            print(f"  响应状态: {result.get('success')}")
            print(f"  消息: {result.get('message')}")
        else:
            print(f"✗ 默认停电时间参数测试失败: {response.status_code}")
            print(f"  错误信息: {response.text}")
    except Exception as e:
        print(f"✗ 默认停电时间参数测试异常: {str(e)}")
    
    # 测试2: 传入自定义停电时间参数
    custom_start = datetime.now() + timedelta(hours=1)
    custom_end = datetime.now() + timedelta(hours=4)
    
    test_data_custom = test_data.copy()
    test_data_custom.update({
        "power_off_start": custom_start.isoformat(),
        "power_off_end": custom_end.isoformat()
    })
    
    print("\n测试2: 传入自定义停电时间参数")
    print(f"  停电开始时间: {custom_start.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  停电结束时间: {custom_end.strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        response = requests.post(endpoint, json=test_data_custom, timeout=60)
        if response.status_code == 200:
            result = response.json()
            print("✓ 自定义停电时间参数测试通过")
            print(f"  响应状态: {result.get('success')}")
            print(f"  消息: {result.get('message')}")
        else:
            print(f"✗ 自定义停电时间参数测试失败: {response.status_code}")
            print(f"  错误信息: {response.text}")
    except Exception as e:
        print(f"✗ 自定义停电时间参数测试异常: {str(e)}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)

if __name__ == "__main__":
    test_power_off_time_simple()