import os
import requests
import time
import random
import math
import argparse
import sys
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

def deg2num(lat_deg, lon_deg, zoom):
    """将经纬度转换为瓦片坐标"""
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return (xtile, ytile)

def download_tiles_china(north, south, east, west, zoom_levels, output_dir="tiles", map_type="amap", auto_confirm=False):
    """下载指定区域的地图瓦片"""
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 地图服务URL配置
    urls = {
        'amap': "https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}",
        'baidu': "https://maponline1.bdimg.com/tile/?qt=vtile&x={x}&y={y}&z={z}&styles=pl&scaler=1&udt=20210709",
        'tencent': "https://rt1.map.gtimg.com/realtimerender?z={z}&x={x}&y={y}&type=vector&style=0"
    }
    
    if map_type not in urls:
        print(f"不支持的地图类型: {map_type}")
        return
    
    url_template = urls[map_type]
    
    # 配置请求会话
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Referer': 'https://www.amap.com/' if map_type == 'amap' else 'https://map.baidu.com/'
    })
    
    total_tiles = 0
    downloaded_tiles = 0
    
    # 计算总瓦片数量 - 修复坐标计算逻辑
    for zoom in zoom_levels:
        # 计算四个角的瓦片坐标
        nw_x, nw_y = deg2num(north, west, zoom)   # 西北角
        ne_x, ne_y = deg2num(north, east, zoom)   # 东北角  
        sw_x, sw_y = deg2num(south, west, zoom)   # 西南角
        se_x, se_y = deg2num(south, east, zoom)   # 东南角
        
        # 取正确的范围
        min_x = min(nw_x, ne_x, sw_x, se_x)
        max_x = max(nw_x, ne_x, sw_x, se_x)
        min_y = min(nw_y, ne_y, sw_y, se_y)
        max_y = max(nw_y, ne_y, sw_y, se_y)
        
        zoom_tile_count = (max_x - min_x + 1) * (max_y - min_y + 1)
        total_tiles += zoom_tile_count
        print(f"缩放级别 {zoom}: 预计 {zoom_tile_count} 个瓦片 (X:{min_x}-{max_x}, Y:{min_y}-{max_y})")
    
    print(f"\n总计预计下载: {total_tiles} 个瓦片")
    print(f"预计存储空间: {total_tiles * 15 / 1024:.1f} MB")
    
    # 询问用户确认
    if total_tiles > 50000:
        print(f"\n⚠️  警告：瓦片数量较大 ({total_tiles} 个)")
        print("建议分批下载或选择较少的缩放级别")
        if auto_confirm:
            print("自动确认模式：继续下载")
        else:
            confirm = input("是否继续下载？(y/N): ")
            if confirm.lower() != 'y':
                print("下载已取消")
                return
    
    for zoom in zoom_levels:
        print(f"\n开始下载缩放级别 {zoom} 的瓦片...")
        
        # 计算瓦片范围 - 使用修复后的逻辑
        nw_x, nw_y = deg2num(north, west, zoom)   # 西北角
        ne_x, ne_y = deg2num(north, east, zoom)   # 东北角  
        sw_x, sw_y = deg2num(south, west, zoom)   # 西南角
        se_x, se_y = deg2num(south, east, zoom)   # 东南角
        
        # 取正确的范围
        min_x = min(nw_x, ne_x, sw_x, se_x)
        max_x = max(nw_x, ne_x, sw_x, se_x)
        min_y = min(nw_y, ne_y, sw_y, se_y)
        max_y = max(nw_y, ne_y, sw_y, se_y)
        
        print(f"瓦片范围: X({min_x}-{max_x}), Y({min_y}-{max_y})")
        
        zoom_tiles = 0
        zoom_downloaded = 0
        zoom_skipped = 0
        
        # 创建缩放级别目录
        zoom_dir = os.path.join(output_dir, str(zoom))
        os.makedirs(zoom_dir, exist_ok=True)
        
        for x in range(min_x, max_x + 1):
            # 创建X坐标目录
            x_dir = os.path.join(zoom_dir, str(x))
            os.makedirs(x_dir, exist_ok=True)
            
            for y in range(min_y, max_y + 1):
                zoom_tiles += 1
                
                # 构建文件路径 - 使用标准瓦片目录结构 z/x/y.png
                filename = f"{y}.png"
                filepath = os.path.join(x_dir, filename)
                
                # 如果文件已存在且大小合理，跳过
                if os.path.exists(filepath) and os.path.getsize(filepath) > 1000:
                    zoom_downloaded += 1
                    downloaded_tiles += 1
                    zoom_skipped += 1
                    continue
                
                # 构建URL
                url = url_template.format(x=x, y=y, z=zoom)
                
                # 下载瓦片
                success = False
                for attempt in range(3):
                    try:
                        response = session.get(url, timeout=15)
                        if response.status_code == 200 and len(response.content) > 1000:
                            with open(filepath, 'wb') as f:
                                f.write(response.content)
                            zoom_downloaded += 1
                            downloaded_tiles += 1
                            success = True
                            break
                        else:
                            if attempt == 2:  # 最后一次尝试才打印错误
                                print(f"下载失败 {zoom}/{x}/{y}: 状态码 {response.status_code}, 大小 {len(response.content)}")
                    except Exception as e:
                        if attempt == 2:  # 最后一次尝试才打印错误
                            print(f"下载错误 {zoom}/{x}/{y}: {e}")
                        time.sleep(1)
                
                if not success:
                    print(f"瓦片下载失败: {zoom}/{x}/{y}")
                
                # 添加随机延迟避免被限制
                time.sleep(random.uniform(0.05, 0.15))
                
                # 每下载100个瓦片显示进度
                if zoom_tiles % 100 == 0:
                    progress = downloaded_tiles / total_tiles * 100
                    print(f"进度: {downloaded_tiles}/{total_tiles} ({progress:.1f}%) - 当前级别: {zoom_downloaded}/{zoom_tiles}")
        
        print(f"缩放级别 {zoom} 完成: {zoom_downloaded}/{zoom_tiles} 瓦片 (跳过已存在: {zoom_skipped})")
    
    print(f"\n下载完成！总计: {downloaded_tiles}/{total_tiles} 瓦片")
    print(f"瓦片保存在: {os.path.abspath(output_dir)}")

