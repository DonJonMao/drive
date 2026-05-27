import folium
from folium.plugins import AntPath  # 用于添加动态路线效果
import sys
import json

# 从test.py获取路线数据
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
                    # folium格式为[纬度, 经度]
                    route_point = [float(lat), float(lng)]
                    route_points.append(route_point)
    
    return route_points

# 如果直接运行此脚本，使用示例路线
route_points = None
markers = []

if len(sys.argv) > 1 and sys.argv[1]:
    try:
        # 尝试解析传入的JSON数据
        data = json.loads(sys.argv[1])
        
        # 如果数据是新格式（包含route和markers）
        if isinstance(data, dict) and 'route' in data:
            api_result = data['route']
            route_points = get_route_points_from_api_result(api_result)
            
            # 获取标记点信息
            if 'markers' in data and isinstance(data['markers'], list):
                markers = data['markers']
        else:
            # 兼容旧格式（直接传递route数据）
            api_result = data
            route_points = get_route_points_from_api_result(api_result)
        
        if not route_points:
            raise ValueError("无法从API结果中提取路线点")
    except Exception as e:
        print(f"解析路线数据时出错: {e}")
        # 使用示例路线作为后备
        route_points = [
            [34.3416, 108.9398],  # 西安钟楼
            [34.3522, 108.9559],  # 大雁塔
            [34.3265, 108.9244],  # 小雁塔
            [34.3853, 108.9540],  # 西安北站
            [34.2653, 108.9547]   # 西安南站
        ]
        print("使用默认示例路线")
else:
    # 示例路线：西安市区的一些地点经纬度
    # 格式：[纬度, 经度]
    route_points = [
        [34.3416, 108.9398],  # 西安钟楼
        [34.3522, 108.9559],  # 大雁塔
        [34.3265, 108.9244],  # 小雁塔
        [34.3853, 108.9540],  # 西安北站
        [34.2653, 108.9547]   # 西安南站
    ]
    print("使用默认示例路线")

# 创建地图，以路线中点为中心
if route_points:
    mid_index = len(route_points) // 2
    m = folium.Map(
        location=route_points[mid_index],
        zoom_start=13,  # 稍微放大一点，以便更清晰地看到路线
        tiles='OpenStreetMap'  # 使用开源地图瓦片，精度较高
    )
else:
    print("错误：没有有效的路线点")
    sys.exit(1)

# 绘制路线（基础静态路线）
folium.PolyLine(
    locations=route_points,
    color='blue',          # 路线颜色
    weight=5,              # 路线粗细
    opacity=0.7,           # 透明度
    tooltip='路线轨迹'     # 鼠标悬停提示
).add_to(m)

# 可选：添加动态路线效果（类似蚂蚁线）
AntPath(
    locations=route_points,
    color='red',
    pulse_color='black',
    weight=3,
    opacity=0.6
).add_to(m)

# 添加起点和终点标记
if route_points:
    # 添加起点标记（带坐标）
    start_lat, start_lng = route_points[0]
    folium.Marker(
        location=route_points[0],
        popup=f'起点<br>坐标: [{start_lat:.4f}, {start_lng:.4f}]',
        icon=folium.Icon(color='green', icon='play', prefix='fa')
    ).add_to(m)
    
    # 添加终点标记（带坐标）
    end_lat, end_lng = route_points[-1]
    folium.Marker(
        location=route_points[-1],
        popup=f'终点<br>坐标: [{end_lat:.4f}, {end_lng:.4f}]',
        icon=folium.Icon(color='red', icon='stop', prefix='fa')
    ).add_to(m)

# 处理标记点
marker_count = 0
if markers:
    for marker in markers:
        name = marker.get('name', '未命名')
        coordinates = marker.get('coordinates')  # 从test.py传入的格式为[经度,纬度]
        is_power_off = marker.get('is_power_off', False)
        
        if coordinates:
            # 转换为folium需要的[纬度,经度]格式
            folium_coords = [coordinates[1], coordinates[0]]
            
            # 验证坐标有效性
            lat, lng = folium_coords
            if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                print(f"警告：标记点 {name} 坐标无效，跳过")
                continue
            
            icon_color = 'red' if is_power_off else 'purple'
            icon_name = 'bolt' if is_power_off else 'server'
            
            popup_content = f'<b>{name}</b> {"(停电风险)" if is_power_off else ""}<br>坐标: [纬度={lat:.6f}, 经度={lng:.6f}]'
            
            # 使用转换后的坐标添加标记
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
            
            marker_count += 1
        else:
            print(f"警告: 标记点 {name} 没有坐标信息，跳过")

if marker_count > 0:
    print(f"成功添加了 {marker_count} 个标记点到地图")

# 保存为HTML文件，并自动启动服务器和浏览器查看
import os
import webbrowser
import threading
import http.server
import socketserver
import time

# 获取当前脚本所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))
# 创建输出文件的绝对路径
output_file = os.path.join(current_dir, 'route_map.html')
output_filename = os.path.basename(output_file)

# 保存地图
m.save(output_file)
print(f"路线地图已生成：{output_file}")

# 定义服务器端口
PORT = 8002

# 启动HTTP服务器的函数
def start_server():
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("localhost", PORT), handler) as httpd:
        print(f"\n服务器已启动在 http://localhost:{PORT}/")
        httpd.serve_forever()

# 在新线程中启动服务器
server_thread = threading.Thread(target=start_server)
server_thread.daemon = True  # 设置为守护线程，这样当主程序退出时，服务器也会关闭
server_thread.start()

# 等待服务器启动
time.sleep(1)

# 在浏览器中打开地图
map_url = f"http://localhost:{PORT}/{output_filename}"
print(f"正在浏览器中打开地图：{map_url}")
webbrowser.open(map_url)

print("\n提示:")
print("1. 地图已在浏览器中自动打开")
print("2. 按Ctrl+C可以停止服务器")
print("3. 如果地图没有自动打开，请手动访问上面的URL")

# 保持程序运行，直到用户按Ctrl+C
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n服务器已停止")
