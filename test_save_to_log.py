#!/usr/bin/env python3
"""
测试 POST /api/route/plan_multi 接口并将返回结果保存到log文件
"""

import requests
import json
from datetime import datetime, timedelta
import os

def test_and_save_to_log():
    """测试接口并保存返回结果到log文件"""
    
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
    
    # 生成带时间戳的log文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"api_response_{timestamp}.log"
    
    print(f"🚀 开始测试接口: {url}")
    print(f"📝 结果将保存到: {log_file}")
    
    try:
        # 发送请求
        print("📤 发送请求中...")
        response = requests.post(url, json=test_data, timeout=120)
        
        # 准备log内容
        log_content = []
        log_content.append("=" * 100)
        log_content.append(f"API 测试结果 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        log_content.append("=" * 100)
        log_content.append("")
        
        # 请求信息
        log_content.append("📤 请求信息:")
        log_content.append(f"URL: {url}")
        log_content.append(f"方法: POST")
        log_content.append(f"请求时间: {datetime.now().isoformat()}")
        log_content.append("")
        
        # 请求数据
        log_content.append("📋 请求数据:")
        log_content.append(json.dumps(test_data, indent=2, ensure_ascii=False))
        log_content.append("")
        
        # 响应信息
        log_content.append("📊 响应信息:")
        log_content.append(f"状态码: {response.status_code}")
        log_content.append(f"响应头: {dict(response.headers)}")
        log_content.append("")
        
        if response.status_code == 200:
            result = response.json()
            
            log_content.append("✅ 请求成功!")
            log_content.append("")
            
            # 响应数据结构分析
            log_content.append("📋 响应数据结构分析:")
            log_content.append("-" * 60)
            
            for key, value in result.items():
                log_content.append(f"🔹 {key}:")
                log_content.append(f"   类型: {type(value).__name__}")
                
                if isinstance(value, str):
                    log_content.append(f"   长度: {len(value)}")
                    if len(value) < 200:
                        log_content.append(f"   内容: {value}")
                    else:
                        log_content.append(f"   内容预览: {value[:200]}...")
                elif isinstance(value, dict):
                    log_content.append(f"   键数量: {len(value)}")
                    log_content.append(f"   键列表: {list(value.keys())}")
                elif isinstance(value, list):
                    log_content.append(f"   长度: {len(value)}")
                    if value:
                        log_content.append(f"   第一个元素类型: {type(value[0]).__name__}")
                else:
                    log_content.append(f"   值: {value}")
                log_content.append("")
            
            # 完整响应数据
            log_content.append("📄 完整响应数据:")
            log_content.append("=" * 60)
            log_content.append(json.dumps(result, indent=2, ensure_ascii=False))
            
            print("✅ 请求成功!")
            
        else:
            log_content.append("❌ 请求失败!")
            log_content.append(f"错误信息: {response.text}")
            print("❌ 请求失败!")
            
        # 写入log文件
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(log_content))
        
        print(f"📝 结果已保存到: {os.path.abspath(log_file)}")
        print(f"📊 状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"📋 返回数据包含:")
            print(f"   - success: {result.get('success')}")
            print(f"   - message: {result.get('message')}")
            print(f"   - context_input 长度: {len(result.get('context_input', ''))}")
            print(f"   - html_output 长度: {len(result.get('html_output', ''))}")
            print(f"   - datacenter_info 机房数量: {len(result.get('datacenter_info', {}))}")
            print(f"   - route_info 路径数量: {len(result.get('route_info', []))}")
        
    except requests.exceptions.Timeout:
        error_msg = "⏰ 请求超时! 接口可能需要较长时间处理"
        print(error_msg)
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(f"错误: {error_msg}\n时间: {datetime.now().isoformat()}")
    except requests.exceptions.ConnectionError:
        error_msg = "🔌 连接错误! 请确保API服务器正在运行"
        print(error_msg)
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(f"错误: {error_msg}\n时间: {datetime.now().isoformat()}")
    except Exception as e:
        error_msg = f"💥 发生异常: {str(e)}"
        print(error_msg)
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(f"错误: {error_msg}\n时间: {datetime.now().isoformat()}")

if __name__ == "__main__":
    test_and_save_to_log()