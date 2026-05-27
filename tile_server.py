from flask import Flask, send_file, abort
import os
from PIL import Image, ImageDraw, ImageFont
import io

app = Flask(__name__)

# 瓦片存储目录
TILES_DIR = "tiles"

@app.route('/tiles/<int:z>/<int:x>/<int:y>.png')
def get_tile(z, x, y):
    """获取瓦片文件"""
    # 构建瓦片文件路径（标准瓦片目录结构：z/x/y.png）
    tile_path = os.path.join(TILES_DIR, str(z), str(x), f"{y}.png")
    
    if os.path.exists(tile_path):
        return send_file(tile_path, mimetype='image/png')
    else:
        # 如果瓦片不存在，生成一个默认瓦片
        return generate_default_tile(z, x, y)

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

@app.route('/health')
def health():
    return {'status': 'ok', 'tiles_dir': TILES_DIR}

if __name__ == '__main__':
    # 确保瓦片目录存在
    os.makedirs(TILES_DIR, exist_ok=True)
    print(f"瓦片服务器启动中...")
    print(f"瓦片目录: {os.path.abspath(TILES_DIR)}")
    print(f"服务地址: http://localhost:8080")
    app.run(host='0.0.0.0', port=8080, debug=True)