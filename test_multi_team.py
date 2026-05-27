#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多队人马路径规划功能测试脚本
使用假数据测试 run_main_multi_team 函数
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from test import DataCenter, run_main_multi_team
import json

def create_test_data():
    """
    创建测试用的假数据
    """
    # 高德API密钥
    API_KEY = "6d51661840f3b22fd2f2504014d4aee5"
    
    # 起点坐标（北京市中心）
    origin = "116.397428,39.90923"
    
    # 创建测试机房数据
    data_centers = [
        DataCenter(
            name="核心机房A",
            coordinates="116.407428,39.91923",  # 距离起点约1km
            level=1,
            backup_time=30,
            load_kw=500
        ),
        DataCenter(
            name="重要机房B", 
            coordinates="116.387428,39.89923",  # 距离起点约2km
            level=2,
            backup_time=60,
            load_kw=300
        ),
        DataCenter(
            name="核心机房C",
            coordinates="116.417428,39.92923",  # 距离起点约2.5km
            level=1,
            backup_time=45,
            load_kw=600
        ),
        DataCenter(
            name="普通机房D",
            coordinates="116.377428,39.88923",  # 距离起点约3km
            level=3,
            backup_time=90,
            load_kw=200
        ),
        DataCenter(
            name="重要机房E",
            coordinates="116.427428,39.93923",  # 距离起点约3.5km
            level=2,
            backup_time=50,
            load_kw=400
        ),
        DataCenter(
            name="普通机房F",
            coordinates="116.367428,39.87923",  # 距离起点约4km
            level=3,
            backup_time=120,
            load_kw=150
        )
    ]
    
    # 创建测试油机数据
    oil_generators = [
        {
            "generator_name": "大功率油机1",
            "generator_power": 800000,  # 800kW (以瓦为单位)
            "generator_id": "GEN001"
        },
        {
            "generator_name": "中功率油机2", 
            "generator_power": 500000,  # 500kW
            "generator_id": "GEN002"
        },
        {
            "generator_name": "中功率油机3",
            "generator_power": 400000,  # 400kW
            "generator_id": "GEN003"
        },
        {
            "generator_name": "小功率油机4",
            "generator_power": 200000,  # 200kW
            "generator_id": "GEN004"
        }
    ]
    
    return API_KEY, origin, data_centers, oil_generators

