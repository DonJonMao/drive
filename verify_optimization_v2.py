
import sys
import os
from datetime import datetime, timedelta
from unittest.mock import MagicMock

# 添加项目路径到 sys.path
sys.path.append('/mnt/nvme/projects/drive')

import test
from test import DataCenter, single_team_path_optimization_v2

# Mock get_driving_route to avoid API calls
def mock_get_driving_route(origin, dest, api_key):
    # 简单的坐标解析 "lon,lat"
    try:
        lon1, lat1 = map(float, origin.split(','))
        lon2, lat2 = map(float, dest.split(','))
        
        # 简化计算：1度 ≈ 100km
        dist_km = ((lon1 - lon2)**2 + (lat1 - lat2)**2)**0.5 * 100
        dist_m = dist_km * 1000
        
        # 假设速度 60km/h = 1km/min
        duration_sec = dist_km * 60 * 60
        
        return {
            'route': {
                'paths': [{
                    'distance': str(dist_m),
                    'duration': str(duration_sec)
                }]
            }
        }
    except:
        return None

# 替换原始函数
test.get_driving_route = mock_get_driving_route

def run_verification_v2():
    print("开始验证 V2 路径优化算法 (最紧急插入 + 2-Opt)...")
    
    # 场景设定：
    # 起点: (0, 0)
    # 机房A (Level 1, 远): (0, 1) -> 距离约100km (需要约100分钟到达)
    # 机房B (Level 2, 近): (0, 0.1) -> 距离约10km (需要约10分钟到达)
    # 机房C (Level 2, 中): (0, 0.5) -> 距离约50km (需要约50分钟到达)
    
    origin = "0.0,0.0"
    
    # 情况1：时间充裕 -> 应该按距离最近走 (B -> C -> A)
    print("\n--- 情况1：时间充裕 (所有机房备电3小时) ---")
    dc_a = DataCenter("A(远)", 1, "0.0,1.0", 180, 100)
    dc_b = DataCenter("B(近)", 2, "0.0,0.1", 180, 100)
    dc_c = DataCenter("C(中)", 2, "0.0,0.5", 180, 100)
    
    assigned_rooms = [dc_a, dc_b, dc_c] # 初始乱序
    power_off_start = datetime.now()
    
    optimized = single_team_path_optimization_v2(assigned_rooms, origin, "fake_key", power_off_start)
    
    names = [dc.name for dc in optimized]
    print(f"路径结果: {' -> '.join(names)}")
    if names[0] == "B(近)":
        print("✅ 验证成功：优先选择了最近的 B")
    else:
        print(f"❌ 验证失败：期望先去 B，实际先去了 {names[0]}")

    # 情况2：远端紧急 -> 应该先去远端救火 (A -> B -> C 或 A -> C -> B)
    print("\n--- 情况2：远端紧急 (A备电仅110分钟，刚刚够到) ---")
    # A去要100分钟，操作10分钟，刚好卡死
    dc_a = DataCenter("A(远,急)", 1, "0.0,1.0", 115, 100) 
    dc_b = DataCenter("B(近)", 2, "0.0,0.1", 180, 100)
    
    assigned_rooms = [dc_b, dc_a] # 初始把近的放前面
    
    optimized = single_team_path_optimization_v2(assigned_rooms, origin, "fake_key", power_off_start)
    
    names = [dc.name for dc in optimized]
    print(f"路径结果: {' -> '.join(names)}")
    if names[0] == "A(远,急)":
        print("✅ 验证成功：识别到 A 紧急，优先救火")
    else:
        print(f"❌ 验证失败：期望先去 A，实际先去了 {names[0]}")

if __name__ == "__main__":
    run_verification_v2()
