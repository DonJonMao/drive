#!/bin/bash

echo "=== 启动地图服务 ==="

# 检查是否已下载瓦片
if [ ! -d "tiles" ] || [ -z "$(ls -A tiles 2>/dev/null)" ]; then
    echo "检测到瓦片目录为空，开始下载陕西省地图瓦片..."
    python3 download_tiles.py
else
    echo "发现已存在的瓦片文件，跳过下载步骤"
fi

echo "启动瓦片服务器..."
# 后台启动瓦片服务器
python3 tile_server.py &
TILE_SERVER_PID=$!

echo "等待瓦片服务器启动..."
sleep 3

echo "启动API服务器..."
# 后台启动API服务器
python3 api.py &
API_SERVER_PID=$!

echo "=== 服务启动完成 ==="
echo "瓦片服务器: http://localhost:8080"
echo "API服务器: http://localhost:8001"
echo "区域地图: http://localhost:8001/api/area/map"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 等待用户中断
trap "echo '正在停止服务...'; kill $TILE_SERVER_PID $API_SERVER_PID 2>/dev/null; exit" INT
wait