def test_single_team():
    """
    测试单队情况 (n=1)
    """
    print("=" * 60)
    print("测试1: 单队人马路径规划 (n=1)")
    print("=" * 60)
    
    API_KEY, origin, data_centers, oil_generators = create_test_data()
    
    try:
        llm_output, html_content, datacenter_info, route_info_list = run_main_multi_team(
            API_KEY=API_KEY,
            origin=origin,
            data_centers=data_centers,
            oil_generators=oil_generators,
            n=1
        )
        
        print("\n✓ 单队测试完成")
        print(f"  - 路径数量: {len(route_info_list)}")
        print(f"  - 机房信息数量: {len(datacenter_info)}")
        
        # 验证输出结构
        assert len(route_info_list) == 1, f"期望1条路径，实际{len(route_info_list)}条"
        assert len(datacenter_info) == len(data_centers), f"期望{len(data_centers)}个机房信息，实际{len(datacenter_info)}个"
        
        # 打印路径信息
        route_info = route_info_list[0]
        print(f"  - 总距离: {route_info['total_distance']/1000:.2f}km")
        print(f"  - 总时间: {route_info['total_duration']/60:.1f}分钟")
        print(f"  - 途经点数量: {len(route_info['waypoints'])}")
        print(f"  - 原始距离: {route_info['total_distance']:.1f}米, 原始时间: {route_info['total_duration']:.1f}秒")
        
        # 打印机房分配情况
        print("\n机房访问顺序:")
        for name, info in datacenter_info.items():
            print(f"  {info['order']}. {name} (等级{info['level']}, 队伍{info['team_id']})")
        
        return True
        
    except Exception as e:
        print(f"✗ 单队测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_multi_team():
    """
    测试多队情况 (n=2)
    """
    print("\n" + "=" * 60)
    print("测试2: 双队人马路径规划 (n=2)")
    print("=" * 60)
    
    API_KEY, origin, data_centers, oil_generators = create_test_data()
    
    try:
        llm_output, html_content, datacenter_info, route_info_list = run_main_multi_team(
            API_KEY=API_KEY,
            origin=origin,
            data_centers=data_centers,
            oil_generators=oil_generators,
            n=2
        )
        
        print("\n✓ 双队测试完成")
        print(f"  - 路径数量: {len(route_info_list)}")
        print(f"  - 机房信息数量: {len(datacenter_info)}")
        
        # 验证输出结构
        assert len(route_info_list) == 2, f"期望2条路径，实际{len(route_info_list)}条"
        assert len(datacenter_info) == len(data_centers), f"期望{len(data_centers)}个机房信息，实际{len(datacenter_info)}个"
        
        # 验证所有机房都被分配
        assigned_rooms = set()
        for name, info in datacenter_info.items():
            assigned_rooms.add(name)
        expected_rooms = set(dc.name for dc in data_centers)
        assert assigned_rooms == expected_rooms, "不是所有机房都被分配"
        
        # 打印每个队伍的路径信息
        for i, route_info in enumerate(route_info_list):
            print(f"\n队伍{i+1}路径信息:")
            print(f"  - 总距离: {route_info['total_distance']/1000:.2f}km")
            print(f"  - 总时间: {route_info['total_duration']/60:.1f}分钟")
            print(f"  - 途经点数量: {len(route_info['waypoints'])}")
            print(f"  - 原始距离: {route_info['total_distance']:.1f}米, 原始时间: {route_info['total_duration']:.1f}秒")
        
        # 打印机房分配情况
        print("\n机房分配情况:")
        team1_rooms = []
        team2_rooms = []
        for name, info in datacenter_info.items():
            if info['team_id'] == 1:
                team1_rooms.append((info['order'], name, info['level']))
            else:
                team2_rooms.append((info['order'], name, info['level']))
        
        team1_rooms.sort()
        team2_rooms.sort()
        
        print("队伍1:")
        for order, name, level in team1_rooms:
            print(f"  {order}. {name} (等级{level})")
        
        print("队伍2:")
        for order, name, level in team2_rooms:
            print(f"  {order}. {name} (等级{level})")
        
        # 验证高级别机房优先原则
        for team_rooms in [team1_rooms, team2_rooms]:
            if len(team_rooms) > 1:
                for i in range(len(team_rooms) - 1):
                    current_level = team_rooms[i][2]
                    next_level = team_rooms[i + 1][2]
                    assert current_level <= next_level, f"级别优先原则被违反: {current_level} -> {next_level}"
        
        return True
        
    except Exception as e:
        print(f"✗ 双队测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_edge_cases():
    """
    测试边界情况
    """
    print("\n" + "=" * 60)
    print("测试3: 边界情况测试")
    print("=" * 60)
    
    API_KEY, origin, data_centers, oil_generators = create_test_data()
    
    # 测试队伍数量大于机房数量的情况
    print("\n测试3.1: 队伍数量 > 机房数量 (n=8, 机房6个)")
    try:
        llm_output, html_content, datacenter_info, route_info_list = run_main_multi_team(
            API_KEY=API_KEY,
            origin=origin,
            data_centers=data_centers,
            oil_generators=oil_generators,
            n=8
        )
        
        print(f"✓ 边界测试完成")
        print(f"  - 路径数量: {len(route_info_list)}")
        print(f"  - 机房信息数量: {len(datacenter_info)}")
        
        # 验证输出结构
        assert len(route_info_list) == 8, f"期望8条路径，实际{len(route_info_list)}条"
        
        # 统计非空路径
        non_empty_routes = sum(1 for route in route_info_list if route['total_distance'] > 0)
        print(f"  - 非空路径数量: {non_empty_routes}")
        assert non_empty_routes <= len(data_centers), "非空路径数量不应超过机房数量"
        
        # 显示每个队伍的距离和时间
        for i, route in enumerate(route_info_list):
            if route['total_distance'] > 0:
                print(f"  - 队伍{i+1}: 距离 {route['total_distance']:.1f}米, 时间 {route['total_duration']:.1f}秒")
        
        return True
        
    except Exception as e:
        print(f"✗ 边界测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def save_test_results(datacenter_info, route_info_list, filename):
    """
    保存测试结果到JSON文件
    """
    try:
        # 转换datetime对象为字符串
        def convert_datetime(obj):
            if hasattr(obj, 'strftime'):
                return obj.strftime('%Y-%m-%d %H:%M:%S')
            return obj
        
        result = {
            "datacenter_info": datacenter_info,
            "route_info_list": route_info_list
        }
        
        # 递归转换datetime对象
        def process_dict(d):
            if isinstance(d, dict):
                return {k: process_dict(v) for k, v in d.items()}
            elif isinstance(d, list):
                return [process_dict(item) for item in d]
            else:
                return convert_datetime(d)
        
        result = process_dict(result)
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"✓ 测试结果已保存到: {filename}")
        
    except Exception as e:
        print(f"✗ 保存测试结果失败: {e}")

def main():
    """
    主测试函数
    """
    print("开始多队人马路径规划功能测试")
    print("使用真实高德API密钥进行距离和时间计算")
    
    success_count = 0
    total_tests = 3
    
    # 测试1: 单队
    if test_single_team():
        success_count += 1
    
    # 测试2: 双队
    if test_multi_team():
        success_count += 1
    
    # 测试3: 边界情况
    if test_edge_cases():
        success_count += 1
    
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    print(f"总测试数: {total_tests}")
    print(f"成功测试数: {success_count}")
    print(f"失败测试数: {total_tests - success_count}")
    
    if success_count == total_tests:
        print("✓ 所有测试通过！多队人马路径规划功能正常工作")
        return True
    else:
        print("✗ 部分测试失败，请检查实现")
        return False

if __name__ == "__main__":
    main()