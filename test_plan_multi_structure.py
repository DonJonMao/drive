#!/usr/bin/env python3
"""
测试 POST /api/route/plan_multi 接口并展示返回结构
"""

import requests
import json
from datetime import datetime, timedelta

def test_plan_multi_api():
    """测试多队人马路径规划接口并展示完整返回结构"""
    
    # API 端点
    url = "http://localhost:8001/api/route/plan_multi"
    
    # 测试数据
    test_data = {
        "api_key": "6d51661840f3b22fd2f2504014d4aee5",
        "origin": "116.397428,39.90923",  # 北京天安门附近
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
                "generator_name": "大功率油机1",
                "generator_power": 800000,  # 800kW，单位为瓦特
                "district": "朝阳区",
                "city": "北京"
            },
            {
                "generator_name": "中功率油机2", 
                "generator_power": 500000,  # 500kW
                "district": "海淀区",
                "city": "北京"
            }
        ],
        # 自定义停电时间
        "power_off_start": (datetime.now() + timedelta(minutes=45)).isoformat(),
        "power_off_end": (datetime.now() + timedelta(hours=3)).isoformat()
    }
    
    print("=" * 80)
    print("测试 POST /api/route/plan_multi 接口")
    print("=" * 80)
    
    print("\n📤 请求数据:")
    print(json.dumps(test_data, indent=2, ensure_ascii=False))
    
    print(f"\n🚀 发送请求到: {url}")
    
    try:
        # 发送请求
        response = requests.post(url, json=test_data, timeout=120)
        
        print(f"\n📊 响应状态码: {response.status_code}")
        print(f"📊 响应头: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            
            print("\n✅ 请求成功!")
            print("\n📋 返回数据结构分析:")
            print("=" * 60)
            
            # 分析返回结构
            print(f"🔹 success: {result.get('success')} (类型: {type(result.get('success'))})")
            print(f"🔹 message: {result.get('message')} (类型: {type(result.get('message'))})")
            
            # context_input 分析
            context_input = result.get('context_input')
            if context_input:
                print(f"🔹 context_input: (类型: {type(context_input)}, 长度: {len(context_input)})")
                print(f"   前100字符: {context_input[:100]}...")
            else:
                print(f"🔹 context_input: {context_input}")
            
            # html_output 分析
            html_output = result.get('html_output')
            if html_output:
                print(f"🔹 html_output: (类型: {type(html_output)}, 长度: {len(html_output)})")
                print(f"   前100字符: {html_output[:100]}...")
            else:
                print(f"🔹 html_output: {html_output}")
            
            # datacenter_info 分析
            datacenter_info = result.get('datacenter_info')
            if datacenter_info:
                print(f"🔹 datacenter_info: (类型: {type(datacenter_info)})")
                print(f"   包含机房数量: {len(datacenter_info)}")
                print(f"   机房列表: {list(datacenter_info.keys())}")
                
                # 展示第一个机房的详细结构
                if datacenter_info:
                    first_room = list(datacenter_info.keys())[0]
                    first_room_data = datacenter_info[first_room]
                    print(f"   第一个机房 '{first_room}' 的数据结构:")
                    for key, value in first_room_data.items():
                        print(f"     - {key}: {value} (类型: {type(value)})")
            else:
                print(f"🔹 datacenter_info: {datacenter_info}")
            
            # route_info 分析
            route_info = result.get('route_info')
            if route_info:
                print(f"🔹 route_info: (类型: {type(route_info)})")
                print(f"   路径数量: {len(route_info)}")
                
                # 展示每条路径的结构
                for i, route in enumerate(route_info):
                    print(f"   路径 {i+1} 的数据结构:")
                    for key, value in route.items():
                        if isinstance(value, list):
                            print(f"     - {key}: (列表, 长度: {len(value)})")
                            if value and isinstance(value[0], dict):
                                print(f"       列表元素结构: {list(value[0].keys())}")
                        else:
                            print(f"     - {key}: {value} (类型: {type(value)})")
            else:
                print(f"🔹 route_info: {route_info}")
            
            print("\n📄 完整返回数据:")
            print("=" * 60)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
        else:
            print(f"\n❌ 请求失败!")
            print(f"错误信息: {response.text}")
            
    except requests.exceptions.Timeout:
        print("\n⏰ 请求超时! 接口可能需要较长时间处理")
    except requests.exceptions.ConnectionError:
        print("\n🔌 连接错误! 请确保API服务器正在运行")
    except Exception as e:
        print(f"\n💥 发生异常: {str(e)}")

if __name__ == "__main__":
    test_plan_multi_api()