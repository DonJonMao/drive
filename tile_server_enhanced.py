#!/usr/bin/env python3
"""
增强版瓦片服务器
支持多种配置选项和启动方式
"""

from flask import Flask, send_file, abort, jsonify
import os
import argparse
import sys
from PIL import Image, ImageDraw, ImageFont
import io

app = Flask(__name__)

# 全局配置
config = {
    'tiles_dir': 'tiles',
    'port': 8080,
    'host': '0.0.0.0',
    'debug': False,
    'fallback_mode': 'generate',  # 'generate', 'error', 'transparent'
    'cors_enabled': True
}

def setup_cors():
    """设置CORS支持"""
    if config['cors_enabled']:
        try:
            from flask_cors import CORS
            CORS(app, resources={
                r"/tiles/*": {"origins": "*"},
                r"/health": {"origins": "*"},
                r"/stats": {"origins": "*"}
            })
            print("✓ CORS支持已启用")
        except ImportError:
            print("⚠️  flask-cors未安装，跳过CORS配置")
            print("   安装命令: pip install flask-cors")
            config['cors_enabled'] = False

@app.route('/tiles/<int:z>/<int:x>/<int:y>.png')
def get_tile(z, x, y):
    """获取瓦片文件"""
    # 构建瓦片文件路径（标准瓦片目录结构：z/x/y.png）
    tile_path = os.path.join(config['tiles_dir'], str(z), str(x), f"{y}.png")
    
    if os.path.exists(tile_path):
        return send_file(tile_path, mimetype='image/png')
    else:
        # 根据配置的fallback模式处理
        if config['fallback_mode'] == 'generate':
            return generate_default_tile(z, x, y)
        elif config['fallback_mode'] == 'transparent':
            return generate_transparent_tile()
        else:  # error mode
            abort(404)

def generate_default_tile(z, x, y):
    """生成默认瓦片（当本地瓦片不存在时）"""
    # 创建256x256的空白图片
    img = Image.new('RGB', (256, 256), color='#f0f0f0')
    draw = ImageDraw.Draw(img)
    
    # 绘制网格
    for i in range(0, 256, 32):
        draw.line([(i, 0), (i, 256)], fill='#ddd', width=1)
        draw.line([(0, i), (256, i)], fill='#ddd', width=1)
    
    # 添加瓦片信息
    try:
        # 尝试使用默认字体
        font = ImageFont.load_default()
    except:
        font = None
    
    text = f"Z:{z} X:{x} Y:{y}"
    if font:
        # 计算文本位置（居中）
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        x_pos = (256 - text_width) // 2
        y_pos = (256 - text_height) // 2
        draw.text((x_pos, y_pos), text, fill='#666', font=font)
    
    # 将图片转换为字节流
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    
    return send_file(img_io, mimetype='image/png')

def generate_transparent_tile():
    """生成透明瓦片"""
    # 创建256x256的透明图片
    img = Image.new('RGBA', (256, 256), color=(0, 0, 0, 0))
    
    # 将图片转换为字节流
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    
    return send_file(img_io, mimetype='image/png')

@app.route('/health')
def health():
    """健康检查接口"""
    return jsonify({
        'status': 'ok',
        'tiles_dir': os.path.abspath(config['tiles_dir']),
        'tiles_exist': os.path.exists(config['tiles_dir']),
        'config': config
    })

@app.route('/stats')
def stats():
    """瓦片统计信息"""
    if not os.path.exists(config['tiles_dir']):
        return jsonify({'error': '瓦片目录不存在'})
    
    stats_info = {
        'tiles_dir': os.path.abspath(config['tiles_dir']),
        'zoom_levels': [],
        'total_tiles': 0
    }
    
    try:
        # 统计各缩放级别的瓦片数量
        for zoom_dir in os.listdir(config['tiles_dir']):
            zoom_path = os.path.join(config['tiles_dir'], zoom_dir)
            if os.path.isdir(zoom_path) and zoom_dir.isdigit():
                zoom_level = int(zoom_dir)
                tile_count = 0
                
                # 计算该缩放级别的瓦片数量
                for x_dir in os.listdir(zoom_path):
                    x_path = os.path.join(zoom_path, x_dir)
                    if os.path.isdir(x_path):
                        tile_count += len([f for f in os.listdir(x_path) if f.endswith('.png')])
                
                stats_info['zoom_levels'].append({
                    'zoom': zoom_level,
                    'tiles': tile_count
                })
                stats_info['total_tiles'] += tile_count
        
        # 按缩放级别排序
        stats_info['zoom_levels'].sort(key=lambda x: x['zoom'])
        
    except Exception as e:
        stats_info['error'] = str(e)
    
    return jsonify(stats_info)

