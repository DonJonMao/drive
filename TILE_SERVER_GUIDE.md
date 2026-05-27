# 瓦片服务器使用指南

## 概述

本项目提供了两个版本的瓦片服务器，用于提供本地地图瓦片服务：

1. **标准版** (`tile_server.py`) - 基础功能
2. **增强版** (`tile_server_enhanced.py`) - 支持更多配置选项

## 瓦片文件结构

瓦片文件应按照标准的瓦片目录结构组织：

```
tiles/
├── 8/           # 缩放级别 8
│   ├── 203/     # X坐标 203
│   │   ├── 102.png
│   │   ├── 103.png
│   │   └── ...
│   └── 204/
├── 9/           # 缩放级别 9
├── 10/          # 缩放级别 10
└── ...
```

格式：`tiles/{z}/{x}/{y}.png`

## 快速启动

### 方法1：使用启动脚本（推荐）

```bash
# 基本启动
./start_tile_server.sh

# 指定端口
./start_tile_server.sh -p 8081

# 使用增强版服务器
./start_tile_server.sh --enhanced

# 指定瓦片目录
./start_tile_server.sh -d /path/to/your/tiles

# 启用调试模式
./start_tile_server.sh --debug

# 查看所有选项
./start_tile_server.sh --help
```

### 方法2：直接运行Python脚本

#### 标准版
```bash
python3 tile_server.py
```

#### 增强版
```bash
# 基本启动
python3 tile_server_enhanced.py

# 自定义配置
python3 tile_server_enhanced.py --tiles-dir /path/to/tiles --port 8081 --debug
```

## 配置选项详解

### 增强版服务器支持的参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--tiles-dir, -d` | 瓦片文件目录 | `tiles` |
| `--port, -p` | 服务端口 | `8080` |
| `--host` | 服务主机地址 | `0.0.0.0` |
| `--debug` | 启用调试模式 | `False` |
| `--fallback` | 瓦片缺失时的处理方式 | `generate` |
| `--no-cors` | 禁用CORS支持 | `False` |

### 回退模式说明

当请求的瓦片文件不存在时，服务器的处理方式：

- **generate**（默认）：生成带有坐标信息的默认瓦片
- **error**：返回404错误
- **transparent**：返回透明瓦片

## 使用场景

### 1. 使用本地瓦片

如果你已经下载了瓦片文件：

```bash
# 确保瓦片文件在正确的目录结构中
ls tiles/10/819/408.png  # 应该存在

# 启动服务器
./start_tile_server.sh -d tiles
```

### 2. 开发测试

在开发环境中测试地图功能：

```bash
# 启用调试模式，生成默认瓦片
./start_tile_server.sh --enhanced --debug --fallback generate
```

### 3. 生产环境

在生产环境中提供稳定的瓦片服务：

```bash
# 使用透明瓦片作为回退，避免显示调试信息
./start_tile_server.sh --enhanced --fallback transparent --no-cors
```

## API接口

### 瓦片服务
```
GET /tiles/{z}/{x}/{y}.png
```
获取指定坐标的瓦片图像。

**示例：**
```
http://localhost:8080/tiles/10/819/408.png
```

### 健康检查
```
GET /health
```
返回服务器状态和配置信息。

**响应示例：**
```json
{
  "status": "ok",
  "tiles_dir": "/path/to/tiles",
  "tiles_exist": true,
  "config": {
    "tiles_dir": "tiles",
    "port": 8080,
    "fallback_mode": "generate"
  }
}
```

### 统计信息（仅增强版）
```
GET /stats
```
返回瓦片统计信息。

**响应示例：**
```json
{
  "tiles_dir": "/path/to/tiles",
  "total_tiles": 1250,
  "zoom_levels": [
    {"zoom": 8, "tiles": 50},
    {"zoom": 9, "tiles": 200},
    {"zoom": 10, "tiles": 800},
    {"zoom": 11, "tiles": 200}
  ]
}
```

## 下载瓦片

使用提供的下载脚本获取瓦片：

```bash
# 下载陕西省地图瓦片
python3 download_tiles.py

# 脚本会提示选择精度级别：
# 1. 基础精度 (8-10级) - 省市级视图
# 2. 高精度 (8-13级) - 包含街道级视图  
# 3. 超高精度 (8-15级) - 包含建筑级视图
```

## 与前端地图库集成

### Leaflet.js 示例

```javascript
// 使用本地瓦片服务器
var map = L.map('map').setView([34.3416, 108.9398], 10);

L.tileLayer('http://localhost:8080/tiles/{z}/{x}/{y}.png', {
    attribution: '本地瓦片服务',
    maxZoom: 15,
    minZoom: 8
}).addTo(map);
```

### Folium 示例

```python
import folium

# 创建地图，使用本地瓦片服务器
m = folium.Map(
    location=[34.3416, 108.9398],
    zoom_start=10
)

# 添加本地瓦片图层
folium.TileLayer(
    tiles='http://localhost:8080/tiles/{z}/{x}/{y}.png',
    attr='本地瓦片服务',
    name='本地地图',
    overlay=False,
    control=True
).add_to(m)

m.save('map.html')
```

## 故障排除

### 常见问题

1. **瓦片无法加载**
   - 检查瓦片文件路径是否正确
   - 确认文件权限
   - 查看服务器日志

2. **CORS错误**
   - 确保启用了CORS支持（默认启用）
   - 或使用 `--no-cors` 参数禁用

3. **端口被占用**
   - 使用 `-p` 参数指定其他端口
   - 检查是否有其他服务占用端口

### 调试技巧

1. **启用调试模式**
   ```bash
   ./start_tile_server.sh --enhanced --debug
   ```

2. **检查瓦片统计**
   ```bash
   curl http://localhost:8080/stats
   ```

3. **测试单个瓦片**
   ```bash
   curl -I http://localhost:8080/tiles/10/819/408.png
   ```

## 性能优化

1. **使用SSD存储瓦片文件**
2. **适当的缓存策略**
3. **负载均衡（多实例）**
4. **CDN加速（生产环境）**

## 安全注意事项

1. **不要在公网直接暴露服务器**
2. **使用反向代理（如Nginx）**
3. **限制访问频率**
4. **定期更新依赖包**

## 许可证

本项目遵循相应的开源许可证。使用地图数据时请遵守相关服务商的使用条款。