def convert_baidu_coords(lat, lng):
    """百度坐标转换（如果需要）"""
    return lat, lng

def test_single_tile(map_type="amap", zoom=10, x=819, y=408):
    """测试单个瓦片下载"""
    urls = {
        'amap': "https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}",
        'baidu': "https://maponline1.bdimg.com/tile/?qt=vtile&x={x}&y={y}&z={z}&styles=pl&scaler=1&udt=20210709",
        'tencent': "https://rt1.map.gtimg.com/realtimerender?z={z}&x={x}&y={y}&type=vector&style=0"
    }
    
    url = urls[map_type].format(x=x, y=y, z=zoom)
    print(f"测试URL: {url}")
    
    try:
        response = requests.get(url, timeout=10)
        print(f"状态码: {response.status_code}")
        print(f"响应大小: {len(response.content)} bytes")
        print(f"Content-Type: {response.headers.get('Content-Type', 'Unknown')}")
        
        if response.status_code == 200 and len(response.content) > 1000:
            print("测试瓦片下载成功！")
            return True
        else:
            print("测试瓦片下载失败！")
            return False
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='陕西省高精度地图瓦片下载工具')
    
    parser.add_argument('--precision', '-p', type=int, choices=[1, 2, 3], default=2,
                        help='下载精度级别: 1=基础精度(8-10级), 2=高精度(8-13级), 3=超高精度(8-15级) [默认: 2]')
    
    parser.add_argument('--map-type', '-m', type=str, choices=['amap', 'baidu', 'tencent'], default='amap',
                        help='地图类型: amap=高德地图, baidu=百度地图, tencent=腾讯地图 [默认: amap]')
    
    parser.add_argument('--output-dir', '-o', type=str, default='tiles',
                        help='输出目录 [默认: tiles]')
    
    parser.add_argument('--north', type=float, default=39.58,
                        help='北边界纬度 [默认: 39.58]')
    
    parser.add_argument('--south', type=float, default=31.42,
                        help='南边界纬度 [默认: 31.42]')
    
    parser.add_argument('--east', type=float, default=111.15,
                        help='东边界经度 [默认: 111.15]')
    
    parser.add_argument('--west', type=float, default=105.47,
                        help='西边界经度 [默认: 105.47]')
    
    parser.add_argument('--skip-test', action='store_true',
                        help='跳过单个瓦片测试，直接开始下载')
    
    parser.add_argument('--interactive', '-i', action='store_true',
                        help='使用交互式模式（原有模式）')
    
    parser.add_argument('--force', '-f', action='store_true',
                        help='强制下载，跳过大量瓦片的确认提示')
    
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    
    # 如果指定了交互式模式，使用原有逻辑
    if args.interactive:
        # 陕西省地理边界
        north = 39.58  # 最北端（榆林市府谷县）
        south = 31.42  # 最南端（安康市镇坪县）
        east = 111.15  # 最东端（渭南市潼关县）
        west = 105.47  # 最西端（汉中市略阳县）
        
        # 推荐使用高德地图
        map_type = 'amap'  # 推荐使用高德
        
        print("=== 陕西省高精度地图瓦片下载 ===")
        print(f"地理范围: 北纬{south}°-{north}°, 东经{west}°-{east}°")
        print(f"覆盖面积: 约{(north-south)*(east-west):.2f}平方度")
        
        # 测试单个瓦片下载
        print("\n=== 测试单个瓦片下载 ===")
        # 使用西安市中心坐标进行测试
        test_x, test_y = deg2num(34.3416, 108.9398, 12)  # 西安市中心
        if test_single_tile(zoom=12, x=test_x, y=test_y):
            print("\n=== 开始批量下载陕西省高精度地图瓦片 ===")
            
            # 让用户选择下载精度
            print("\n选择下载精度级别:")
            print("1. 基础精度 (8-10级) - 省市级视图")
            print("2. 高精度 (8-13级) - 包含街道级视图")
            print("3. 超高精度 (8-15级) - 包含建筑级视图")
            
            choice = input("请选择 (1/2/3): ").strip()
            
            if choice == "1":
                zoom_levels = [8, 9, 10]
                print("选择基础精度下载")
            elif choice == "2":
                zoom_levels = [8, 9, 10, 11, 12, 13]
                print("选择高精度下载")
            elif choice == "3":
                zoom_levels = [8, 9, 10, 11, 12, 13, 14, 15]
                print("选择超高精度下载")
            else:
                zoom_levels = [8, 9, 10, 11, 12]  # 默认
                print("使用默认精度 (8-12级)")
            
            print(f"缩放级别: {zoom_levels}")
            print(f"开始下载 {map_type} 地图瓦片...")
            download_tiles_china(north, south, east, west, zoom_levels, map_type=map_type)
            print("陕西省高精度地图瓦片下载完成！")
        else:
            print("单个瓦片测试失败，请检查网络连接或URL")
    else:
        # 非交互式模式，使用命令行参数
        north = args.north
        south = args.south
        east = args.east
        west = args.west
        map_type = args.map_type
        output_dir = args.output_dir
        
        # 根据精度级别设置缩放级别
        if args.precision == 1:
            zoom_levels = [8, 9, 10]
            precision_name = "基础精度 (8-10级)"
        elif args.precision == 2:
            zoom_levels = [8, 9, 10, 11, 12, 13]
            precision_name = "高精度 (8-13级)"
        elif args.precision == 3:
            zoom_levels = [8, 9, 10, 11, 12, 13, 14, 15]
            precision_name = "超高精度 (8-15级)"
        
        print("=== 陕西省高精度地图瓦片下载 ===")
        print(f"地理范围: 北纬{south}°-{north}°, 东经{west}°-{east}°")
        print(f"覆盖面积: 约{(north-south)*(east-west):.2f}平方度")
        print(f"下载精度: {precision_name}")
        print(f"地图类型: {map_type}")
        print(f"输出目录: {output_dir}")
        print(f"缩放级别: {zoom_levels}")
        
        # 测试单个瓦片下载（除非跳过）
        if not args.skip_test:
            print("\n=== 测试单个瓦片下载 ===")
            test_x, test_y = deg2num(34.3416, 108.9398, 12)  # 西安市中心
            if not test_single_tile(zoom=12, x=test_x, y=test_y):
                print("单个瓦片测试失败，请检查网络连接或URL")
                sys.exit(1)
        
        print("\n=== 开始批量下载陕西省高精度地图瓦片 ===")
        download_tiles_china(north, south, east, west, zoom_levels, output_dir=output_dir, map_type=map_type, auto_confirm=args.force)
        print("陕西省高精度地图瓦片下载完成！")

# nohup python download_tiles.py --precision 3 --skip-test --force > download.log 2>&1 &