def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='瓦片服务器 - 支持本地地图瓦片服务')
    
    parser.add_argument('--tiles-dir', '-d', 
                       default='tiles',
                       help='瓦片文件目录 (默认: tiles)')
    
    parser.add_argument('--port', '-p', 
                       type=int, default=8080,
                       help='服务端口 (默认: 8080)')
    
    parser.add_argument('--host', 
                       default='0.0.0.0',
                       help='服务主机地址 (默认: 0.0.0.0)')
    
    parser.add_argument('--debug', 
                       action='store_true',
                       help='启用调试模式')
    
    parser.add_argument('--fallback', 
                       choices=['generate', 'error', 'transparent'],
                       default='generate',
                       help='瓦片不存在时的处理方式 (默认: generate)')
    
    parser.add_argument('--no-cors', 
                       action='store_true',
                       help='禁用CORS支持')
    
    return parser.parse_args()

def print_startup_info():
    """打印启动信息"""
    print("=" * 60)
    print("🗺️  瓦片服务器启动中...")
    print("=" * 60)
    print(f"📁 瓦片目录: {os.path.abspath(config['tiles_dir'])}")
    print(f"🌐 服务地址: http://{config['host']}:{config['port']}")
    print(f"🔧 调试模式: {'启用' if config['debug'] else '禁用'}")
    print(f"🎯 回退模式: {config['fallback_mode']}")
    print(f"🌍 CORS支持: {'启用' if config['cors_enabled'] else '禁用'}")
    
    # 检查瓦片目录
    if os.path.exists(config['tiles_dir']):
        print(f"✅ 瓦片目录存在")
        # 快速统计瓦片数量
        try:
            zoom_dirs = [d for d in os.listdir(config['tiles_dir']) 
                        if os.path.isdir(os.path.join(config['tiles_dir'], d)) and d.isdigit()]
            if zoom_dirs:
                print(f"📊 可用缩放级别: {', '.join(sorted(zoom_dirs, key=int))}")
            else:
                print("⚠️  瓦片目录为空")
        except Exception as e:
            print(f"⚠️  读取瓦片目录时出错: {e}")
    else:
        print(f"⚠️  瓦片目录不存在，将自动创建")
    
    print("=" * 60)
    print("📋 可用接口:")
    print(f"   瓦片服务: http://localhost:{config['port']}/tiles/{{z}}/{{x}}/{{y}}.png")
    print(f"   健康检查: http://localhost:{config['port']}/health")
    print(f"   统计信息: http://localhost:{config['port']}/stats")
    print("=" * 60)

def main():
    """主函数"""
    args = parse_arguments()
    
    # 更新配置
    config.update({
        'tiles_dir': args.tiles_dir,
        'port': args.port,
        'host': args.host,
        'debug': args.debug,
        'fallback_mode': args.fallback,
        'cors_enabled': not args.no_cors
    })
    
    # 确保瓦片目录存在
    os.makedirs(config['tiles_dir'], exist_ok=True)
    
    # 设置CORS
    setup_cors()
    
    # 打印启动信息
    print_startup_info()
    
    # 启动服务器
    try:
        app.run(
            host=config['host'], 
            port=config['port'], 
            debug=config['debug']
        )
    except KeyboardInterrupt:
        print("\n👋 服务器已停止")
    except Exception as e:
        print(f"❌ 服务器启动失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()