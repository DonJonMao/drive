from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import requests
import json
import datetime
import itertools
import time
import folium
from folium.plugins import AntPath
from typing import List, Dict, Tuple, Any

# --- FastAPI App Initialization ---
app = FastAPI()

# --- CORS Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 暂时允许所有来源以进行调试
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Core Logic from test.py and paint.py ---

# 限流控制
_last_request_time = 0
_request_interval = 1 / 3  # 每秒最多3个请求

class DataCenter:
    def __init__(self, name: str, level: int, coordinates: str, backup_time: int, load_kw: float):
        self.name = name
        self.level = level
        self.coordinates = coordinates
        self.backup_time = backup_time
        self.load_kw = load_kw
        self.arrival_time = None
        self.is_power_off = False

    def __str__(self):
        return f"{self.name}(等级{self.level}, 备电{self.backup_time}分钟, 负载{self.load_kw}kW)"

def get_driving_route(origin, destination, api_key, waypoints=None, strategy=0):
    global _last_request_time
    current_time = time.time()
    time_since_last_request = current_time - _last_request_time
    if time_since_last_request < _request_interval:
        time.sleep(_request_interval - time_since_last_request)
    _last_request_time = time.time()

    url = "https://restapi.amap.com/v3/direction/driving"
    params = {
        "origin": origin,
        "destination": destination,
        "key": api_key,
        "extensions": "all",
        "strategy": strategy
    }
    if waypoints:
        params["waypoints"] = ";".join(waypoints) if isinstance(waypoints, list) else waypoints
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        if data["status"] == "1":
            return data
        return None
    except requests.exceptions.RequestException as e:
        print(f"网络请求错误: {str(e)}")
        return None

def run_main(API_KEY, origin, data_centers_data):
    data_centers = [DataCenter(**dc) for dc in data_centers_data]
    llm_output = "分析结果：\n"
    for dc in data_centers:
        llm_output += f"- {dc}\n"

    # 简化逻辑：直接使用第一个数据中心作为目的地来绘制地图
    if data_centers:
        destination = data_centers[0].coordinates
        driving_result = get_driving_route(origin, destination, API_KEY)
        
        if driving_result:
            map_html = draw_map_from_api_result(driving_result, data_centers)
            llm_output += "\n成功生成路线图。"
            return llm_output, map_html

    return llm_output, "<p>无法生成地图。</p>"

def draw_map_from_api_result(api_result, data_centers):
    steps = api_result['route']['paths'][0]['steps']
    route_points = []
    for step in steps:
        if 'polyline' in step:
            points = step['polyline'].split(';')
            for point in points:
                if point:
                    lng, lat = map(float, point.split(','))
                    route_points.append([lat, lng])

    if not route_points:
        return "<p>无法从API结果中提取路线点</p>"

    m = folium.Map(location=route_points[len(route_points) // 2], zoom_start=12)

    folium.PolyLine(locations=route_points, color='blue', weight=5).add_to(m)
    AntPath(locations=route_points, color='red').add_to(m)

    # Add markers for data centers
    for dc in data_centers:
        lat, lng = map(float, dc.coordinates.split(','))
        folium.Marker(
            location=[lat, lng],
            popup=f'<b>{dc.name}</b><br>等级: {dc.level}<br>负载: {dc.load_kw}kW',
            icon=folium.Icon(color='purple', icon='server', prefix='fa')
        ).add_to(m)

    return m._repr_html_()


# --- API Endpoint ---
@app.get("/api/analyze")
async def analyze_route():
    # 在实际应用中，这些参数应该来自请求体
    API_KEY = "6d51661840f3b22fd2f2504014d4aee5"
    origin = "108.103967,34.245818"
    data_centers_data = [
        {"name": "机房A", "level": 1, "coordinates": "108.113967,34.245818", "backup_time": 60, "load_kw": 85.0},
        {"name": "机房B", "level": 2, "coordinates": "108.097724,34.215308", "backup_time": 30, "load_kw": 120.0},
        {"name": "机房C", "level": 3, "coordinates": "108.097724,34.285308", "backup_time": 15, "load_kw": 45.0},
        {"name": "机房D", "level": 2, "coordinates": "108.123967,34.255818", "backup_time": 45, "load_kw": 95.0},
        {"name": "机房E", "level": 1, "coordinates": "108.083967,34.235818", "backup_time": 90, "load_kw": 160.0}
    ]

    # 为了演示，我将简化`run_main`的逻辑，直接调用并返回结果
    # 在这个简化版本中，我们只规划到第一个机房的路线
    llm_output, map_html = run_main(API_KEY, origin, data_centers_data)

    print(f"--- Map HTML (first 200 chars) ---\n{map_html[:200]}\n-------------------------------------")
    return {
        "llm_output": llm_output,
        "map_html": map_html
    }

# --- Main Execution ---
if __name__ == "__main__":
    # 使用 uvicorn 启动服务器，端口为 8001，与旧服务器区分开
    uvicorn.run(app, host="0.0.0.0", port=8001)
