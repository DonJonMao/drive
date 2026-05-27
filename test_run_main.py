import sys
import os
import webbrowser
import http.server
import socketserver
import threading

# 添加当前目录到系统路径，确保可以导入test.py中的函数
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from test import run_main, DataCenter

def start_http_server(directory, port=8000):
    """启动一个HTTP服务器在指定目录和端口"""
    handler = http.server.SimpleHTTPRequestHandler
    os.chdir(directory)  # 切换到目标目录
    
    try:
        with socketserver.TCPServer(("localhost", port), handler) as httpd:
            print(f"\n启动HTTP服务器在 http://localhost:{port}/")
            print(f"请访问 http://localhost:{port}/output_map.html 查看地图")
            print("按Ctrl+C停止服务器")
            httpd.serve_forever()
    except OSError as e:
        if "Address already in use" in str(e):
            print(f"端口{port}已被占用，请确保没有其他服务在使用此端口")
            print(f"请手动访问 http://localhost:{port}/output_map.html 查看地图（如果服务器已启动）")
        else:
            print(f"启动服务器失败: {e}")
    except KeyboardInterrupt:
        print("\n服务器已停止")

def main():
    # 高德地图Web服务API密钥
    API_KEY = "6d51661840f3b22fd2f2504014d4aee5"
    
    # 起点坐标
    origin = "108.103967,34.245818"
    
    # 机房信息（添加负载信息）
    data_centers = [
        DataCenter("机房A", 1, "108.113967,34.245818", 60, 85.0),  # 85kW负载
        DataCenter("机房B", 2, "108.097724,34.215308", 30, 120.0),  # 120kW负载
        DataCenter("机房C", 3, "108.097724,34.285308", 15, 45.0),   # 45kW负载
        DataCenter("机房D", 2, "108.123967,34.255818", 45, 95.0),   # 95kW负载
        DataCenter("机房E", 1, "108.083967,34.235818", 90, 160.0)   # 160kW负载
    ]
    
    # 调用run_main函数
    llm_output, html_output = run_main(API_KEY, origin, data_centers)
    
    # 打印大模型输出
    print("\n大模型分析结果:")
    print(llm_output)

    # 将大模型输出保存到文件
    directory = os.path.dirname(os.path.abspath(__file__))
    llm_output_path = os.path.join(directory, 'llm_output.txt')
    with open(llm_output_path, 'w', encoding='utf-8') as f:
        f.write(llm_output)
    print(f"\n大模型输出已保存到: {llm_output_path}")
    
    # 如果有HTML输出，保存到文件并启动HTTP服务器
    if html_output:
        directory = os.path.dirname(os.path.abspath(__file__))
        output_path = os.path.join(directory, 'output_map.html')
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_output)
        print(f"\n路线地图已保存到: {output_path}")
        
        # 启动HTTP服务器在8000端口
        try:
            print("正在启动本地服务器...")
            # 自动打开浏览器
            webbrowser.open('http://localhost:8000/output_map.html')
            # 启动HTTP服务器
            start_http_server(directory, 8000)
        except Exception as e:
            print(f"启动服务器失败: {e}")
            print("请手动打开地图文件查看路线")

if __name__ == "__main__":
    main()