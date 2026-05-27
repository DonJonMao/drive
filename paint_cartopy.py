import sys
import json
import os
import numpy as np
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg as FigureCanvas
from matplotlib.patches import Circle, Rectangle
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
import matplotlib.patheffects as PathEffects
import webbrowser
import threading
import http.server
import socketserver
import time

# 从API结果中提取路线点
def get_route_points_from_api_result(api_result):
    if not api_result or 'route' not in api_result or 'paths' not in api_result['route'] or not api_result['route']['paths']:
        print("未找到有效的路线数据")
        return None
    
    # 获取第一条路径的所有步骤
    steps = api_result['route']['paths'][0]['steps']
    route_points = []
    
    # 解析每个步骤中的polyline（经纬度点串）
    for step in steps:
        if 'polyline' in step:
            # 格式为"经度,纬度;经度,纬度"
            points = step['polyline'].split(';')
            for point in points:
                if point:
                    lng, lat = point.split(',')
                    # 转换为[经度, 纬度]格式
                    route_point = [float(lng), float(lat)]
                    route_points.append(route_point)
    
    return route_points

# 主函数：绘制地图
def draw_cartopy_map(data_json):
    try:
        # 解析传入的JSON数据
        data = json.loads(data_json) if isinstance(data_json, str) else data_json
        
        # 如果数据是新格式（包含route和markers）
        if isinstance(data, dict) and 'route' in data:
            api_result = data['route']
            route_points = get_route_points_from_api_result(api_result)
            
            # 获取标记点信息
            markers = []
            if 'markers' in data and isinstance(data['markers'], list):
                markers = data['markers']
        else:
            # 兼容旧格式（直接传递route数据）
            api_result = data
            route_points = get_route_points_from_api_result(api_result)
            markers = []
        
        # 获取路径段信息
        segments = data.get('segments', [])
        
        if not route_points:
            raise ValueError("无法从API结果中提取路线点")
    except Exception as e:
        print(f"解析路线数据时出错: {e}")
        # 使用示例路线作为后备
        route_points = [
            [108.9398, 34.3416],  # 西安钟楼
            [108.9559, 34.3522],  # 大雁塔
            [108.9244, 34.3265],  # 小雁塔
            [108.9540, 34.3853],  # 西安北站
            [108.9547, 34.2653]   # 西安南站
        ]
        markers = []
        segments = []
        print("使用默认示例路线")
    
    # 创建地图
    fig = plt.figure(figsize=(12, 10))
    ax = plt.axes(projection=ccrs.PlateCarree())
    
    # 添加地图特征
    ax.add_feature(cfeature.LAND)
    ax.add_feature(cfeature.OCEAN)
    ax.add_feature(cfeature.COASTLINE)
    ax.add_feature(cfeature.BORDERS, linestyle=':')
    ax.add_feature(cfeature.LAKES, alpha=0.5)
    ax.add_feature(cfeature.RIVERS)
    
    # 提取所有坐标点，用于确定地图范围
    all_points = route_points.copy()
    for marker in markers:
        if 'coordinates' in marker:
            all_points.append([marker['coordinates'][0], marker['coordinates'][1]])
    
    # 计算地图范围，并添加一些边距
    if all_points:
        lngs = [p[0] for p in all_points]
        lats = [p[1] for p in all_points]
        min_lng, max_lng = min(lngs), max(lngs)
        min_lat, max_lat = min(lats), max(lats)
        
        # 添加边距
        padding = 0.05  # 约5%的边距
        lng_range = max_lng - min_lng
        lat_range = max_lat - min_lat
        min_lng -= lng_range * padding
        max_lng += lng_range * padding
        min_lat -= lat_range * padding
        max_lat += lat_range * padding
        
        # 设置地图范围
        ax.set_extent([min_lng, max_lng, min_lat, max_lat], crs=ccrs.PlateCarree())
    
    # 添加网格线
    gl = ax.gridlines(draw_labels=True, linewidth=0.5, color='gray', alpha=0.5, linestyle='--')
    gl.top_labels = False
    gl.right_labels = False
    
    # 绘制路线
    if route_points:
        route_lngs = [p[0] for p in route_points]
        route_lats = [p[1] for p in route_points]
        ax.plot(route_lngs, route_lats, 'b-', linewidth=2, transform=ccrs.PlateCarree(), label='路线')
        
        # 添加起点标记
        ax.plot(route_lngs[0], route_lats[0], 'go', markersize=10, transform=ccrs.PlateCarree())
        ax.text(route_lngs[0], route_lats[0], '起点', fontsize=12, transform=ccrs.PlateCarree(),
                ha='right', va='bottom', color='green', weight='bold',
                path_effects=[PathEffects.withStroke(linewidth=3, foreground='white')])
    
    # 添加标记点
    for marker in markers:
        name = marker.get('name', '未命名')
        coordinates = marker.get('coordinates')  # 格式为[经度,纬度]
        is_power_off = marker.get('is_power_off', False)
        backup_time = marker.get('backup_time', 0)
        load_kw = marker.get('load_kw', 0)
        level = marker.get('level', 0)
        waypoint_type = marker.get('waypoint_type', '')
        
        if coordinates:
            lng, lat = coordinates[0], coordinates[1]
            
            # 根据机房状态和类型设置标记颜色和样式
            if waypoint_type == '终点':
                marker_color = 'red'
                marker_style = 'x'
                marker_size = 12
            elif '途径点' in waypoint_type if waypoint_type else False:
                marker_color = 'blue'
                marker_style = 's'
                marker_size = 8
            else:
                marker_color = 'purple'
                marker_style = 'o'
                marker_size = 10
            
            if is_power_off:
                marker_color = 'red'
                marker_style = '*'
                marker_size = 12
            
            # 添加标记点
            ax.plot(lng, lat, marker=marker_style, color=marker_color, markersize=marker_size,
                    transform=ccrs.PlateCarree())
            
            # 添加标记点名称
            ax.text(lng, lat, name, fontsize=10, transform=ccrs.PlateCarree(),
                    ha='center', va='bottom', color=marker_color, weight='bold',
                    path_effects=[PathEffects.withStroke(linewidth=3, foreground='white')])
            
            # 添加机房信息文本
            info_text = f"等级: {level}\n备电: {backup_time}分钟\n负载: {load_kw}kW"
            if 'arrival_time' in marker and marker['arrival_time']:
                info_text += f"\n到达: {marker['arrival_time']}"
            
            ax.text(lng, lat-0.01, info_text, fontsize=8, transform=ccrs.PlateCarree(),
                    ha='center', va='top', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=marker_color, alpha=0.7))
    
    # 添加路径段信息
    if segments and route_points:
        for i, segment in enumerate(segments):
            from_name = segment.get('from', f'位置{i}')
            to_name = segment.get('to', f'位置{i+1}')
            distance = segment.get('distance', 0)
            duration = segment.get('duration', 0)
            
            # 计算路径段中点位置
            if i < len(segments):
                # 使用路径段的中点坐标（如果有）
                if 'mid_point' in segment and segment['mid_point']:
                    mid_lng, mid_lat = segment['mid_point'][0], segment['mid_point'][1]
                else:
                    # 简单计算路径中点
                    segment_start = i * (len(route_points) // len(segments))
                    segment_end = (i + 1) * (len(route_points) // len(segments))
                    if segment_end >= len(route_points):
                        segment_end = len(route_points) - 1
                    mid_index = (segment_start + segment_end) // 2
                    mid_lng, mid_lat = route_points[mid_index][0], route_points[mid_index][1]
                
                # 格式化用时
                hours, remainder = divmod(duration, 3600)
                minutes, seconds = divmod(remainder, 60)
                duration_str = ""
                if hours > 0:
                    duration_str += f"{int(hours)}小时"
                if minutes > 0 or (hours > 0 and seconds > 0):
                    duration_str += f"{int(minutes)}分"
                if seconds > 0 or (duration_str == ""):
                    duration_str += f"{int(seconds)}秒"
                
                # 添加路径段信息文本
                segment_text = f"{from_name} → {to_name}\n距离: {distance/1000:.1f}公里\n用时: {duration_str}"
                ax.text(mid_lng, mid_lat, segment_text, fontsize=8, transform=ccrs.PlateCarree(),
                        ha='center', va='center', bbox=dict(boxstyle="round,pad=0.3", fc="lightyellow", ec="blue", alpha=0.7))
    
    # 添加标题和图例
    plt.title('路线地图 (Cartopy版本)', fontsize=16)
    plt.legend(loc='lower left')
    
    # 保存为HTML文件
    current_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(current_dir, 'cartopy_map.html')
    
    # 将matplotlib图形转换为HTML
    html_content = f'''
    <!DOCTYPE html>
    <html>
    <head>
        <title>路线地图 (Cartopy版本)</title>
        <style>
            body {{ margin: 0; padding: 20px; font-family: Arial, sans-serif; }}
            .map-container {{ text-align: center; }}
            h1 {{ color: #333; }}
            .info {{ margin: 20px 0; padding: 10px; background-color: #f8f9fa; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <div class="map-container">
            <h1>路线地图 (Cartopy版本)</h1>
            <div class="info">
                <p>此地图使用Cartopy库生成，显示了路线和机房位置。</p>
            </div>
            <img src="cartopy_map.png" alt="路线地图" style="max-width:100%; border:1px solid #ddd; border-radius:5px;">
        </div>
    </body>
    </html>
    '''
    
    # 保存图像和HTML
    plt.savefig(os.path.join(current_dir, 'cartopy_map.png'), dpi=150, bbox_inches='tight')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"Cartopy地图已生成：{output_file}")
    
    # 定义服务器端口
    PORT = 8003
    
    # 启动HTTP服务器的函数
    def start_server():
        handler = http.server.SimpleHTTPRequestHandler
        with socketserver.TCPServer(("localhost", PORT), handler) as httpd:
            print(f"\n服务器已启动在 http://localhost:{PORT}/")
            httpd.serve_forever()
    
    # 在新线程中启动服务器
    server_thread = threading.Thread(target=start_server)
    server_thread.daemon = True
    server_thread.start()
    
    # 等待服务器启动
    time.sleep(1)
    
    # 在浏览器中打开地图
    map_url = f"http://localhost:{PORT}/cartopy_map.html"
    print(f"正在浏览器中打开地图：{map_url}")
    webbrowser.open(map_url)
    
    print("\n提示:")
    print("1. 地图已在浏览器中自动打开")
    print("2. 按Ctrl+C可以停止服务器")
    
    # 保持程序运行，直到用户按Ctrl+C
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n服务器已停止")

# 如果直接运行此脚本
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1]:
        draw_cartopy_map(sys.argv[1])
    else:
        print("请提供路线数据JSON作为参数")
        sys.exit(1)